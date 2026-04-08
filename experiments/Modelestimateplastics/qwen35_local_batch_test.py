import base64
import csv
import ast
import json
import os
import re
import time
import argparse
import textwrap
from io import BytesIO
from pathlib import Path

from openai import OpenAI

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR / "training_data" / "products_with_plastic.csv"
LOCAL_BASE_URL = os.environ.get("QWEN_LOCAL_BASE_URL", "http://127.0.0.1:8000/v1")
MODEL_NAME = os.environ.get("QWEN_LOCAL_MODEL", "qwen35")
CHECKPOINT_PATH = BASE_DIR / "training_data" / "qwen35_checkpoint.json"
MAX_IMAGE_DIMENSION = 1024
MAX_IMAGE_BYTES = 900_000
MIN_JPEG_QUALITY = 45
REQUEST_RETRIES = 3
REQUEST_BACKOFF_SECONDS = 2.0
STRICT_JSON_SYSTEM = (
    "You are a strict JSON generator. Always answer with only valid JSON and no explanation. "
    "Never include markdown, prose, or prefixes."
)
CLASSIC_SYSTEM = (
    "You are a concise vision assistant. Answer in short labeled lines only. "
    "Do not use markdown tables or bullet points unless asked."
)


def sanitize_model_name(model: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", model.lower()).strip("_")


MODEL_SLUG = sanitize_model_name(MODEL_NAME)
NEW_COLUMNS = [
    f"{MODEL_SLUG}_plastic_weight_g",
    f"{MODEL_SLUG}_confidence_pct",
    f"{MODEL_SLUG}_interval_g",
    f"{MODEL_SLUG}_raw_output",
    f"{MODEL_SLUG}_final_output",
]


def process_and_encode_image(
    image_path: Path,
    max_dimension: int = MAX_IMAGE_DIMENSION,
    max_bytes: int = MAX_IMAGE_BYTES,
    min_quality: int = MIN_JPEG_QUALITY,
) -> tuple[str, dict]:
    if not HAS_PIL:
        with open(image_path, "rb") as image_file:
            raw = image_file.read()
            return base64.b64encode(raw).decode("utf-8"), {
                "final_bytes": len(raw),
                "final_size": "unknown",
                "quality": "unknown",
            }

    with Image.open(image_path) as img:
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        if max(img.size) > max_dimension:
            ratio = max_dimension / max(img.size)
            new_size = (int(img.width * ratio), int(img.height * ratio))
            img = img.resize(new_size, Image.Resampling.LANCZOS)

        quality = 85
        working = img

        while True:
            buffered = BytesIO()
            working.save(buffered, format="JPEG", quality=quality, optimize=True)
            payload = buffered.getvalue()

            if len(payload) <= max_bytes:
                break

            if quality > min_quality:
                quality = max(min_quality, quality - 10)
                continue

            if min(working.size) <= 256:
                break

            working = working.resize(
                (max(256, int(working.width * 0.85)), max(256, int(working.height * 0.85))),
                Image.Resampling.LANCZOS,
            )

        return base64.b64encode(payload).decode("utf-8"), {
            "final_bytes": len(payload),
            "final_size": f"{working.width}x{working.height}",
            "quality": quality,
        }


def _to_float(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return default


def _parse_json_response(content: str) -> dict:
    if not content:
        raise ValueError("Empty response from model")

    text = content.strip()

    if "```" in text:
        blocks = re.findall(r"```(?:json)?\s*(.*?)```", text, flags=re.S | re.I)
        if blocks:
            text = blocks[0].strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    try:
        literal = ast.literal_eval(text)
        if isinstance(literal, dict):
            return literal
    except Exception:
        pass

    match = re.search(r"\{.*\}", text, flags=re.S)
    if not match:
        total_match = re.search(r"total_plastic_weight_g\s*[:=]\s*([0-9]+(?:\.[0-9]+)?)", text, re.I)
        conf_match = re.search(r"confidence_pct\s*[:=]\s*([0-9]+(?:\.[0-9]+)?)", text, re.I)
        interval_match = re.search(
            r"interval_g\s*[:=]\s*\[\s*([0-9]+(?:\.[0-9]+)?)\s*,\s*([0-9]+(?:\.[0-9]+)?)\s*\]",
            text,
            re.I,
        )
        if total_match or conf_match or interval_match:
            parsed = {}
            if total_match:
                parsed["total_plastic_weight_g"] = float(total_match.group(1))
            if conf_match:
                parsed["confidence_pct"] = float(conf_match.group(1))
            if interval_match:
                parsed["interval_g"] = [float(interval_match.group(1)), float(interval_match.group(2))]
            return parsed

        raise ValueError(f"No JSON object found in model response: {text[:250]}")

    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        literal = ast.literal_eval(match.group(0))
        if isinstance(literal, dict):
            return literal
        raise


def _parse_classic_response(content: str) -> dict:
    if not content:
        raise ValueError("Empty response from model")

    text = content.strip()
    parsed = {}

    total_match = re.search(
        r"(?:total\s*plastic\s*weight|plastic\s*mass|total)\D{0,40}?([0-9]+(?:\.[0-9]+)?)\s*g?",
        text,
        re.I,
    )
    conf_match = re.search(r"confidence\D{0,20}?([0-9]+(?:\.[0-9]+)?)\s*%", text, re.I)
    interval_match = re.search(
        r"(?:interval|range|fork)\D{0,30}?([0-9]+(?:\.[0-9]+)?)\s*(?:-|to|,|–)\s*([0-9]+(?:\.[0-9]+)?)",
        text,
        re.I,
    )

    if total_match:
        parsed["total_plastic_weight_g"] = float(total_match.group(1))
    if conf_match:
        parsed["confidence_pct"] = float(conf_match.group(1))
    if interval_match:
        parsed["interval_g"] = [float(interval_match.group(1)), float(interval_match.group(2))]

    if not parsed:
        raise ValueError(f"Could not parse classic output: {text[:250]}")

    return parsed


def _build_messages(image_url: str, prompt_text: str, system_text: str):
    return [
        {"role": "system", "content": system_text},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt_text},
                {"type": "image_url", "image_url": {"url": image_url}},
            ],
        },
    ]


def _extract_final_answer(content: str) -> str:
    if not content:
        return ""
    text = content.strip()
    if "</think>" in text:
        return text.split("</think>", 1)[1].strip()
    if "<think>" in text:
        return re.sub(r"<think>.*", "", text, flags=re.S | re.I).strip()
    return text


def _normalize_row(row: dict) -> dict:
    image_path = (row.get("image_path") or "").strip()
    product_name = (row.get("product_name") or "").strip()

    if image_path and not image_path.startswith("images/") and product_name.startswith("images/"):
        row["product_name"] = ""
        row["image_path"] = product_name
        row["plastic_weight_g_off"] = image_path
        row["plastic_weight_g_model1"] = row.get("plastic_weight_g_off", "")
        row["plastic_weight_g_model2"] = row.get("plastic_weight_g_model1", "")
        row["notes"] = row.get("plastic_weight_g_model2", "")
    return row


def load_rows(csv_path: Path):
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = [_normalize_row(dict(r)) for r in reader]
        fieldnames = list(reader.fieldnames or [])

    for col in NEW_COLUMNS:
        if col not in fieldnames:
            fieldnames.append(col)
    return rows, fieldnames


def load_checkpoint(checkpoint_path: Path) -> dict:
    if not checkpoint_path.exists():
        return {"completed": [], "failed": [], "last_index": 0, "updated_at": None}

    with open(checkpoint_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    data.setdefault("completed", [])
    data.setdefault("failed", [])
    data.setdefault("last_index", 0)
    data.setdefault("updated_at", None)
    return data


def save_checkpoint(checkpoint_path: Path, checkpoint: dict) -> None:
    checkpoint = dict(checkpoint)
    checkpoint["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(checkpoint_path, "w", encoding="utf-8") as f:
        json.dump(checkpoint, f, indent=2, ensure_ascii=False)


def _chat_completion_with_retry(
    client: OpenAI,
    *,
    model: str,
    messages: list,
    temperature: float = 0.2,
    **kwargs,
):
    last_error = None
    for attempt in range(1, REQUEST_RETRIES + 1):
        try:
            return client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                **kwargs,
            )
        except Exception as e:
            last_error = e
            if attempt < REQUEST_RETRIES:
                wait_seconds = REQUEST_BACKOFF_SECONDS * attempt
                print(f"    retry {attempt}/{REQUEST_RETRIES - 1} after error: {e} (sleep {wait_seconds:.1f}s)")
                time.sleep(wait_seconds)
            else:
                raise last_error


def run_local_qwen(client: OpenAI, image_path: Path):
    return run_local_qwen_mode(client, image_path, classic_output=True)


def run_local_qwen_mode(client: OpenAI, image_path: Path, classic_output: bool = False):
    image_prepare_start = time.perf_counter()
    base64_image, image_meta = process_and_encode_image(image_path)
    image_meta["prepare_seconds"] = time.perf_counter() - image_prepare_start
    image_url = f"data:image/jpeg;base64,{base64_image}"

    if classic_output:
        prompt_text = (
            "Inspect the image and answer directly about the visible packaging. "
            "Do not use JSON. Do not include <think> tags if possible. "
            "Finish with a FINAL answer section containing: Total Plastic Weight, Confidence, Interval. "
            "Keep the explanation concise."
        )
    else:
        prompt_text = (
            "Estimate ONLY the plastic mass visible on this product image. "
            "Return strictly one JSON object with keys: "
            "total_plastic_weight_g (number), confidence_pct (number from 0 to 100), "
            "interval_g (array [min,max]). "
            "No markdown, no extra text."
        )

    inference_start = time.perf_counter()
    response = _chat_completion_with_retry(
        client,
        model=MODEL_NAME,
        messages=_build_messages(
            image_url,
            prompt_text,
            CLASSIC_SYSTEM if classic_output else STRICT_JSON_SYSTEM,
        ),
        temperature=0.2,
        max_tokens=800,
    )
    inference_seconds = time.perf_counter() - inference_start

    content = response.choices[0].message.content or ""
    final_content = _extract_final_answer(content)
    return None, None, None, image_meta, content, final_content, inference_seconds


def run_with_fallback(client: OpenAI, image_path: Path):
    return run_local_qwen_mode(client, image_path, classic_output=True), "classic"


def build_parser():
    parser = argparse.ArgumentParser(description="Run Qwen 3.5 local vision batch with checkpoints.")
    parser.add_argument("--csv", default=str(CSV_PATH), help="Input/output CSV path")
    parser.add_argument("--checkpoint", default=str(CHECKPOINT_PATH), help="Checkpoint JSON path")
    parser.add_argument("--sleep", type=float, default=0.0, help="Seconds to sleep between images")
    parser.add_argument("--verbose", action="store_true", help="Print extra timing and checkpoint details")
    parser.add_argument("--json-output", action="store_true", help="Force JSON output instead of raw/classic text")
    parser.add_argument("--warmup", action="store_true", help="Run one warmup request before the batch")
    parser.add_argument("--limit", type=int, default=0, help="Process at most N rows (0 = all)")
    return parser


def main():
    args = build_parser().parse_args()
    csv_path = Path(args.csv)
    checkpoint_path = Path(args.checkpoint)

    if not csv_path.exists():
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    client = OpenAI(base_url=LOCAL_BASE_URL, api_key="local")
    rows, fieldnames = load_rows(csv_path)
    checkpoint = load_checkpoint(checkpoint_path)
    completed = set(checkpoint.get("completed", []))
    failed = set(checkpoint.get("failed", []))

    print(f"Starting local Qwen batch using {MODEL_NAME} at {LOCAL_BASE_URL}...")
    print(f"CSV: {csv_path}")
    print(f"Checkpoint: {checkpoint_path}")
    print(f"Rows loaded: {len(rows)}")
    print(f"Resume completed rows: {len(completed)}")
    print(f"Resume failed rows: {len(failed)}")
    classic_output = not args.json_output
    print(f"Output mode: {'raw/classic text' if classic_output else 'json'}")

    if args.warmup:
        warmup_start = time.perf_counter()
        try:
            resp = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "Reply with one word: warmup."},
                        ],
                    }
                ],
                temperature=0.0,
            )
            warmup_seconds = time.perf_counter() - warmup_start
            print(f"Warmup OK in {warmup_seconds:.2f}s -> {resp.choices[0].message.content}")
        except Exception as e:
            warmup_seconds = time.perf_counter() - warmup_start
            print(f"Warmup failed in {warmup_seconds:.2f}s: {e}")

    processed = 0
    skipped = 0
    failed_count = 0
    failed_rows = set(failed)
    batch_start = time.perf_counter()

    for i, row in enumerate(rows, start=1):
        if args.limit and processed >= args.limit:
            print(f"Limit reached ({args.limit}); stopping early.")
            break

        row_key = str(row.get("barcode") or row.get("image_num") or i)
        if row_key in completed:
            if args.verbose:
                print(f"[{i}/{len(rows)}] SKIP checkpointed row {row_key}")
            continue

        image_rel = (row.get("image_path") or "").strip()
        if not image_rel:
            skipped += 1
            continue

        image_abs = CSV_PATH.parent / image_rel
        if not image_abs.exists():
            print(f"[{i}/{len(rows)}] Missing image: {image_abs}")
            skipped += 1
            continue

        try:
            row_start = time.perf_counter()
            result, mode_used = run_with_fallback(client, image_abs)
            pred, conf, interval_text, image_meta, raw_content, final_content, inference_seconds = result
            total_seconds = time.perf_counter() - row_start
            row[NEW_COLUMNS[0]] = ""
            row[NEW_COLUMNS[1]] = ""
            row[NEW_COLUMNS[2]] = ""
            row[NEW_COLUMNS[3]] = raw_content.strip()
            row[NEW_COLUMNS[4]] = final_content.strip()
            processed += 1
            completed.add(row_key)
            failed_rows.discard(row_key)
            checkpoint["completed"] = sorted(completed)
            checkpoint["failed"] = sorted(failed_rows)
            checkpoint["last_index"] = i
            save_checkpoint(checkpoint_path, checkpoint)

            images_per_sec = 1.0 / inference_seconds if inference_seconds > 0 else 0.0
            total_per_sec = 1.0 / total_seconds if total_seconds > 0 else 0.0
            print(
                f"[{i}/{len(rows)}] OK {image_rel} [{mode_used}]"
                f"| prep {image_meta['prepare_seconds']:.2f}s | infer {inference_seconds:.2f}s ({images_per_sec:.2f} img/s) "
                f"| total {total_seconds:.2f}s ({total_per_sec:.2f} img/s) | sent {image_meta['final_size']} @q{image_meta['quality']} ({image_meta['final_bytes']} bytes)"
            )
            print("    raw output:")
            print(textwrap.indent(raw_content.strip() or "<empty>", "      "))
            print("    final answer:")
            print(textwrap.indent(final_content.strip() or "<empty>", "      "))
            if args.verbose:
                print(f"    raw: {raw_content}")
                print(f"    checkpoint: {checkpoint_path}")
            if args.sleep > 0:
                time.sleep(args.sleep)
        except Exception as e:
            failed_count += 1
            failed_rows.add(row_key)
            checkpoint["completed"] = sorted(completed)
            checkpoint["failed"] = sorted(failed_rows)
            checkpoint["last_index"] = i
            save_checkpoint(checkpoint_path, checkpoint)
            print(f"[{i}/{len(rows)}] ERROR {image_rel}: {e}")
            if args.verbose:
                print(f"    checkpoint: {checkpoint_path}")

    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    batch_seconds = time.perf_counter() - batch_start
    print("\nDone.")
    print(f"Processed: {processed}")
    print(f"Skipped:   {skipped}")
    print(f"Failed:    {failed_count}")
    print(f"Elapsed:   {batch_seconds:.2f}s")
    print(f"Avg speed: {processed / batch_seconds:.2f} img/s" if batch_seconds > 0 else "Avg speed: n/a")
    print(f"CSV updated with: {', '.join(NEW_COLUMNS)}")
    print(f"Checkpoint saved to: {checkpoint_path}")


if __name__ == "__main__":
    main()
