#!/usr/bin/env python3
"""clean2_rmse_eval.py

Evaluate structured plastic-weight predictions from llama.cpp against the
validated MongoDB collection `packagings_with_weights_cleaned` and compute RMSE.

This script reuses the model presets and JSON normalization logic from
`clean2_llama_cpp.py`, but loads each model only once so it is practical for
batch evaluation.

Output
------
* Per-document JSONL or CSV rows with:
  - real_plastic_weight_g
  - predicted_plastic_weight_g
  - absolute_error_g
  - squared_error_g
  - raw model output
  - normalized JSON
* A summary JSON printed to stdout with RMSE and MAE.

Example
-------
    python experiments/Modelestimateplastics/clean2_rmse_eval.py \
        --model qwen2p5_vl_7b \
        --limit 10 \
        --output results/qwen2p5_eval.jsonl

If you want to compare both presets in one run:

    python experiments/Modelestimateplastics/clean2_rmse_eval.py \
        --compare --limit 10
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import pymongo


BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from clean2_llama_cpp import (  # noqa: E402
    HAS_LLAMA_CPP,
    MODEL_PRESETS,
    PROMPT,
    _encode_image,
    _extract_json_payload,
    _normalize_item,
    _normalize_response,
    build_llama_model,
)


MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DB_NAME = "off"
COLLECTION_NAME = "packagings_with_weights_cleaned"
DEFAULT_IMAGE_ROOT = os.environ.get(
    "CLEAN2_IMAGE_ROOT",
    "/home/arthur/Desktop/resser-quanti/cleandataset/data/final_dataset",
)
DEFAULT_OUTPUT = os.environ.get("CLEAN2_RMSE_OUTPUT", str(BASE_DIR / "clean2_rmse_results.jsonl"))

PLASTIC_MATERIAL_HINTS = [
    "plastic",
    "polyethylene",
    "polypropylene",
    "polystyrene",
    "pvc",
    "pet",
    "hdpe",
    "ldpe",
    "pe-hd",
    "pe-ld",
    "pp",
    "ps",
    "pete",
    "pa",
    "pve",
    "polycarbonate",
    "rpet",
]


def _parse_weight_to_grams(value: Any) -> float:
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        return 0.0

    text = value.strip().lower()
    match = re.search(r"([0-9]+(?:[\.,][0-9]+)?)\s*(g|kg|mg|ml|l|cl)?", text, re.I)
    if not match:
        return 0.0

    amount = float(match.group(1).replace(",", "."))
    unit = (match.group(2) or "g").lower()
    if unit == "kg":
        amount *= 1000.0
    elif unit == "mg":
        amount /= 1000.0
    return amount


def _is_plastic_material(material: Any) -> bool:
    if not isinstance(material, str):
        return False
    lower = material.lower()
    if not any(token in lower for token in PLASTIC_MATERIAL_HINTS):
        return False
    if any(exclusion in lower for exclusion in ["metal", "paper", "cardboard", "glass"]):
        specific = [token for token in PLASTIC_MATERIAL_HINTS if token != "plastic"]
        if not any(token in lower for token in specific):
            return False
    return True


def _real_plastic_weight_g(doc: dict[str, Any]) -> float:
    packagings = doc.get("packagings", [])
    total = 0.0

    if isinstance(packagings, list):
        for packaging in packagings:
            if not isinstance(packaging, dict):
                continue
            material = packaging.get("material", "")
            if not _is_plastic_material(material):
                continue
            weight = packaging.get("weight_measured") or packaging.get("weight")
            total += _parse_weight_to_grams(weight)

    if total <= 0.0:
        fallback = doc.get("plastic_weight_g")
        if fallback is not None:
            total = _parse_weight_to_grams(fallback)

    return float(total)


def _locate_image_path(doc: dict[str, Any], image_root: Path) -> Path | None:
    candidates: list[str] = []

    for field in ["image_path", "image", "image_file", "photo_path", "path"]:
        value = doc.get(field)
        if isinstance(value, str) and value.strip():
            candidates.append(value.strip())

    barcode = str(doc.get("barcode") or doc.get("code") or doc.get("_id") or "").strip()
    if barcode:
        candidates.extend(
            [
                f"{barcode}.jpg",
                f"{barcode}.jpeg",
                f"{barcode}.png",
            ]
        )

    for candidate in candidates:
        path = Path(candidate)
        if path.exists():
            return path

        relative = image_root / candidate.lstrip("/")
        if relative.exists():
            return relative

        basename = image_root / Path(candidate).name
        if basename.exists():
            return basename

    return None


def _extract_predicted_total_g(normalized: Any) -> float:
    if not normalized:
        return 0.0

    if isinstance(normalized, dict) and "plastics" in normalized:
        items = normalized.get("plastics", [])
    elif isinstance(normalized, list):
        items = normalized
    else:
        items = []

    total = 0.0
    for item in items:
        if not isinstance(item, dict):
            continue
        item = _normalize_item(item) or item
        total += _parse_weight_to_grams(item.get("weight_grams") or item.get("weight_or_volume_text"))
    return float(total)


def _make_messages(image_b64: str) -> list[dict[str, Any]]:
    image_url = f"data:image/jpeg;base64,{image_b64}"
    return [
        {
            "role": "system",
            "content": "You are a precise vision assistant. Return only the requested JSON fields.",
        },
        {
            "role": "user",
            "content": [
                {"type": "text", "text": PROMPT},
                {"type": "image_url", "image_url": {"url": image_url}},
            ],
        },
    ]


def _predict_one(client: Any, image_path: Path, temp: float, max_tokens: int) -> dict[str, Any]:
    image_b64 = _encode_image(str(image_path))
    messages = _make_messages(image_b64)
    response = client.create_chat_completion(
        messages=messages,
        temperature=temp,
        max_tokens=max_tokens,
        stream=False,
    )
    raw_text = response["choices"][0]["message"]["content"]
    parsed = _extract_json_payload(raw_text)

    if isinstance(parsed, dict) and not parsed:
        normalized: dict[str, Any] = {}
    elif isinstance(parsed, dict) and "plastics" in parsed:
        normalized = {
            "plastics": [
                normalized_item
                for normalized_item in (
                    _normalize_item(item)
                    for item in parsed.get("plastics", [])
                    if isinstance(item, dict)
                )
                if normalized_item is not None
            ]
        }
        if not normalized["plastics"]:
            normalized = {}
    elif isinstance(parsed, list):
        normalized = {
            "plastics": [
                normalized_item
                for normalized_item in (
                    _normalize_item(item)
                    for item in parsed
                    if isinstance(item, dict)
                )
                if normalized_item is not None
            ]
        }
        if not normalized["plastics"]:
            normalized = {}
    else:
        normalized = _normalize_response(raw_text)

    usage = response.get("usage", {}) if isinstance(response, dict) else {}
    return {
        "raw_text": raw_text,
        "normalized": normalized,
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
    }


def _get_collection(uri: str = MONGO_URI):
    client = pymongo.MongoClient(uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    return client[DB_NAME][COLLECTION_NAME]


def _iter_docs(limit: int = 0, skip: int = 0):
    collection = _get_collection()
    cursor = collection.find({}).skip(skip)
    if limit > 0:
        cursor = cursor.limit(limit)
    return list(cursor)


def evaluate_model(
    *,
    model_key: str,
    docs: list[dict[str, Any]],
    image_root: Path,
    n_ctx: int,
    max_tokens: int,
    temp: float,
) -> dict[str, Any]:
    if model_key not in MODEL_PRESETS:
        raise KeyError(f"Unknown model preset: {model_key}. Available: {', '.join(MODEL_PRESETS)}")

    preset = MODEL_PRESETS[model_key]
    client = build_llama_model(
        model_path=os.path.expanduser(preset.model_path),
        mmproj_path=os.path.expanduser(preset.mmproj_path),
        handler_factory=preset.handler_factory,
        n_ctx=n_ctx,
        min_llama_cpp_version=preset.min_llama_cpp_version,
    )

    rows: list[dict[str, Any]] = []
    total_squared_error = 0.0
    total_abs_error = 0.0
    processed = 0
    skipped = 0
    total_inference_seconds = 0.0

    for index, doc in enumerate(docs, start=1):
        image_path = _locate_image_path(doc, image_root)
        if image_path is None:
            skipped += 1
            continue

        real_weight = _real_plastic_weight_g(doc)
        inference_start = time.perf_counter()
        prediction = _predict_one(client, image_path, temp=temp, max_tokens=max_tokens)
        inference_seconds = time.perf_counter() - inference_start
        total_inference_seconds += inference_seconds

        predicted_weight = _extract_predicted_total_g(prediction["normalized"])
        error = predicted_weight - real_weight
        abs_error = abs(error)
        squared_error = error * error

        total_squared_error += squared_error
        total_abs_error += abs_error
        processed += 1

        rows.append(
            {
                "doc_index": index,
                "_id": str(doc.get("_id", "")),
                "barcode": doc.get("barcode") or doc.get("code") or "",
                "product_name": doc.get("product_name") or doc.get("product_name_fr") or "",
                "image_path": str(image_path),
                "real_plastic_weight_g": round(real_weight, 4),
                "predicted_plastic_weight_g": round(predicted_weight, 4),
                "error_g": round(error, 4),
                "abs_error_g": round(abs_error, 4),
                "squared_error_g": round(squared_error, 4),
                "raw_text": prediction["raw_text"],
                "normalized_json": prediction["normalized"],
                "prompt_tokens": prediction["prompt_tokens"],
                "completion_tokens": prediction["completion_tokens"],
                "inference_seconds": round(inference_seconds, 4),
            }
        )

        print(
            f"[{index}/{len(docs)}] {Path(image_path).name} | real={real_weight:.2f}g | pred={predicted_weight:.2f}g | "
            f"err={error:+.2f}g | {inference_seconds:.2f}s"
        )

    rmse = math.sqrt(total_squared_error / processed) if processed else 0.0
    mae = total_abs_error / processed if processed else 0.0
    avg_inference = total_inference_seconds / processed if processed else 0.0

    return {
        "model_key": model_key,
        "model_label": preset.label,
        "collection": COLLECTION_NAME,
        "processed": processed,
        "skipped": skipped,
        "rmse_g": round(rmse, 4),
        "mae_g": round(mae, 4),
        "avg_inference_seconds": round(avg_inference, 4),
        "rows": rows,
    }


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate llama.cpp outputs against packagings_with_weights_cleaned and compute RMSE.")
    parser.add_argument("--model", default="qwen2p5_vl_7b", choices=sorted(MODEL_PRESETS.keys()), help="Model preset to evaluate. Recommended default: qwen2p5_vl_7b.")
    parser.add_argument("--compare", action="store_true", help="Evaluate both presets and print both summaries.")
    parser.add_argument("--limit", type=int, default=0, help="Process at most N documents (0 = all).")
    parser.add_argument("--skip", type=int, default=0, help="Skip the first N documents before evaluation.")
    parser.add_argument("--image-root", default=DEFAULT_IMAGE_ROOT, help="Root directory used to locate images.")
    parser.add_argument("--n-ctx", type=int, default=2048, help="Context length for llama.cpp.")
    parser.add_argument("--max-tokens", type=int, default=96, help="Maximum output tokens.")
    parser.add_argument("--temp", type=float, default=0.1, help="Sampling temperature.")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="Output file path (.jsonl or .csv).")
    parser.add_argument("--format", choices=["jsonl", "csv"], default="jsonl", help="Output format for per-row results.")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()

    if not HAS_LLAMA_CPP:
        print("llama-cpp-python is not installed in this environment.")
        return 1

    image_root = Path(args.image_root)
    docs = _iter_docs(limit=args.limit, skip=args.skip)
    if not docs:
        print(f"No documents found in {COLLECTION_NAME}.")
        return 1

    model_keys = [args.model]
    if args.compare:
        model_keys = ["qwen2p5_vl_7b", "qwen3p5_9b", "gemma4_e4b_it"]

    all_summaries: list[dict[str, Any]] = []
    for model_key in model_keys:
        summary = evaluate_model(
            model_key=model_key,
            docs=docs,
            image_root=image_root,
            n_ctx=args.n_ctx,
            max_tokens=args.max_tokens,
            temp=args.temp,
        )
        all_summaries.append(summary)

    output_path = Path(args.output)
    if args.compare:
        payload = {
            "collection": COLLECTION_NAME,
            "image_root": str(image_root),
            "summaries": [
                {k: v for k, v in summary.items() if k != "rows"}
                for summary in all_summaries
            ],
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        summary = all_summaries[0]
        rows = summary["rows"]
        if args.format == "jsonl":
            _write_jsonl(output_path, rows)
        else:
            _write_csv(output_path, rows)

        print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=2, ensure_ascii=False))
        print(f"Saved per-row results to {output_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())