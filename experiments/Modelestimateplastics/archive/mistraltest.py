import base64
import csv
import json
import os
import re
import time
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

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
MODEL_NAME = os.environ.get("GROQ_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct")
MODEL_DISPLAY_NAME = os.environ.get("GROQ_MODEL_NAME", "Llama 4 Scout")
MAX_IMAGE_DIMENSION = 1024
MAX_IMAGE_BYTES = 900_000
MIN_JPEG_QUALITY = 45


def sanitize_model_name(model: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", model.lower()).strip("_")


MODEL_SLUG = sanitize_model_name(MODEL_DISPLAY_NAME)
NEW_COLUMNS = [
    f"{MODEL_SLUG}_plastic_weight_g",
    f"{MODEL_SLUG}_confidence_pct",
    f"{MODEL_SLUG}_interval_g",
]


def process_and_encode_image(
    image_path: Path,
    max_dimension: int = MAX_IMAGE_DIMENSION,
    max_bytes: int = MAX_IMAGE_BYTES,
    min_quality: int = MIN_JPEG_QUALITY,
) -> tuple[str, dict]:
    """Resize/compress image to a bounded payload and encode to base64."""
    if not HAS_PIL:
        with open(image_path, "rb") as image_file:
            raw = image_file.read()
            return base64.b64encode(raw).decode("utf-8"), {
                "source": "raw",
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
        final_bytes = b""
        working = img

        # First decrease quality, then dimensions if needed.
        while True:
            buffered = BytesIO()
            working.save(buffered, format="JPEG", quality=quality, optimize=True)
            payload = buffered.getvalue()

            if len(payload) <= max_bytes:
                final_bytes = payload
                break

            if quality > min_quality:
                quality = max(min_quality, quality - 10)
                continue

            # If quality floor reached, shrink dimensions and retry.
            if min(working.size) <= 256:
                final_bytes = payload
                break

            working = working.resize(
                (max(256, int(working.width * 0.85)), max(256, int(working.height * 0.85))),
                Image.Resampling.LANCZOS,
            )

        return base64.b64encode(final_bytes).decode("utf-8"), {
            "source": "pil",
            "final_bytes": len(final_bytes),
            "final_size": f"{working.width}x{working.height}",
            "quality": quality,
        }


def _to_float(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return default


def _parse_json_response(content: str) -> dict:
    """Extract JSON object from model response text."""
    if not content:
        raise ValueError("Empty response from model")

    text = content.strip()

    # Remove markdown fences if present
    if "```" in text:
        blocks = re.findall(r"```(?:json)?\s*(.*?)```", text, flags=re.S | re.I)
        if blocks:
            text = blocks[0].strip()

    # Try direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Fallback: first {...} region
    match = re.search(r"\{.*\}", text, flags=re.S)
    if not match:
        raise ValueError("No JSON object found in model response")
    return json.loads(match.group(0))


def _normalize_row(row: dict) -> dict:
    """Repair rows where empty product_name shifted columns left."""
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


def run_multimodal_on_image(client: OpenAI, image_path: Path) -> tuple[float, float, str, str]:
    base64_image, image_meta = process_and_encode_image(image_path)
    image_url = f"data:image/jpeg;base64,{base64_image}"

    prompt_text = (
        "Estimate ONLY the plastic mass visible on this product image. "
        "Return strictly one JSON object with keys: "
        "total_plastic_weight_g (number), confidence_pct (number from 0 to 100), "
        "interval_g (array [min,max]). "
        "No markdown, no extra text."
    )

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt_text},
                    {"type": "image_url", "image_url": {"url": image_url}},
                ],
            }
        ],
        temperature=0.2,
    )
    content = response.choices[0].message.content
    parsed = _parse_json_response(content)

    pred = _to_float(parsed.get("total_plastic_weight_g"), default=0.0)
    conf = _to_float(parsed.get("confidence_pct"), default=0.0)
    interval = parsed.get("interval_g", [pred, pred])

    if not isinstance(interval, list) or len(interval) != 2:
        interval = [pred, pred]

    low = _to_float(interval[0], default=pred)
    high = _to_float(interval[1], default=pred)
    if low > high:
        low, high = high, low

    interval_text = f"[{low:.2f},{high:.2f}]"
    return pred, conf, interval_text, content, image_meta


def main():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise ValueError("Please set the GROQ_API_KEY environment variable.")

    if not CSV_PATH.exists():
        raise FileNotFoundError(f"CSV not found: {CSV_PATH}")

    client = OpenAI(base_url=GROQ_BASE_URL, api_key=api_key)
    rows, fieldnames = load_rows(CSV_PATH)

    print(f"Starting batch analysis using {MODEL_DISPLAY_NAME} ({MODEL_NAME}) via Groq...")
    print(f"CSV: {CSV_PATH}")
    print(f"Rows loaded: {len(rows)}")

    processed = 0
    skipped = 0
    failed = 0

    for i, row in enumerate(rows, start=1):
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
            pred, conf, interval_text, _raw, image_meta = run_multimodal_on_image(client, image_abs)
            row[NEW_COLUMNS[0]] = f"{pred:.2f}"
            row[NEW_COLUMNS[1]] = f"{conf:.1f}"
            row[NEW_COLUMNS[2]] = interval_text
            processed += 1
            print(
                f"[{i}/{len(rows)}] OK {image_rel} -> {pred:.2f}g | conf {conf:.1f}% | {interval_text} "
                f"| sent {image_meta['final_size']} @q{image_meta['quality']} ({image_meta['final_bytes']} bytes)"
            )
            time.sleep(0.4)
        except Exception as e:
            failed += 1
            print(f"[{i}/{len(rows)}] ERROR {image_rel}: {e}")

    with open(CSV_PATH, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print("\nDone.")
    print(f"Processed: {processed}")
    print(f"Skipped:   {skipped}")
    print(f"Failed:    {failed}")
    print(f"CSV updated with: {', '.join(NEW_COLUMNS)}")


if __name__ == "__main__":
    main()
