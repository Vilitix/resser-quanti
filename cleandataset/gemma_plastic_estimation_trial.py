#!/usr/bin/env python3
"""Experimental Gemma plastic-estimation batch with checkpointing.

Goal
----
Run Gemma on cleaned dataset images with a prompt focused on plastic mass
estimation. Outputs are saved to a dedicated checkpoint JSON file so you can
iterate on prompts without impacting the main enrichment pipeline.

Usage
-----
    python cleandataset/gemma_plastic_estimation_trial.py --resume
    python cleandataset/gemma_plastic_estimation_trial.py --fresh --limit 20
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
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
DEFAULT_CHECKPOINT = BASE_DIR / "data" / "gemma_plastic_estimation_checkpoint.json"

PROMPT = (
    "Estimate ONLY the plastic packaging mass visible in this product image. "
    "Be conservative and provide uncertainty ranges. "
    "Respond with valid JSON only using this exact schema: "
    "{"
    "\"object\": string,"
    "\"packaging_components\": ["
    "{\"part\": string, \"material_guess\": string, \"plastic_probability\": number, "
    "\"estimated_weight_g\": number, \"min_weight_g\": number, \"max_weight_g\": number, "
    "\"confidence\": number, \"why\": string}"
    "],"
    "\"total_plastic_estimated_g\": number,"
    "\"total_plastic_min_g\": number,"
    "\"total_plastic_max_g\": number,"
    "\"assumptions\": [string],"
    "\"notes\": string"
    "}. "
    "Rules: plastic_probability and confidence are between 0 and 1. "
    "Use 0 for unknown values, do not leave fields empty."
)

STOP = ["<turn|>", "<|channel|>", "```"]

REPAIR_PROMPT_TEMPLATE = (
    "Transform the draft below into valid JSON only, following this schema exactly: "
    "{"
    "\"object\": string,"
    "\"packaging_components\": ["
    "{\"part\": string, \"material_guess\": string, \"plastic_probability\": number, "
    "\"estimated_weight_g\": number, \"min_weight_g\": number, \"max_weight_g\": number, "
    "\"confidence\": number, \"why\": string}"
    "],"
    "\"total_plastic_estimated_g\": number,"
    "\"total_plastic_min_g\": number,"
    "\"total_plastic_max_g\": number,"
    "\"assumptions\": [string],"
    "\"notes\": string"
    "}. "
    "Output only JSON, no prose, no markdown fences. "
    "If a value is unknown, set numeric fields to 0 and text fields to \"unknown\".\n\n"
    "Draft:\n__DRAFT__"
)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Experimental Gemma plastic estimation on cleaned dataset.")
    parser.add_argument("--checkpoint", default=str(DEFAULT_CHECKPOINT), help="Path to checkpoint JSON.")
    parser.add_argument("--image-dir", default=str(DEFAULT_IMAGE_DIR), help="Path to saved final images.")
    parser.add_argument("--limit", type=int, default=None, help="Optional limit for trial runs.")
    parser.add_argument("--resume", action="store_true", help="Resume existing checkpoint.")
    parser.add_argument("--fresh", action="store_true", help="Start a new checkpoint from scratch.")
    parser.add_argument("--retry-failed", action="store_true", help="Re-run rows with non-ok status when resuming.")
    parser.add_argument("--n-ctx", type=int, default=3072, help="Gemma context length.")
    parser.add_argument("--max-tokens", type=int, default=900, help="Generation token budget.")
    parser.add_argument("--temp", type=float, default=0.0, help="Sampling temperature.")
    parser.add_argument("--retries", type=int, default=2, help="Extra attempts when output is empty/non-JSON.")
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
        "mode": "plastic_estimation_trial",
        "results": [],
        "summary": {
            "processed": 0,
            "ok": 0,
            "json_ok": 0,
            "json_parse_error": 0,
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
    payload["mode"] = "plastic_estimation_trial"
    return payload


def _save_checkpoint(path: Path, payload: dict[str, Any]) -> None:
    payload["updated_at"] = datetime.now().isoformat()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False, default=str)
    tmp.replace(path)


def _existing_ids(results: list[dict[str, Any]]) -> set[str]:
    out: set[str] = set()
    for row in results:
        item_id = str(row.get("item_id", "")).strip()
        if item_id:
            out.add(item_id)
    return out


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


def _extract_json(raw_text: str) -> tuple[dict[str, Any] | None, str | None]:
    text = raw_text.strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed, None
    except Exception:
        pass

    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        return None, "No JSON object found in model output"

    chunk = match.group(0)
    try:
        parsed = json.loads(chunk)
        if isinstance(parsed, dict):
            return parsed, None
        return None, "Parsed JSON is not an object"
    except Exception as exc:
        return None, f"JSON parse error: {exc}"


def _estimate_single(llm: Any, image_path: Path, temp: float, max_tokens: int) -> dict[str, Any]:
    image_b64 = encode_image(image_path)
    image_url = f"data:image/jpeg;base64,{image_b64}"

    messages = [
        {
            "role": "system",
            "content": "You are a strict packaging mass estimation assistant. Output JSON only.",
        },
        {
            "role": "user",
            "content": [
                {"type": "text", "text": PROMPT},
                {"type": "image_url", "image_url": {"url": image_url}},
            ],
        },
    ]

    response = llm.create_chat_completion(
        messages=messages,
        temperature=temp,
        max_tokens=max_tokens,
        stop=["```"],
        stream=False,
    )
    raw_output = response["choices"][0]["message"]["content"]
    parsed_json, parse_error = _extract_json(raw_output)

    usage = response.get("usage", {})
    status = "ok" if parse_error is None else "json_parse_error"

    return {
        "status": status,
        "parsed": parsed_json,
        "parse_error": parse_error,
        "raw_output": raw_output,
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
    }


def _repair_json_from_draft(llm: Any, draft_text: str, temp: float, max_tokens: int) -> dict[str, Any]:
    """Second-pass JSON repair from a verbose or truncated draft."""
    repair_prompt = REPAIR_PROMPT_TEMPLATE.replace("__DRAFT__", draft_text[:8000])
    response = llm.create_chat_completion(
        messages=[
            {"role": "system", "content": "You are a strict JSON formatter."},
            {"role": "user", "content": repair_prompt},
        ],
        temperature=temp,
        max_tokens=max_tokens,
        stop=["```"],
        stream=False,
    )

    raw_output = response["choices"][0]["message"]["content"]
    parsed_json, parse_error = _extract_json(raw_output)
    usage = response.get("usage", {})
    return {
        "status": "ok" if parse_error is None else "json_parse_error",
        "parsed": parsed_json,
        "parse_error": parse_error,
        "raw_output": raw_output,
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
    }


def main() -> int:
    args = _parse_args()
    checkpoint_path = Path(args.checkpoint)
    image_dir = Path(args.image_dir)

    if checkpoint_path.exists() and not args.resume and not args.fresh:
        print(f"Checkpoint exists at {checkpoint_path}. Use --resume or --fresh.")
        return 1

    checkpoint = _load_checkpoint(checkpoint_path, image_dir, fresh=args.fresh)
    done_ids = _existing_ids(checkpoint["results"])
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
        pending = [
            d
            for d in docs
            if str(d.get("_id")) not in done_ids or statuses.get(str(d.get("_id"))) != "ok"
        ]
        # Keep only the latest attempt in checkpoint for retried ids.
        keep_results = []
        for row in checkpoint["results"]:
            row_id = str(row.get("item_id", "")).strip()
            if row_id and statuses.get(row_id) != "ok":
                continue
            keep_results.append(row)
        checkpoint["results"] = keep_results
    else:
        pending = [d for d in docs if str(d.get("_id")) not in done_ids]
    if not pending:
        print("Nothing to process.")
        _save_checkpoint(checkpoint_path, checkpoint)
        return 0

    print(f"Pending items: {len(pending)}")
    print(f"Checkpoint: {checkpoint_path}")

    llm = build_gemma_model(model_path=args.model_path, mmproj_path=args.mmproj_path, n_ctx=args.n_ctx)
    summary = checkpoint["summary"]
    temp_dir = checkpoint_path.parent / "gemma_plastic_temp_images"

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
            estimate = _estimate_single(llm, image_path=image_path, temp=args.temp, max_tokens=args.max_tokens)

            attempts = 0
            while attempts < args.retries and estimate.get("status") != "ok":
                attempts += 1
                raw_text = estimate.get("raw_output") or ""

                # If model returned almost nothing, retry image inference with more tokens.
                if len(raw_text.strip()) < 20:
                    estimate = _estimate_single(
                        llm,
                        image_path=image_path,
                        temp=args.temp,
                        max_tokens=min(1800, int(args.max_tokens * 1.5)),
                    )
                    continue

                # Otherwise, run a repair pass to force valid JSON from the draft text.
                repaired = _repair_json_from_draft(
                    llm,
                    draft_text=raw_text,
                    temp=args.temp,
                    max_tokens=min(1200, args.max_tokens),
                )
                if repaired.get("status") == "ok":
                    estimate = {
                        **repaired,
                        "raw_output": raw_text,
                        "repair_output": repaired.get("raw_output"),
                        "prompt_tokens": (estimate.get("prompt_tokens") or 0) + (repaired.get("prompt_tokens") or 0),
                        "completion_tokens": (estimate.get("completion_tokens") or 0) + (repaired.get("completion_tokens") or 0),
                    }
                    break
                estimate = {
                    **estimate,
                    "repair_output": repaired.get("raw_output"),
                    "parse_error": repaired.get("parse_error") or estimate.get("parse_error"),
                    "prompt_tokens": (estimate.get("prompt_tokens") or 0) + (repaired.get("prompt_tokens") or 0),
                    "completion_tokens": (estimate.get("completion_tokens") or 0) + (repaired.get("completion_tokens") or 0),
                }

            record.update(
                {
                    "status": estimate["status"],
                    "gemma_plastic_estimation": estimate.get("parsed"),
                    "raw_output": estimate.get("raw_output"),
                    "repair_output": estimate.get("repair_output"),
                    "parse_error": estimate.get("parse_error"),
                    "prompt_tokens": estimate.get("prompt_tokens"),
                    "completion_tokens": estimate.get("completion_tokens"),
                }
            )

            if estimate["status"] == "ok":
                summary["ok"] += 1
                summary["json_ok"] += 1
            else:
                summary["json_parse_error"] += 1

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
        "processed={processed} ok={ok} json_ok={json_ok} json_parse_error={json_parse_error} missing_image={missing_image} error={error}".format(
            **summary
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())