#!/usr/bin/env python3
"""Gemma plastic-weight reasoning trial (free-form output, no JSON parsing).

This script runs Gemma on cleaned dataset images and stores raw reasoning text
for manual review. It intentionally does NOT force JSON output.

Usage
-----
    python cleandataset/gemma_plastic_reasoning_trial.py --fresh --limit 20
    python cleandataset/gemma_plastic_reasoning_trial.py --resume
    python cleandataset/gemma_plastic_reasoning_trial.py --resume --retry-failed
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pymongo

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
EXPERIMENTS_DIR = PROJECT_ROOT / "experiments" / "Modelestimateplastics"
EXPERIMENTS_ARCHIVE_DIR = EXPERIMENTS_DIR / "archive"

if str(EXPERIMENTS_DIR) not in sys.path:
    sys.path.insert(0, str(EXPERIMENTS_DIR))
if str(EXPERIMENTS_ARCHIVE_DIR) not in sys.path:
    sys.path.insert(0, str(EXPERIMENTS_ARCHIVE_DIR))

from gemma_image_enrichment import (  # noqa: E402
    DEFAULT_GEMMA_MMPROJ,
    DEFAULT_GEMMA_MODEL,
    build_gemma_model,
    encode_image,
)
from validator_ui import download_image_with_diagnostics  # noqa: E402


MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DB_NAME = "off"
COLLECTION_CLEANED = "packagings_with_weights_cleaned"

DEFAULT_IMAGE_DIR = BASE_DIR / "data" / "final_dataset"
DEFAULT_CHECKPOINT = BASE_DIR / "data" / "gemma_plastic_reasoning_checkpoint.json"

PROMPT = (
    "Estimate the visible plastic packaging weight for this product image. "
    "Think carefully and explain your reasoning step by step in plain text. "
    "Do not output JSON. "
    "Use this exact structure:\n"
    "1) Visible packaging components\n"
    "2) Material guess for each component\n"
    "3) Weight estimate per component (min / likely / max in grams)\n"
    "4) Total plastic estimate (min / likely / max in grams)\n"
    "5) Confidence (0-100) and key uncertainty reasons\n"
    "Be conservative. If unsure, explicitly say what is uncertain.\n"
    "Finish with a final line exactly: END OF ESTIMATE"
)

END_MARKER = "END OF ESTIMATE"


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Gemma free-form plastic reasoning trial.")
    parser.add_argument("--checkpoint", default=str(DEFAULT_CHECKPOINT), help="Path to checkpoint JSON.")
    parser.add_argument("--image-dir", default=str(DEFAULT_IMAGE_DIR), help="Path to saved final images.")
    parser.add_argument("--limit", type=int, default=None, help="Optional limit for trial runs.")
    parser.add_argument("--resume", action="store_true", help="Resume existing checkpoint.")
    parser.add_argument("--fresh", action="store_true", help="Start new checkpoint from scratch.")
    parser.add_argument("--retry-failed", action="store_true", help="Re-run non-ok rows when resuming.")
    parser.add_argument("--n-ctx", type=int, default=4096, help="Gemma context length.")
    parser.add_argument("--max-tokens", type=int, default=2200, help="Generation token budget.")
    parser.add_argument("--temp", type=float, default=0.1, help="Sampling temperature.")
    parser.add_argument("--retries", type=int, default=2, help="Retries when output is empty/too short.")
    parser.add_argument("--max-continuations", type=int, default=4, help="Extra continuation calls when output is cut or incomplete.")
    parser.add_argument("--min-output-chars", type=int, default=900, help="Minimum output length target before accepting as complete.")
    parser.add_argument("--model-path", default=DEFAULT_GEMMA_MODEL, help="Gemma GGUF model path.")
    parser.add_argument("--mmproj-path", default=DEFAULT_GEMMA_MMPROJ, help="Gemma mmproj path.")
    return parser.parse_args()


def _get_collection():
    client = pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    return client[DB_NAME][COLLECTION_CLEANED]


def _default_checkpoint(image_dir: Path) -> dict[str, Any]:
    now = datetime.now().isoformat()
    return {
        "created_at": now,
        "updated_at": now,
        "dataset": COLLECTION_CLEANED,
        "image_dir": str(image_dir),
        "mode": "plastic_reasoning_trial",
        "results": [],
        "summary": {
            "processed": 0,
            "ok": 0,
            "empty_output": 0,
            "missing_image": 0,
            "error": 0,
        },
    }


def _load_checkpoint(path: Path, image_dir: Path, fresh: bool) -> dict[str, Any]:
    if fresh or not path.exists():
        return _default_checkpoint(image_dir)

    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        return _default_checkpoint(image_dir)

    payload.setdefault("results", [])
    payload.setdefault("summary", _default_checkpoint(image_dir)["summary"])
    payload["dataset"] = COLLECTION_CLEANED
    payload["image_dir"] = str(image_dir)
    payload["mode"] = "plastic_reasoning_trial"
    return payload


def _save_checkpoint(path: Path, payload: dict[str, Any]) -> None:
    payload["updated_at"] = datetime.now().isoformat()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False, default=str)
    tmp.replace(path)


def _status_by_id(results: list[dict[str, Any]]) -> dict[str, str]:
    out: dict[str, str] = {}
    for row in results:
        item_id = str(row.get("item_id", "")).strip()
        if not item_id:
            continue
        out[item_id] = str(row.get("status") or "")
    return out


def _barcode(doc: dict[str, Any]) -> str:
    return str(doc.get("barcode") or doc.get("code") or "").strip()


def _resolve_local_image(image_dir: Path, barcode: str) -> Path | None:
    if not barcode:
        return None
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        candidate = image_dir / f"{barcode}{ext}"
        if candidate.exists():
            return candidate
    return None


def _download_temp_image(barcode: str, temp_dir: Path) -> Path | None:
    result = download_image_with_diagnostics(barcode)
    image_data = result.get("image")
    if not image_data:
        return None

    image_b64 = image_data
    if image_b64.startswith("data:image"):
        image_b64 = image_b64.split(",", 1)[1]

    raw = base64.b64decode(image_b64)
    temp_dir.mkdir(parents=True, exist_ok=True)
    path = temp_dir / f"{barcode}.jpg"
    with path.open("wb") as handle:
        handle.write(raw)
    return path


def _clean_output(text: str) -> str:
    cleaned = (text or "").replace("<|channel|>", "").replace("<channel|>", "")
    cleaned = cleaned.replace("<|turn|>", "").replace("<turn|>", "")
    return cleaned.strip()


def _reason_single(
    llm: Any,
    image_path: Path,
    temp: float,
    max_tokens: int,
    max_continuations: int,
    min_output_chars: int,
) -> dict[str, Any]:
    image_b64 = encode_image(image_path)
    image_url = f"data:image/jpeg;base64,{image_b64}"

    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": "You are a careful packaging-weight estimator. Give practical, readable reasoning.",
        },
        {
            "role": "user",
            "content": [
                {"type": "text", "text": PROMPT},
                {"type": "image_url", "image_url": {"url": image_url}},
            ],
        },
    ]

    chunks: list[str] = []
    total_prompt_tokens = 0
    total_completion_tokens = 0
    finish_reason = None
    truncated = False

    rounds = 1 + max(0, max_continuations)
    used_continuations = 0
    for i in range(rounds):
        response = llm.create_chat_completion(
            messages=messages,
            temperature=temp,
            max_tokens=max_tokens,
            stop=["```"],
            stream=False,
        )

        choice = response["choices"][0]
        chunk = choice["message"].get("content", "")
        chunks.append(chunk)

        usage = response.get("usage", {})
        total_prompt_tokens += usage.get("prompt_tokens", 0)
        total_completion_tokens += usage.get("completion_tokens", 0)
        finish_reason = choice.get("finish_reason")

        current_text = _clean_output("\n".join(c for c in chunks if c))
        has_end_marker = END_MARKER in current_text
        looks_short = len(current_text) < min_output_chars
        near_budget = usage.get("completion_tokens", 0) >= max(1, max_tokens - 16)

        should_continue = (finish_reason == "length") or near_budget or (not has_end_marker and looks_short)
        if not should_continue or i == rounds - 1:
            break

        truncated = truncated or (finish_reason == "length") or near_budget
        used_continuations += 1
        messages.append({"role": "assistant", "content": chunk})
        messages.append(
            {
                "role": "user",
                "content": (
                    "Continue from where you stopped. Do not repeat earlier text. "
                    "Complete all remaining sections and end with exactly: END OF ESTIMATE"
                ),
            }
        )

    raw_output = _clean_output("\n".join(c for c in chunks if c))
    status = "ok" if raw_output and len(raw_output.strip()) >= 30 else "empty_output"

    return {
        "status": status,
        "raw_output": raw_output,
        "prompt_tokens": total_prompt_tokens,
        "completion_tokens": total_completion_tokens,
        "finish_reason": finish_reason,
        "truncated": truncated,
        "used_continuations": used_continuations,
        "has_end_marker": END_MARKER in raw_output,
    }


def main() -> int:
    args = _parse_args()
    checkpoint_path = Path(args.checkpoint)
    image_dir = Path(args.image_dir)

    if checkpoint_path.exists() and not args.resume and not args.fresh:
        print(f"Checkpoint exists at {checkpoint_path}. Use --resume or --fresh.")
        return 1

    checkpoint = _load_checkpoint(checkpoint_path, image_dir, fresh=args.fresh)
    statuses = _status_by_id(checkpoint["results"])

    try:
        collection = _get_collection()
        docs = list(collection.find({}))
    except Exception as exc:
        print(f"MongoDB error: {exc}")
        return 1

    if args.limit is not None:
        docs = docs[: args.limit]

    if args.retry_failed:
        pending = [d for d in docs if statuses.get(str(d.get("_id"))) != "ok"]
        checkpoint["results"] = [r for r in checkpoint["results"] if statuses.get(str(r.get("item_id"))) == "ok"]
    else:
        pending = [d for d in docs if str(d.get("_id")) not in statuses]

    if not pending:
        print("Nothing to process.")
        _save_checkpoint(checkpoint_path, checkpoint)
        return 0

    print(f"Pending items: {len(pending)}")
    print(f"Checkpoint: {checkpoint_path}")

    llm = build_gemma_model(model_path=args.model_path, mmproj_path=args.mmproj_path, n_ctx=args.n_ctx)
    summary = checkpoint["summary"]
    temp_dir = checkpoint_path.parent / "gemma_reasoning_temp_images"

    for idx, doc in enumerate(pending, start=1):
        item_id = str(doc.get("_id"))
        barcode = _barcode(doc)
        image_path = _resolve_local_image(image_dir, barcode)
        image_source = "local"

        if image_path is None and barcode:
            image_path = _download_temp_image(barcode, temp_dir)
            image_source = "downloaded" if image_path else "missing"

        record: dict[str, Any] = {
            "item_id": item_id,
            "barcode": barcode,
            "product_name": doc.get("product_name_fr") or doc.get("product_name") or "",
            "brand": doc.get("brands") or "",
            "quantity": doc.get("quantity") or "",
            "image_path": str(image_path) if image_path else None,
            "image_source": image_source,
            "status": "pending",
            "created_at": datetime.now().isoformat(),
        }

        if image_path is None:
            record["status"] = "missing_image"
            record["error"] = "No local image and no downloadable barcode image"
            summary["missing_image"] += 1
            summary["processed"] += 1
            checkpoint["results"].append(record)
            _save_checkpoint(checkpoint_path, checkpoint)
            print(f"[{idx}/{len(pending)}] {barcode or item_id} missing image")
            continue

        try:
            result = _reason_single(
                llm,
                image_path=image_path,
                temp=args.temp,
                max_tokens=args.max_tokens,
                max_continuations=args.max_continuations,
                min_output_chars=args.min_output_chars,
            )

            retry_count = 0
            while retry_count < args.retries and result.get("status") != "ok":
                retry_count += 1
                result = _reason_single(
                    llm,
                    image_path=image_path,
                    temp=args.temp,
                    max_tokens=min(2200, int(args.max_tokens * 1.4)),
                    max_continuations=args.max_continuations,
                    min_output_chars=args.min_output_chars,
                )

            record.update(
                {
                    "status": result.get("status"),
                    "raw_output": result.get("raw_output"),
                    "prompt_tokens": result.get("prompt_tokens"),
                    "completion_tokens": result.get("completion_tokens"),
                    "finish_reason": result.get("finish_reason"),
                    "truncated": result.get("truncated"),
                    "used_continuations": result.get("used_continuations"),
                    "has_end_marker": result.get("has_end_marker"),
                }
            )

            if record["status"] == "ok":
                summary["ok"] += 1
            else:
                summary["empty_output"] += 1

        except Exception as exc:
            record["status"] = "error"
            record["error"] = str(exc)
            summary["error"] += 1

        summary["processed"] += 1
        checkpoint["results"].append(record)
        _save_checkpoint(checkpoint_path, checkpoint)
        print(f"[{idx}/{len(pending)}] {barcode or item_id} -> {record['status']}")

    print("Done")
    print(
        "processed={processed} ok={ok} empty_output={empty_output} missing_image={missing_image} error={error}".format(
            **summary
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
