#!/usr/bin/env python3
"""Run Gemma analysis on the cleaned dataset with JSON checkpointing.

This script reads documents from `off.packagings_with_weights_cleaned`, looks
for the saved image in `cleandataset/data/final_dataset/`, runs Gemma vision
analysis, and writes a resumable JSON checkpoint after each item.

Usage
-----
    python gemma_cleaned_dataset_checkpoint.py \
        --checkpoint data/gemma_cleaned_checkpoint.json

Optional environment variables:
    - MONGO_URI: MongoDB connection string (default: mongodb://localhost:27017/)
    - GEMMA4_E4B_MODEL_PATH: Gemma GGUF path
    - GEMMA4_E4B_MMPROJ_PATH: Gemma mmproj path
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
    enrich_single_image,
)
from validator_ui import download_image_with_diagnostics  # noqa: E402


MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DB_NAME = "off"
COLLECTION_CLEANED = "packagings_with_weights_cleaned"
DEFAULT_IMAGE_DIR = BASE_DIR / "data" / "final_dataset"
DEFAULT_CHECKPOINT = BASE_DIR / "data" / "gemma_cleaned_checkpoint.json"


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Gemma analysis on the cleaned dataset with checkpointing.")
    parser.add_argument("--checkpoint", default=str(DEFAULT_CHECKPOINT), help="Path to the JSON checkpoint file.")
    parser.add_argument("--image-dir", default=str(DEFAULT_IMAGE_DIR), help="Directory with validated images.")
    parser.add_argument("--limit", type=int, default=None, help="Optional limit for quick testing.")
    parser.add_argument("--resume", action="store_true", help="Resume from an existing checkpoint file.")
    parser.add_argument("--fresh", action="store_true", help="Ignore any existing checkpoint and start over.")
    parser.add_argument("--n-ctx", type=int, default=2048, help="Gemma context length.")
    parser.add_argument("--max-tokens", type=int, default=220, help="Maximum generation tokens.")
    parser.add_argument("--temp", type=float, default=0.1, help="Sampling temperature.")
    parser.add_argument("--model-path", default=DEFAULT_GEMMA_MODEL, help="Gemma GGUF model path.")
    parser.add_argument("--mmproj-path", default=DEFAULT_GEMMA_MMPROJ, help="Gemma mmproj path.")
    return parser.parse_args()


def _get_collection():
    client = pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    db = client[DB_NAME]
    return db[COLLECTION_CLEANED]


def _load_checkpoint(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "dataset": COLLECTION_CLEANED,
            "image_dir": None,
            "results": [],
            "summary": {
                "processed": 0,
                "ok": 0,
                "missing_image": 0,
                "error": 0,
            },
        }

    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    if "results" not in data:
        data["results"] = []
    if "summary" not in data:
        data["summary"] = {"processed": 0, "ok": 0, "missing_image": 0, "error": 0}
    return data


def _save_checkpoint(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload["updated_at"] = datetime.now().isoformat()
    temp_path = path.with_suffix(path.suffix + ".tmp")
    with temp_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False, default=str)
    temp_path.replace(path)


def _get_barcode(doc: dict[str, Any]) -> str:
    barcode = doc.get("barcode") or doc.get("code") or ""
    return str(barcode).strip()


def _resolve_image_path(image_dir: Path, barcode: str) -> Path | None:
    candidates = [
        image_dir / f"{barcode}.jpg",
        image_dir / f"{barcode}.jpeg",
        image_dir / f"{barcode}.png",
        image_dir / f"{barcode}.webp",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _download_image_to_tempfile(barcode: str, temp_dir: Path) -> Path | None:
    result = download_image_with_diagnostics(barcode)
    image_data = result.get("image")
    if not image_data:
        return None

    image_b64 = image_data
    if image_b64.startswith("data:image"):
        image_b64 = image_b64.split(",", 1)[1]

    image_bytes = base64.b64decode(image_b64)
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_path = temp_dir / f"{barcode}.jpg"
    with temp_path.open("wb") as handle:
        handle.write(image_bytes)
    return temp_path


def _existing_result_ids(results: list[dict[str, Any]]) -> set[str]:
    ids: set[str] = set()
    for result in results:
        item_id = result.get("item_id")
        if item_id:
            ids.add(str(item_id))
    return ids


def main() -> int:
    args = _parse_args()
    checkpoint_path = Path(args.checkpoint)
    image_dir = Path(args.image_dir)

    try:
        collection = _get_collection()
        total_docs = collection.count_documents({})
    except Exception as exc:
        print(f"Failed to connect to MongoDB: {exc}")
        return 1

    checkpoint = _load_checkpoint(checkpoint_path)
    if args.fresh:
        checkpoint = {
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "dataset": COLLECTION_CLEANED,
            "image_dir": str(image_dir),
            "results": [],
            "summary": {"processed": 0, "ok": 0, "missing_image": 0, "error": 0},
        }

    checkpoint["dataset"] = COLLECTION_CLEANED
    checkpoint["image_dir"] = str(image_dir)

    completed_ids = _existing_result_ids(checkpoint["results"])
    if not args.resume and not args.fresh and checkpoint_path.exists():
        print(f"Checkpoint exists at {checkpoint_path}. Use --resume to continue or --fresh to restart.")
        return 1

    documents = list(collection.find({}))
    if args.limit is not None:
        documents = documents[: args.limit]

    pending_docs = [doc for doc in documents if str(doc.get("_id")) not in completed_ids]

    if not pending_docs:
        print("Nothing to do. All selected items are already in the checkpoint.")
        _save_checkpoint(checkpoint_path, checkpoint)
        return 0

    print(f"Found {total_docs} cleaned documents, processing {len(pending_docs)} pending items.")
    print(f"Writing checkpoint to {checkpoint_path}")

    llm = build_gemma_model(model_path=args.model_path, mmproj_path=args.mmproj_path, n_ctx=args.n_ctx)

    summary = checkpoint["summary"]
    summary.setdefault("processed", 0)
    summary.setdefault("ok", 0)
    summary.setdefault("missing_image", 0)
    summary.setdefault("error", 0)

    temp_image_dir = checkpoint_path.parent / "gemma_temp_images"

    for index, doc in enumerate(pending_docs, start=1):
        item_id = str(doc.get("_id"))
        barcode = _get_barcode(doc)
        image_path = _resolve_image_path(image_dir, barcode) if barcode else None
        image_source = "local"

        if image_path is None and barcode:
            image_path = _download_image_to_tempfile(barcode, temp_image_dir)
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
        }

        if image_path is None:
            record["status"] = "missing_image"
            record["error"] = "No image found in final_dataset or via barcode download"
            summary["missing_image"] += 1
            checkpoint["results"].append(record)
            summary["processed"] += 1
            _save_checkpoint(checkpoint_path, checkpoint)
            print(f"[{index}/{len(pending_docs)}] {barcode or item_id} missing image")
            continue

        try:
            result = enrich_single_image(
                llm=llm,
                image_path=image_path,
                temp=args.temp,
                max_tokens=args.max_tokens,
            )
            record.update(result)
            record["status"] = result.get("status", "ok")
            if record["status"] == "ok":
                summary["ok"] += 1
            else:
                summary["error"] += 1
        except Exception as exc:
            record["status"] = "error"
            record["error"] = str(exc)
            summary["error"] += 1

        checkpoint["results"].append(record)
        summary["processed"] += 1
        _save_checkpoint(checkpoint_path, checkpoint)
        print(f"[{index}/{len(pending_docs)}] {barcode or item_id} -> {record['status']}")

    print("Done")
    print(f"checkpoint: {checkpoint_path}")
    print(f"processed={summary['processed']} ok={summary['ok']} missing_image={summary['missing_image']} error={summary['error']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())