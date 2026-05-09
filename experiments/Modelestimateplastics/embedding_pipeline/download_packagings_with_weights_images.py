#!/usr/bin/env python3
"""Download packaging images for packagings_with_weights using cleaned-dataset logic."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pymongo

S3_BUCKET = "openfoodfacts-images"
DEFAULT_MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent / "images_packaging_from_weights"
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CLEANED_IMAGE_DIR = PROJECT_ROOT / "cleandataset" / "data" / "final_dataset"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Download OFF images for packagings_with_weights.")
    parser.add_argument("--mongo-uri", default=DEFAULT_MONGO_URI)
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--timeout", type=int, default=12)
    parser.add_argument("--force", action="store_true", help="Redownload even if output image exists")
    parser.add_argument("--estimate-only", action="store_true", help="Only print storage estimate and exit")
    parser.add_argument("--checkpoint-path", default=None, help="JSON checkpoint path")
    parser.add_argument("--retry-failed", action="store_true", help="Retry barcodes that previously failed")
    parser.add_argument("--verbose", action="store_true", help="Print per-item download details")
    parser.add_argument("--workers", type=int, default=4, help="Parallel download workers")
    parser.add_argument(
        "--fast-mode",
        action="store_true",
        help="Speed-first mode: short timeouts, no S3 listing, static OFF URL guesses only",
    )
    return parser.parse_args()


def get_collection(mongo_uri: str):
    client = pymongo.MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    return client["off"]["packagings_with_weights"]


def fetch_url_bytes(url: str, timeout: int) -> tuple[bytes | None, str | None]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) OFF image downloader",
            "Accept": "image/*,application/json;q=0.9,*/*;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.read(), None
    except urllib.error.HTTPError as exc:
        return None, f"HTTP {exc.code} {exc.reason}"
    except urllib.error.URLError as exc:
        return None, f"URL error: {exc.reason}"
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"


def split_barcode_path(barcode: str) -> str:
    if len(barcode) <= 3:
        return barcode
    groups = [barcode[i : i + 3] for i in range(0, len(barcode), 3)]
    return "/".join(groups)


def aws_s3_list_keys(prefix: str) -> list[str]:
    cmd = ["aws", "s3", "ls", "--no-sign-request", f"s3://{S3_BUCKET}/{prefix}"]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=20, check=False)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []
    if result.returncode != 0:
        return []
    keys: list[str] = []
    for line in result.stdout.splitlines():
        parts = line.strip().split()
        if len(parts) < 4:
            continue
        filename = parts[-1]
        if filename.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            keys.append(f"{prefix}{filename}")
    return keys


def s3_image_urls(barcode: str) -> list[str]:
    if not barcode or not barcode.isdigit():
        return []
    prefixes: list[str] = []
    if len(barcode) >= 13:
        split_path = "/".join([barcode[:3], barcode[3:6], barcode[6:9], barcode[9:], barcode[9:]])
        prefixes.append(f"data/{split_path}/")
    prefixes.append(f"data/{barcode}/")

    for prefix in prefixes:
        keys = aws_s3_list_keys(prefix)
        if not keys:
            continue
        jpgs = [k for k in keys if re.search(r"/\d+\.jpg$", k, re.IGNORECASE)]
        if not jpgs:
            jpgs = [k for k in keys if re.search(r"/\d+\.(?:400|200|100)\.jpg$", k, re.IGNORECASE)]
        if not jpgs:
            jpgs = keys
        return [f"https://{S3_BUCKET}.s3.amazonaws.com/{key}" for key in jpgs[:5]]
    return []


def static_off_image_urls(barcode: str) -> list[str]:
    """Best-effort fallback URLs when API/S3 listing fails."""
    if not barcode or not barcode.isdigit():
        return []
    split_path = split_barcode_path(barcode)
    base = f"https://images.openfoodfacts.org/images/products/{split_path}"
    candidates = [
        f"{base}/front_fr.400.jpg",
        f"{base}/front_en.400.jpg",
        f"{base}/front.400.jpg",
        f"{base}/1.jpg",
        f"{base}/2.jpg",
    ]
    return candidates


def off_api_image_urls(barcode: str, timeout: int) -> list[str]:
    if not barcode:
        return []
    api_url = f"https://world.openfoodfacts.org/api/v0/product/{barcode}.json"
    raw, err = fetch_url_bytes(api_url, timeout=timeout)
    if err or not raw:
        return []
    try:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception:
        return []
    product = payload.get("product") if isinstance(payload.get("product"), dict) else payload
    if not isinstance(product, dict):
        return []
    urls: list[str] = []
    for key in ("image_url", "image_front_url", "image_front_small_url", "image_front_thumb_url"):
        value = product.get(key)
        if isinstance(value, str) and value.strip():
            urls.append(value.strip())
    images = product.get("images")
    if isinstance(images, dict):
        front = images.get("front")
        if isinstance(front, dict):
            for key in ("display", "small", "thumb"):
                value = front.get(key)
                if isinstance(value, str) and value.strip():
                    urls.append(value.strip())
    return list(dict.fromkeys(urls))


def fetch_url_with_retries(url: str, timeout: int, attempts: int = 3) -> tuple[bytes | None, str | None]:
    last_error: str | None = None
    for attempt in range(1, attempts + 1):
        data, err = fetch_url_bytes(url, timeout=timeout)
        if data:
            return data, None
        last_error = err
        if attempt < attempts:
            time.sleep(0.6 * attempt)
    return None, last_error


def estimate_size(output_dir: Path, expected_count: int) -> None:
    cleaned = DEFAULT_CLEANED_IMAGE_DIR
    if not cleaned.exists():
        print(f"Could not estimate from {cleaned}: folder not found", file=sys.stderr)
        return
    files = [p for p in cleaned.iterdir() if p.is_file()]
    if not files:
        print("Could not estimate: no files in cleaned final_dataset", file=sys.stderr)
        return
    total = sum(p.stat().st_size for p in files)
    avg = total / len(files)
    projected = avg * expected_count
    print(f"Estimated average image size from cleaned dataset: {avg/1024:.1f} KB", file=sys.stderr)
    print(
        f"Estimated size for {expected_count} images in {output_dir}: "
        f"{projected/1024/1024:.1f} MB ({projected/1024/1024/1024:.2f} GB)",
        file=sys.stderr,
    )


def load_checkpoint(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"processed_ok": {}, "processed_failed": {}}
    try:
        payload = json.loads(path.read_text())
    except Exception:
        return {"processed_ok": {}, "processed_failed": {}}
    payload.setdefault("processed_ok", {})
    payload.setdefault("processed_failed", {})
    return payload


def save_checkpoint(path: Path, checkpoint: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(checkpoint, indent=2, sort_keys=True))


def download_one(
    barcode: str,
    out_path: Path,
    timeout: int,
    retries: int,
    include_s3_listing: bool,
) -> dict[str, Any]:
    started = time.perf_counter()
    urls = off_api_image_urls(barcode, timeout=timeout)
    if include_s3_listing:
        urls += s3_image_urls(barcode)
    urls += static_off_image_urls(barcode)
    urls = list(dict.fromkeys(urls))
    image_bytes = None
    last_error = "No URL candidate"
    last_url = ""
    for url in urls:
        image_bytes, err = fetch_url_with_retries(url, timeout=timeout, attempts=retries)
        if image_bytes:
            last_url = url
            break
        last_error = err or "empty response"
        last_url = url

    elapsed = time.perf_counter() - started
    if image_bytes:
        out_path.write_bytes(image_bytes)
        return {
            "barcode": barcode,
            "status": "downloaded",
            "path": str(out_path),
            "bytes": len(image_bytes),
            "url": last_url,
            "elapsed": elapsed,
        }
    return {
        "barcode": barcode,
        "status": "failed",
        "error": last_error,
        "url": last_url,
        "candidate_count": len(urls),
        "elapsed": elapsed,
    }


def main() -> int:
    args = parse_args()
    out_dir = Path(args.output_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    checkpoint_path = Path(args.checkpoint_path).expanduser() if args.checkpoint_path else out_dir / "download_checkpoint.json"
    checkpoint = load_checkpoint(checkpoint_path)
    effective_timeout = min(args.timeout, 5) if args.fast_mode else args.timeout
    retries = 1 if args.fast_mode else 3
    include_s3_listing = not args.fast_mode
    if args.fast_mode:
        print(
            f"Fast mode enabled: timeout={effective_timeout}s retries={retries} include_s3_listing={include_s3_listing}",
            file=sys.stderr,
        )

    processed_ok = checkpoint.get("processed_ok", {})
    processed_failed = checkpoint.get("processed_failed", {})

    coll = get_collection(args.mongo_uri)
    docs = list(coll.find({"packagings.0": {"$exists": True}}, {"barcode": 1, "code": 1, "_id": 1}))
    if args.limit:
        docs = docs[: args.limit]
    barcodes: list[str] = []
    seen: set[str] = set()
    missing_barcode = 0
    for doc in docs:
        barcode = str(doc.get("barcode") or doc.get("code") or doc.get("_id") or "").strip()
        if not barcode:
            missing_barcode += 1
            continue
        if barcode in seen:
            continue
        seen.add(barcode)
        barcodes.append(barcode)
    expected = len(barcodes)
    estimate_size(out_dir, expected)
    if args.estimate_only:
        return 0

    ok = 0
    failed = 0
    skipped = 0
    skipped_checkpoint = 0
    queued_tasks: list[tuple[int, str, Path]] = []
    processed_counter = 0
    for barcode in barcodes:
        processed_counter += 1
        if not args.force and barcode in processed_ok:
            skipped_checkpoint += 1
            if args.verbose:
                print(f"[{processed_counter}/{expected}] {barcode} checkpoint-skip(ok)", file=sys.stderr)
            continue
        if not args.force and (not args.retry_failed) and barcode in processed_failed:
            skipped_checkpoint += 1
            if args.verbose:
                print(f"[{processed_counter}/{expected}] {barcode} checkpoint-skip(failed)", file=sys.stderr)
            continue

        out_path = out_dir / f"{barcode}.jpg"
        if out_path.exists() and not args.force:
            skipped += 1
            processed_ok[barcode] = {"status": "existing", "path": str(out_path)}
            processed_failed.pop(barcode, None)
            if args.verbose:
                print(f"[{processed_counter}/{expected}] {barcode} existing (0.00s)", file=sys.stderr)
            continue

        queued_tasks.append((processed_counter, barcode, out_path))

    completed = 0
    completed_started = time.perf_counter()
    workers = max(1, args.workers)
    if queued_tasks:
        print(f"Starting parallel download with workers={workers} for {len(queued_tasks)} barcodes", file=sys.stderr)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        future_map = {
            executor.submit(download_one, barcode, out_path, effective_timeout, retries, include_s3_listing): (position, barcode)
            for position, barcode, out_path in queued_tasks
        }
        for future in concurrent.futures.as_completed(future_map):
            position, barcode = future_map[future]
            result = future.result()
            completed += 1

            if result["status"] == "downloaded":
                ok += 1
                processed_ok[barcode] = {"status": "downloaded", "path": result["path"]}
                processed_failed.pop(barcode, None)
                if args.verbose:
                    kb = float(result["bytes"]) / 1024
                    print(
                        f"[{position}/{expected}] {barcode} downloaded {kb:.1f}KB in {result['elapsed']:.2f}s "
                        f"url={result['url']}",
                        file=sys.stderr,
                    )
            else:
                failed += 1
                processed_failed[barcode] = {"status": "failed", "error": result["error"]}
                if args.verbose:
                    print(
                        f"[{position}/{expected}] {barcode} failed in {result['elapsed']:.2f}s "
                        f"error={result['error']} candidates={result.get('candidate_count', 0)} "
                        f"last_url={result['url']}",
                        file=sys.stderr,
                    )

            global_progress = skipped + skipped_checkpoint + completed
            elapsed_total = max(1e-6, time.perf_counter() - completed_started)
            mean_sec_per_processed = elapsed_total / max(1, completed)
            per_min = 60.0 / mean_sec_per_processed
            remaining = max(0, expected - global_progress)
            eta_seconds = remaining * mean_sec_per_processed
            if global_progress % 50 == 0 or global_progress == expected:
                save_checkpoint(checkpoint_path, checkpoint)
                print(
                    f"Progress {global_progress}/{expected} | ok={ok} skipped={skipped} failed={failed} "
                    f"checkpoint_skipped={skipped_checkpoint} | mean={mean_sec_per_processed:.2f}s/item "
                    f"({per_min:.1f} item/min) | eta={eta_seconds/60:.1f} min",
                    file=sys.stderr,
                )

    save_checkpoint(checkpoint_path, checkpoint)
    print(
        f"Done. downloaded={ok} skipped_existing={skipped} failed={failed} missing_barcode={missing_barcode} "
        f"checkpoint_skipped={skipped_checkpoint} output_dir={out_dir} checkpoint={checkpoint_path}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
