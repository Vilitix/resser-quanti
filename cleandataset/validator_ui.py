"""
validator_ui.py
===============
Web-based UI for manually validating plastic packaging items.

Features:
- Display random samples from packagings_with_weights_plastic collection
- Show packaging weight information and downloaded images from AWS S3
- User validation: Keep (validated) or Dump (rejected)
- Persist processed items in JSON to avoid re-processing
- Save validated items to cleaned database (packagings_with_weights_cleaned)

Usage
-----
    python validator_ui.py
    
    Then open: http://localhost:5000
    
    Optional environment variables:
    - MONGO_URI: MongoDB connection string (default: mongodb://localhost:27017/)
    - PORT: Flask port (default: 5000)
    - AWS_REGION: AWS region for S3 (default: us-east-1)
"""

import os
import sys
import json
import random
import logging
import subprocess
import pymongo
import boto3
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime
import base64
import re
import urllib.request
import urllib.error

from flask import Flask, render_template, jsonify, request, send_file
from flask_cors import CORS
from botocore import UNSIGNED
from botocore.config import Config

# ============================================================================
# Configuration
# ============================================================================

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
FLASK_PORT = int(os.getenv("PORT", 5000))
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
DB_NAME = "off"
COLLECTION_SOURCE = "packagings_with_weights_plastic"
COLLECTION_TARGET = "packagings_with_weights_cleaned"
IMAGE_DOWNLOAD_TIMEOUT_SECONDS = int(os.getenv("IMAGE_DOWNLOAD_TIMEOUT_SECONDS", "3"))
OFF_API_TIMEOUT_SECONDS = int(os.getenv("OFF_API_TIMEOUT_SECONDS", "5"))

# Data directories
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
FINAL_DATASET_DIR = DATA_DIR / "final_dataset"
PROCESSED_ITEMS_FILE = DATA_DIR / "processed_items.json"
GEMMA_CHECKPOINT_FILE = DATA_DIR / "gemma_cleaned_checkpoint.json"

# AWS S3 setup for Open Food Facts images
S3_BUCKET = "openfoodfacts-images"
S3_REGION = "us-east-1"
_S3_CLIENT = None

logger = logging.getLogger("validator_ui")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)

# ============================================================================
# Setup Directories
# ============================================================================

DATA_DIR.mkdir(exist_ok=True)
FINAL_DATASET_DIR.mkdir(exist_ok=True)

# ============================================================================
# MongoDB Connection
# ============================================================================

def get_db():
    """Get MongoDB database connection."""
    client = pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    return client[DB_NAME]


def get_collection(collection_name: str):
    """Get a specific collection."""
    db = get_db()
    return db[collection_name]


# ============================================================================
# Processed Items Tracking
# ============================================================================

def load_processed_items() -> Dict[str, Any]:
    """Load previously processed items from JSON."""
    if PROCESSED_ITEMS_FILE.exists():
        with open(PROCESSED_ITEMS_FILE, 'r') as f:
            return json.load(f)
    return {"kept": [], "dumped": [], "current_id": None}


def save_processed_items(processed: Dict[str, Any]):
    """Save processed items to JSON."""
    with open(PROCESSED_ITEMS_FILE, 'w') as f:
        json.dump(processed, f, indent=2, default=str)


def load_gemma_checkpoint() -> Dict[str, Any]:
    """Load Gemma checkpoint file if available."""
    if not GEMMA_CHECKPOINT_FILE.exists():
        return {"results": [], "summary": {}}

    try:
        with open(GEMMA_CHECKPOINT_FILE, "r", encoding="utf-8") as f:
            payload = json.load(f)
        if not isinstance(payload, dict):
            return {"results": [], "summary": {}}
        payload.setdefault("results", [])
        payload.setdefault("summary", {})
        return payload
    except Exception as exc:
        logger.warning("[gemma-review] Failed to read checkpoint file: %s", exc)
        return {"results": [], "summary": {}}


def build_gemma_index(results: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Index Gemma outputs by item id and barcode for fast joins."""
    index: Dict[str, Dict[str, Any]] = {}
    for row in results:
        if not isinstance(row, dict):
            continue

        item_id = str(row.get("item_id", "")).strip()
        barcode = str(row.get("barcode", "")).strip()

        if item_id:
            index[f"id:{item_id}"] = row
        if barcode:
            index[f"barcode:{barcode}"] = row
    return index


# ============================================================================
# AWS S3 Image Download
# ============================================================================

def get_s3_image_urls(barcode: str) -> List[str]:
    """
    List available S3 image URLs for a barcode using unsigned S3 directory listings.

    Open Food Facts commonly stores images under a split barcode path, for
    example: s3://openfoodfacts-images/data/327/016/087/2893/2893/1.jpg.
    """
    if not barcode:
        return []
    
    if not barcode.isdigit():
        return []

    urls: List[str] = []
    prefixes: List[str] = []

    if len(barcode) >= 13:
        split_path = "/".join([barcode[:3], barcode[3:6], barcode[6:9], barcode[9:], barcode[9:]])
        prefixes.append(f"data/{split_path}/")
    prefixes.append(f"data/{barcode}/")

    for prefix in prefixes:
        keys = _aws_s3_list_keys(prefix)
        if keys:
            urls.extend([f"https://{S3_BUCKET}.s3.amazonaws.com/{key}" for key in keys])
            return urls

    client = _get_s3_client()
    urls: List[str] = []
    for prefix in prefixes:
        try:
            response = client.list_objects_v2(Bucket=S3_BUCKET, Prefix=prefix, MaxKeys=50)
            contents = response.get("Contents", [])
        except Exception as exc:
            logger.warning("[image] barcode=%s S3 ls failed prefix=%s error=%s", barcode, prefix, exc)
            continue

        keys = [item["Key"] for item in contents if item.get("Key")]
        exact_jpegs = [key for key in keys if re.search(r"/\d+\.jpg$", key, flags=re.IGNORECASE)]
        if not exact_jpegs:
            exact_jpegs = [key for key in keys if re.search(r"/\d+\.(?:400|200|100)\.jpg$", key, flags=re.IGNORECASE)]

        if exact_jpegs:
            exact_jpegs.sort(key=lambda key: int(re.search(r"/(\d+)", key).group(1)))
            urls.extend([f"https://{S3_BUCKET}.s3.amazonaws.com/{key}" for key in exact_jpegs[:5]])
            return urls

    return urls


def _aws_s3_list_keys(prefix: str) -> List[str]:
    """List object keys with `aws s3 ls --no-sign-request` for a prefix."""
    command = ["aws", "s3", "ls", "--no-sign-request", f"s3://{S3_BUCKET}/{prefix}"]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=max(8, IMAGE_DOWNLOAD_TIMEOUT_SECONDS + 5),
            check=False,
        )
    except FileNotFoundError:
        return []
    except subprocess.TimeoutExpired as exc:
        logger.warning("[image] S3 ls timed out prefix=%s error=%s", prefix, exc)
        return []

    if result.returncode != 0:
        stderr = result.stderr.strip()
        if stderr:
            logger.warning("[image] S3 ls failed prefix=%s error=%s", prefix, stderr)
        return []

    keys: List[str] = []
    for line in result.stdout.splitlines():
        line = line.strip()
        if not line or line.startswith("PRE "):
            continue
        parts = line.split()
        if len(parts) < 4:
            continue
        filename = parts[-1]
        if not filename.lower().endswith((".jpg", ".jpeg", ".png")):
            continue
        keys.append(f"{prefix}{filename}")

    return keys


def _get_s3_client():
    """Create one unsigned S3 client for bucket listing."""
    global _S3_CLIENT
    if _S3_CLIENT is None:
        _S3_CLIENT = boto3.client(
            "s3",
            region_name=S3_REGION,
            config=Config(signature_version=UNSIGNED),
        )
    return _S3_CLIENT


def _fetch_url_bytes(url: str, timeout: int = IMAGE_DOWNLOAD_TIMEOUT_SECONDS) -> tuple[Optional[bytes], Optional[str]]:
    """Fetch raw bytes from a URL and return (data, error_message)."""
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Open Food Facts validator",
            "Accept": "image/*,application/json;q=0.9,*/*;q=0.8",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read(), None
    except urllib.error.HTTPError as exc:
        body = b""
        try:
            body = exc.read(200)
        except Exception:
            pass
        suffix = f" body={body.decode('utf-8', errors='replace')[:120]!r}" if body else ""
        return None, f"HTTP {exc.code} {exc.reason}{suffix}"
    except urllib.error.URLError as exc:
        return None, f"URL error: {exc.reason}"
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"


def _extract_off_image_urls(barcode: str) -> List[str]:
    """Fetch image URLs from the OFF product API as a fallback path."""
    if not barcode:
        return []

    api_url = f"https://world.openfoodfacts.org/api/v0/product/{barcode}.json"
    data_bytes, error = _fetch_url_bytes(api_url, timeout=OFF_API_TIMEOUT_SECONDS)
    if error or not data_bytes:
        logger.warning("[image] barcode=%s OFF API lookup failed: %s", barcode, error or "empty response")
        return []

    try:
        payload = json.loads(data_bytes.decode("utf-8", errors="replace"))
    except Exception as exc:
        logger.warning("[image] barcode=%s OFF API returned invalid JSON: %s", barcode, exc)
        return []

    product = payload.get("product") if isinstance(payload.get("product"), dict) else payload
    if not isinstance(product, dict):
        return []

    image_urls: List[str] = []
    for key in ("image_url", "image_front_url", "image_front_small_url", "image_front_thumb_url"):
        value = product.get(key)
        if isinstance(value, str) and value.strip():
            image_urls.append(value.strip())

    images = product.get("images")
    if isinstance(images, dict):
        front = images.get("front")
        if isinstance(front, dict):
            for key in ("display", "small", "thumb"):
                value = front.get(key)
                if isinstance(value, str) and value.strip():
                    image_urls.append(value.strip())

    return list(dict.fromkeys(image_urls))


def download_image_with_diagnostics(barcode: str) -> Dict[str, Any]:
    """Download an image and return structured diagnostics for the lookup."""
    if not barcode:
        return {"image": None, "source": None, "url": None, "error": "Missing barcode", "attempted": []}

    attempted: List[Dict[str, str]] = []

    api_urls = _extract_off_image_urls(barcode)
    s3_urls = get_s3_image_urls(barcode)
    all_urls = [("OFF API", url) for url in api_urls] + [("S3", url) for url in s3_urls]

    for source, url in all_urls:
        logger.info("[image] barcode=%s trying %s", barcode, url)
        image_data, error = _fetch_url_bytes(url)
        if image_data:
            b64_data = base64.b64encode(image_data).decode("utf-8")
            logger.info("[image] barcode=%s success source=%s url=%s bytes=%d", barcode, source, url, len(image_data))
            return {
                "image": f"data:image/jpeg;base64,{b64_data}",
                "source": source,
                "url": url,
                "error": None,
                "attempted": attempted,
            }

        attempted.append({"source": source, "url": url, "error": error or "empty response"})
        logger.warning("[image] barcode=%s failed source=%s url=%s error=%s", barcode, source, url, error or "empty response")

    final_error = "No image found in OFF API metadata or the guessed S3 object paths."
    if attempted:
        final_error = f"{final_error} Last error: {attempted[-1]['error']}"

    logger.warning("[image] barcode=%s exhausted all image lookups", barcode)
    return {
        "image": None,
        "source": None,
        "url": None,
        "error": final_error,
        "attempted": attempted,
    }


def download_image_from_s3(barcode: str) -> Optional[str]:
    """Backward-compatible wrapper that returns only the image payload."""
    result = download_image_with_diagnostics(barcode)
    return result["image"]


# ============================================================================
# Data Retrieval
# ============================================================================

def get_random_unprocessed_item() -> Optional[Dict[str, Any]]:
    """
    Get a random item from source collection that hasn't been processed yet.
    """
    processed = load_processed_items()
    processed_ids = set(processed["kept"] + processed["dumped"])
    
    collection = get_collection(COLLECTION_SOURCE)
    
    # Get random item not in processed list
    try:
        # If we have processed many, use MongoDB aggregation for efficiency
        if len(processed_ids) > 100:
            pipeline = [
                {"$match": {"_id": {"$nin": [pymongo.ObjectId(id_str) for id_str in processed_ids if len(id_str) == 24]}}},
                {"$sample": {"size": 1}}
            ]
            items = list(collection.aggregate(pipeline))
        else:
            # Otherwise, simple scan and filter
            all_items = list(collection.find({}))
            items = [item for item in all_items if str(item.get("_id")) not in processed_ids]
            items = random.sample(items, min(1, len(items)))
        
        if items:
            return items[0]
    except Exception as e:
        print(f"Error retrieving item: {e}")
    
    return None


def format_item_display(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Format a MongoDB document for display in the UI."""
    # Extract weight information from packagings
    packagings = doc.get("packagings", [])
    packaging_info = []
    
    for pkg in packagings:
        if isinstance(pkg, dict):
            material = pkg.get("material", "Unknown")
            weight = pkg.get("weight_measured") or pkg.get("weight", "Unknown")
            shape = pkg.get("shape", "")
            packaging_info.append({
                "material": material,
                "weight": weight,
                "shape": shape,
            })
    
    # Get barcode (try multiple fields)
    barcode = doc.get("barcode") or doc.get("code") or str(doc.get("_id", ""))
    
    return {
        "id": str(doc.get("_id")),
        "barcode": barcode,
        "product_name": doc.get("product_name_fr") or doc.get("product_name", "Unknown"),
        "brands": doc.get("brands", "Unknown"),
        "quantity": doc.get("quantity", "Unknown"),
        "categories": doc.get("categories", ""),
        "packaging_info": packaging_info,
        "raw_doc": doc,  # Used for saving
    }


# ============================================================================
# Flask Application
# ============================================================================

app = Flask(__name__)
CORS(app)


@app.route("/")
def index():
    """Serve the main UI page."""
    return render_template("validator.html")


@app.route("/gemma-review")
def gemma_review_page():
    """Serve the Gemma review page for cleaned items."""
    return render_template("gemma_review.html")


@app.route("/api/next-item", methods=["GET"])
def get_next_item():
    """Get the next unprocessed item."""
    try:
        item = get_random_unprocessed_item()
        
        if not item:
            return jsonify({
                "success": False,
                "message": "No more unprocessed items available."
            }), 404
        
        item_display = format_item_display(item)
        
        # Download image and keep diagnostics so the frontend can explain failures.
        barcode = item_display["barcode"]
        image_result = download_image_with_diagnostics(barcode)
        item_display["image"] = image_result["image"]
        item_display["image_source"] = image_result["source"]
        item_display["image_url"] = image_result["url"]
        item_display["image_error"] = image_result["error"]
        item_display["image_attempted"] = image_result["attempted"]

        if image_result["error"]:
            logger.warning("[next-item] barcode=%s image lookup failed: %s", barcode, image_result["error"])
        
        # Update current ID in processed tracking
        processed = load_processed_items()
        processed["current_id"] = item_display["id"]
        save_processed_items(processed)
        
        return jsonify({
            "success": True,
            "item": item_display
        })
    
    except Exception as e:
        print(f"Error: {e}")
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


@app.route("/api/submit", methods=["POST"])
def submit_validation():
    """Save validation result (keep or dump)."""
    try:
        data = request.json
        action = data.get("action")  # "keep" or "dump"
        item_id = data.get("item_id")
        raw_doc = data.get("raw_doc", {})
        barcode = data.get("barcode")
        image_data = data.get("image")
        
        if not item_id or not action:
            return jsonify({
                "success": False,
                "message": "Missing item_id or action"
            }), 400
        
        processed = load_processed_items()
        
        if action == "keep":
            # Save to cleaned collection
            collection_target = get_collection(COLLECTION_TARGET)
            validated_doc = raw_doc.copy()
            validated_doc["validation_date"] = datetime.now().isoformat()
            validated_doc["validated"] = True
            collection_target.insert_one(validated_doc)
            
            # Save image to final dataset if we have it
            if image_data and barcode:
                image_path = FINAL_DATASET_DIR / f"{barcode}.jpg"
                try:
                    # Remove data URI prefix if present
                    image_b64 = image_data
                    if image_b64.startswith("data:image"):
                        image_b64 = image_b64.split(",")[1]
                    
                    image_bytes = base64.b64decode(image_b64)
                    with open(image_path, "wb") as f:
                        f.write(image_bytes)
                except Exception as e:
                    print(f"Could not save image: {e}")
            
            processed["kept"].append(item_id)
            message = "✓ Item kept and saved."
        
        elif action == "dump":
            processed["dumped"].append(item_id)
            message = "✗ Item dumped."
        
        else:
            return jsonify({
                "success": False,
                "message": f"Unknown action: {action}"
            }), 400
        
        save_processed_items(processed)
        
        return jsonify({
            "success": True,
            "message": message,
            "stats": {
                "kept": len(processed["kept"]),
                "dumped": len(processed["dumped"]),
            }
        })
    
    except Exception as e:
        print(f"Error submitting validation: {e}")
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


@app.route("/api/stats", methods=["GET"])
def get_stats():
    """Get validation statistics."""
    try:
        processed = load_processed_items()
        source_collection = get_collection(COLLECTION_SOURCE)
        target_collection = get_collection(COLLECTION_TARGET)
        
        total_in_source = source_collection.count_documents({})
        total_validated = target_collection.count_documents({})
        
        return jsonify({
            "success": True,
            "kept": len(processed["kept"]),
            "dumped": len(processed["dumped"]),
            "total_processed": len(processed["kept"]) + len(processed["dumped"]),
            "total_available": total_in_source,
            "total_validated": total_validated,
        })
    
    except Exception as e:
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


@app.route("/api/final-image/<barcode>", methods=["GET"])
def get_final_image(barcode: str):
    """Serve a saved image from final_dataset by barcode."""
    safe_barcode = str(barcode).strip()
    if not safe_barcode:
        return jsonify({"success": False, "message": "Missing barcode"}), 400

    for extension in (".jpg", ".jpeg", ".png", ".webp"):
        image_path = FINAL_DATASET_DIR / f"{safe_barcode}{extension}"
        if image_path.exists():
            return send_file(image_path)

    return jsonify({"success": False, "message": "Image not found"}), 404


@app.route("/api/gemma-review", methods=["GET"])
def get_gemma_review_items():
    """Return cleaned items merged with Gemma checkpoint outputs."""
    try:
        page = max(1, int(request.args.get("page", "1")))
        page_size = max(1, min(100, int(request.args.get("page_size", "20"))))
    except ValueError:
        return jsonify({"success": False, "message": "page and page_size must be integers"}), 400

    try:
        cleaned_collection = get_collection(COLLECTION_TARGET)
        total_items = cleaned_collection.count_documents({})

        docs = list(
            cleaned_collection
            .find({}, {"packagings": 1, "product_name": 1, "product_name_fr": 1, "brands": 1, "quantity": 1, "barcode": 1, "code": 1})
            .skip((page - 1) * page_size)
            .limit(page_size)
        )

        checkpoint = load_gemma_checkpoint()
        gemma_results = checkpoint.get("results", []) if isinstance(checkpoint, dict) else []
        gemma_index = build_gemma_index(gemma_results)

        items = []
        for doc in docs:
            item_id = str(doc.get("_id"))
            barcode = str(doc.get("barcode") or doc.get("code") or "").strip()
            gemma_row = gemma_index.get(f"id:{item_id}") or gemma_index.get(f"barcode:{barcode}") or {}

            packaging = doc.get("packagings", [])
            packaging_parts = []
            if isinstance(packaging, list):
                for p in packaging[:5]:
                    if isinstance(p, dict):
                        material = str(p.get("material") or "unknown")
                        shape = str(p.get("shape") or "")
                        weight = str(p.get("weight_measured") or p.get("weight") or "")
                        packaging_parts.append({"material": material, "shape": shape, "weight": weight})

            image_exists = False
            for extension in (".jpg", ".jpeg", ".png", ".webp"):
                if barcode and (FINAL_DATASET_DIR / f"{barcode}{extension}").exists():
                    image_exists = True
                    break

            items.append({
                "id": item_id,
                "barcode": barcode,
                "product_name": doc.get("product_name_fr") or doc.get("product_name") or "Unknown",
                "brands": doc.get("brands") or "",
                "quantity": doc.get("quantity") or "",
                "packaging_parts": packaging_parts,
                "image_url": f"/api/final-image/{barcode}" if image_exists and barcode else None,
                "gemma": {
                    "status": gemma_row.get("status"),
                    "output": gemma_row.get("output"),
                    "raw_output": gemma_row.get("raw_output"),
                    "error": gemma_row.get("error"),
                    "elapsed_seconds": gemma_row.get("elapsed_seconds"),
                },
            })

        return jsonify({
            "success": True,
            "items": items,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total_items": total_items,
                "total_pages": max(1, (total_items + page_size - 1) // page_size),
            },
            "gemma_summary": checkpoint.get("summary", {}) if isinstance(checkpoint, dict) else {},
        })
    except Exception as exc:
        return jsonify({"success": False, "message": str(exc)}), 500


# ============================================================================
# Template
# ============================================================================

def create_template():
    """Create the HTML template for the validator UI."""
    template_dir = Path(__file__).parent / "templates"
    template_dir.mkdir(exist_ok=True)
    
    html_content = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Packaging Validator</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }

        .container {
            max-width: 1200px;
            margin: 0 auto;
        }

        header {
            text-align: center;
            color: white;
            margin-bottom: 30px;
        }

        header h1 {
            font-size: 2.5em;
            margin-bottom: 10px;
        }

        header p {
            font-size: 1.1em;
            opacity: 0.9;
        }

        .stats {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 15px;
            margin-bottom: 30px;
        }

        .stat-card {
            background: white;
            padding: 20px;
            border-radius: 10px;
            text-align: center;
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
        }

        .stat-card .number {
            font-size: 2em;
            font-weight: bold;
            color: #667eea;
        }

        .stat-card .label {
            color: #666;
            font-size: 0.9em;
            margin-top: 5px;
        }

        .main-content {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 30px;
            margin-bottom: 30px;
        }

        @media (max-width: 1024px) {
            .main-content {
                grid-template-columns: 1fr;
            }
        }

        .card {
            background: white;
            border-radius: 15px;
            padding: 30px;
            box-shadow: 0 8px 16px rgba(0, 0, 0, 0.2);
        }

        .card h2 {
            margin-bottom: 20px;
            color: #333;
            font-size: 1.5em;
        }

        .product-info {
            margin-bottom: 20px;
        }

        .product-info .field {
            margin-bottom: 15px;
        }

        .product-info .label {
            font-weight: bold;
            color: #667eea;
            font-size: 0.9em;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }

        .product-info .value {
            color: #333;
            font-size: 1.1em;
            margin-top: 5px;
            padding: 8px 12px;
            background: #f5f5f5;
            border-radius: 5px;
        }

        .packaging-list {
            margin-bottom: 20px;
        }

        .packaging-item {
            background: #f9f9f9;
            padding: 12px;
            border-left: 4px solid #667eea;
            margin-bottom: 10px;
            border-radius: 5px;
        }

        .packaging-item strong {
            color: #667eea;
        }

        .image-container {
            width: 100%;
            height: 400px;
            background: #f0f0f0;
            border-radius: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            overflow: hidden;
            margin-bottom: 20px;
            position: relative;
            touch-action: pan-y;
            user-select: none;
            cursor: grab;
            transition: transform 0.18s ease, box-shadow 0.18s ease;
            will-change: transform;
        }

        .image-container img {
            max-width: 100%;
            max-height: 100%;
            object-fit: contain;
        }

        .image-container.loading {
            background: #f0f0f0;
        }

        .image-container.loading::after {
            content: "Loading image...";
            color: #999;
            font-size: 1.1em;
        }

        .image-container.no-image {
            background: #f5f5f5;
        }

        .image-container.no-image::after {
            content: "No image available";
            color: #999;
            font-size: 1.1em;
        }

        .image-container.swiping {
            cursor: grabbing;
        }

        .image-container.swipe-keep {
            box-shadow: 0 0 0 3px rgba(72, 187, 120, 0.25), 0 18px 30px rgba(72, 187, 120, 0.18);
        }

        .image-container.swipe-dump {
            box-shadow: 0 0 0 3px rgba(245, 101, 101, 0.25), 0 18px 30px rgba(245, 101, 101, 0.18);
        }

        .image-container.swipe-out-keep {
            transform: translateX(-140vw) rotate(-12deg) !important;
            opacity: 0;
        }

        .image-container.swipe-out-dump {
            transform: translateX(140vw) rotate(12deg) !important;
            opacity: 0;
        }

        .swipe-hint {
            margin: -6px 0 18px;
            text-align: center;
            color: #666;
            font-size: 0.9em;
        }

        .swipe-hint strong {
            color: #333;
        }

        .image-error {
            padding: 18px;
            color: #7a2d2d;
            background: #fff5f5;
            border: 1px solid #f2c4c4;
            border-radius: 8px;
            font-size: 0.95em;
            line-height: 1.45;
            white-space: pre-wrap;
            text-align: left;
            width: 100%;
        }

        .controls {
            display: flex;
            gap: 15px;
            justify-content: center;
            flex-wrap: wrap;
        }

        button {
            padding: 15px 30px;
            font-size: 1.1em;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            transition: all 0.3s ease;
            font-weight: bold;
            text-transform: uppercase;
            letter-spacing: 1px;
        }

        .btn-keep {
            background: linear-gradient(135deg, #48bb78 0%, #38a169 100%);
            color: white;
            flex: 1;
            min-width: 150px;
        }

        .btn-keep:hover {
            transform: translateY(-2px);
            box-shadow: 0 8px 15px rgba(72, 187, 120, 0.3);
        }

        .btn-keep:active {
            transform: translateY(0);
        }

        .btn-dump {
            background: linear-gradient(135deg, #f56565 0%, #e53e3e 100%);
            color: white;
            flex: 1;
            min-width: 150px;
        }

        .btn-dump:hover {
            transform: translateY(-2px);
            box-shadow: 0 8px 15px rgba(245, 101, 101, 0.3);
        }

        .btn-dump:active {
            transform: translateY(0);
        }

        .btn-next {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            width: 100%;
        }

        .btn-next:hover {
            transform: translateY(-2px);
            box-shadow: 0 8px 15px rgba(102, 126, 234, 0.3);
        }

        .btn-next:active {
            transform: translateY(0);
        }

        button:disabled {
            opacity: 0.5;
            cursor: not-allowed;
            transform: none;
        }

        .message {
            padding: 15px;
            border-radius: 8px;
            margin-bottom: 20px;
            animation: slideIn 0.3s ease;
        }

        @keyframes slideIn {
            from {
                transform: translateY(-10px);
                opacity: 0;
            }
            to {
                transform: translateY(0);
                opacity: 1;
            }
        }

        .message.success {
            background: #c6f6d5;
            color: #22543d;
            border-left: 4px solid #48bb78;
        }

        .message.error {
            background: #fed7d7;
            color: #742a2a;
            border-left: 4px solid #f56565;
        }

        .message.info {
            background: #bee3f8;
            color: #2c5282;
            border-left: 4px solid #4299e1;
        }

        .loading {
            text-align: center;
            padding: 40px;
            color: #999;
        }

        .spinner {
            border: 4px solid #f3f3f3;
            border-top: 4px solid #667eea;
            border-radius: 50%;
            width: 40px;
            height: 40px;
            animation: spin 1s linear infinite;
            margin: 0 auto 20px;
        }

        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }

        footer {
            text-align: center;
            color: white;
            padding: 20px;
            opacity: 0.8;
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>📦 Packaging Validator</h1>
            <p>Verify plastic packaging items and build a clean dataset</p>
        </header>

        <div class="stats" id="stats">
            <div class="stat-card">
                <div class="number" id="stat-kept">0</div>
                <div class="label">Kept</div>
            </div>
            <div class="stat-card">
                <div class="number" id="stat-dumped">0</div>
                <div class="label">Dumped</div>
            </div>
            <div class="stat-card">
                <div class="number" id="stat-total">0</div>
                <div class="label">Total Processed</div>
            </div>
            <div class="stat-card">
                <div class="number" id="stat-available">0</div>
                <div class="label">Available</div>
            </div>
        </div>

        <div id="message-container"></div>

        <div class="main-content">
            <div class="card">
                <h2>📸 Product Image</h2>
                <div class="image-container loading" id="imageContainer">
                </div>
                <div class="swipe-hint">Swipe <strong>left</strong> to keep, swipe <strong>right</strong> to dump</div>
            </div>

            <div class="card">
                <h2>📋 Product Details</h2>
                <div class="product-info" id="productInfo">
                    <div class="loading">
                        <div class="spinner"></div>
                        <p>Loading product...</p>
                    </div>
                </div>
            </div>
        </div>

        <div class="card">
            <div class="controls" id="controls">
                <button class="btn-keep" id="btnKeep" disabled>✓ KEEP</button>
                <button class="btn-dump" id="btnDump" disabled>✗ DUMP</button>
            </div>
            <button class="btn-next" id="btnNext">Load Next Item</button>
        </div>

        <footer>
            <p>Cleaned dataset will be saved to: <strong>packagings_with_weights_cleaned</strong></p>
            <p>Images will be stored in: <strong>final_dataset/</strong></p>
        </footer>
    </div>

    <script>
        let currentItem = null;
        let swipeState = {
            active: false,
            startX: 0,
            startY: 0,
            currentX: 0,
            pointerId: null,
            locked: false,
        };

        const SWIPE_THRESHOLD = 120;
        const SWIPE_ROTATION = 14;

        async function loadStats() {
            try {
                const response = await fetch("/api/stats");
                const data = await response.json();
                if (data.success) {
                    document.getElementById("stat-kept").textContent = data.kept;
                    document.getElementById("stat-dumped").textContent = data.dumped;
                    document.getElementById("stat-total").textContent = data.total_processed;
                    document.getElementById("stat-available").textContent = data.total_available;
                }
            } catch (error) {
                console.error("Error loading stats:", error);
            }
        }

        async function loadNextItem() {
            const btnNext = document.getElementById("btnNext");
            const btnKeep = document.getElementById("btnKeep");
            const btnDump = document.getElementById("btnDump");
            const productInfo = document.getElementById("productInfo");
            const imageContainer = document.getElementById("imageContainer");

            btnNext.disabled = true;
            btnKeep.disabled = true;
            btnDump.disabled = true;
            productInfo.innerHTML = '<div class="loading"><div class="spinner"></div><p>Loading product...</p></div>';
            imageContainer.className = "image-container loading";
            imageContainer.style.transform = "";
            imageContainer.innerHTML = "";

            try {
                const response = await fetch("/api/next-item");
                const data = await response.json();

                if (!data.success) {
                    showMessage(data.message, "info");
                    productInfo.innerHTML = '<p style="text-align: center; color: #999;">No more items to process!</p>';
                    return;
                }

                currentItem = data.item;

                // Display image
                if (currentItem.image) {
                    imageContainer.className = "image-container";
                    imageContainer.style.transform = "";
                    imageContainer.innerHTML = `<img src="${currentItem.image}" alt="Product barcode ${currentItem.barcode}">`;
                } else {
                    imageContainer.className = "image-container no-image";
                    imageContainer.style.transform = "";
                    imageContainer.innerHTML = currentItem.image_error
                        ? `<div class="image-error">${escapeHtml(currentItem.image_error)}</div>`
                        : "";
                }

                // Display product info
                let html = `
                    <div class="field">
                        <div class="label">Product Name</div>
                        <div class="value">${escapeHtml(currentItem.product_name)}</div>
                    </div>
                    <div class="field">
                        <div class="label">Brands</div>
                        <div class="value">${escapeHtml(currentItem.brands)}</div>
                    </div>
                    <div class="field">
                        <div class="label">Barcode</div>
                        <div class="value">${escapeHtml(currentItem.barcode)}</div>
                    </div>
                    <div class="field">
                        <div class="label">Quantity</div>
                        <div class="value">${escapeHtml(currentItem.quantity)}</div>
                    </div>
                `;

                if (currentItem.packaging_info && currentItem.packaging_info.length > 0) {
                    html += '<div class="packaging-list"><div class="label">Packaging Details</div>';
                    currentItem.packaging_info.forEach((pkg, idx) => {
                        html += `
                            <div class="packaging-item">
                                <div><strong>Material:</strong> ${escapeHtml(pkg.material)}</div>
                                <div><strong>Number of units:</strong> ${escapeHtml(pkg.number_of_units)}</div>
                                <div><strong>Weight:</strong> ${escapeHtml(pkg.weight)}</div>
                                ${pkg.shape ? `<div><strong>Shape:</strong> ${escapeHtml(pkg.shape)}</div>` : ''}
                            </div>
                        `;
                    });
                    html += '</div>';
                }

                productInfo.innerHTML = html;
                btnNext.disabled = false;
                btnKeep.disabled = false;
                btnDump.disabled = false;
                resetSwipeState();

            } catch (error) {
                console.error("Error loading item:", error);
                showMessage("Error loading item: " + error.message, "error");
                btnNext.disabled = false;
            }

            loadStats();
        }

        async function submitValidation(action) {
            if (!currentItem) return;

            const btnKeep = document.getElementById("btnKeep");
            const btnDump = document.getElementById("btnDump");
            const btnNext = document.getElementById("btnNext");

            btnKeep.disabled = true;
            btnDump.disabled = true;
            btnNext.disabled = true;

            swipeState.locked = true;

            try {
                const response = await fetch("/api/submit", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                    },
                    body: JSON.stringify({
                        action: action,
                        item_id: currentItem.id,
                        barcode: currentItem.barcode,
                        raw_doc: currentItem.raw_doc,
                        image: currentItem.image,
                    }),
                });

                const data = await response.json();
                if (data.success) {
                    showMessage(data.message, "success");
                    setTimeout(() => loadNextItem(), 500);
                } else {
                    showMessage(data.message, "error");
                    btnKeep.disabled = false;
                    btnDump.disabled = false;
                    btnNext.disabled = false;
                    swipeState.locked = false;
                }
            } catch (error) {
                console.error("Error submitting validation:", error);
                showMessage("Error: " + error.message, "error");
                btnKeep.disabled = false;
                btnDump.disabled = false;
                btnNext.disabled = false;
                swipeState.locked = false;
            }
        }

        function resetSwipeState() {
            swipeState.active = false;
            swipeState.startX = 0;
            swipeState.startY = 0;
            swipeState.currentX = 0;
            swipeState.pointerId = null;
            swipeState.locked = false;
        }

        function updateSwipeVisual(imageContainer, dx) {
            const limitedDx = Math.max(Math.min(dx, 220), -220);
            const rotation = (limitedDx / 220) * SWIPE_ROTATION;
            imageContainer.style.transform = `translateX(${limitedDx}px) rotate(${rotation}deg)`;
            imageContainer.classList.remove("swipe-keep", "swipe-dump");
            if (limitedDx < 0) {
                imageContainer.classList.add("swipe-keep");
            } else if (limitedDx > 0) {
                imageContainer.classList.add("swipe-dump");
            }
        }

        function resetSwipeVisual(imageContainer) {
            imageContainer.classList.remove("swipe-keep", "swipe-dump", "swipe-out-keep", "swipe-out-dump", "swiping");
            imageContainer.style.transform = "";
            imageContainer.style.transition = "transform 0.18s ease, box-shadow 0.18s ease";
        }

        function animateSwipeOut(imageContainer, action) {
            imageContainer.classList.remove("swipe-keep", "swipe-dump", "swiping");
            imageContainer.classList.add(action === "keep" ? "swipe-out-keep" : "swipe-out-dump");
        }

        function handleSwipeAction(action) {
            if (!currentItem || swipeState.locked) return;

            const imageContainer = document.getElementById("imageContainer");
            swipeState.locked = true;
            animateSwipeOut(imageContainer, action);
            setTimeout(() => submitValidation(action), 180);
        }

        function attachSwipeHandlers() {
            const imageContainer = document.getElementById("imageContainer");

            imageContainer.addEventListener("pointerdown", (event) => {
                if (!currentItem || swipeState.locked) return;

                swipeState.active = true;
                swipeState.startX = event.clientX;
                swipeState.startY = event.clientY;
                swipeState.currentX = event.clientX;
                swipeState.pointerId = event.pointerId;
                imageContainer.setPointerCapture(event.pointerId);
                imageContainer.classList.add("swiping");
                imageContainer.style.transition = "none";
            });

            imageContainer.addEventListener("pointermove", (event) => {
                if (!swipeState.active || swipeState.pointerId !== event.pointerId || swipeState.locked) return;

                const dx = event.clientX - swipeState.startX;
                const dy = event.clientY - swipeState.startY;

                if (Math.abs(dy) > Math.abs(dx) * 1.3 && Math.abs(dy) > 18) {
                    resetSwipeVisual(imageContainer);
                    swipeState.active = false;
                    return;
                }

                swipeState.currentX = event.clientX;
                updateSwipeVisual(imageContainer, dx);
            });

            function endSwipe(event) {
                if (!swipeState.active || swipeState.pointerId !== event.pointerId) return;

                const dx = swipeState.currentX - swipeState.startX;
                swipeState.active = false;
                swipeState.pointerId = null;
                imageContainer.classList.remove("swiping");
                imageContainer.style.transition = "transform 0.18s ease, box-shadow 0.18s ease";

                if (Math.abs(dx) >= SWIPE_THRESHOLD) {
                    // Left swipe keeps the item, right swipe dumps it.
                    handleSwipeAction(dx < 0 ? "keep" : "dump");
                    return;
                }

                resetSwipeVisual(imageContainer);
            }

            imageContainer.addEventListener("pointerup", endSwipe);
            imageContainer.addEventListener("pointercancel", endSwipe);
            imageContainer.addEventListener("lostpointercapture", () => {
                if (!swipeState.active) return;
                resetSwipeVisual(imageContainer);
                resetSwipeState();
            });
        }

        function showMessage(text, type) {
            const container = document.getElementById("message-container");
            const message = document.createElement("div");
            message.className = `message ${type}`;
            message.textContent = text;
            container.innerHTML = "";
            container.appendChild(message);

            if (type !== "error") {
                setTimeout(() => message.remove(), 4000);
            }
        }

        function escapeHtml(text) {
            if (!text) return "";
            const map = {
                "&": "&amp;",
                "<": "&lt;",
                ">": "&gt;",
                '"': "&quot;",
                "'": "&#039;"
            };
            return String(text).replace(/[&<>"'"]/g, m => map[m]);
        }

        // Event listeners
        document.getElementById("btnNext").addEventListener("click", loadNextItem);
        document.getElementById("btnKeep").addEventListener("click", () => submitValidation("keep"));
        document.getElementById("btnDump").addEventListener("click", () => submitValidation("dump"));
        attachSwipeHandlers();

        // Initialize
        loadStats();
        loadNextItem();

        // Refresh stats every 30 seconds
        setInterval(loadStats, 30000);
    </script>
</body>
</html>'''
    
    with open(template_dir / "validator.html", "w") as f:
        f.write(html_content)


# ============================================================================
# Main Entry Point
# ============================================================================

if __name__ == "__main__":
    print("Creating template...")
    create_template()
    
    print(f"\n{'='*70}")
    print(f"Starting Packaging Validator")
    print(f"{'='*70}")
    print(f"MongoDB URI: {MONGO_URI}")
    print(f"Source Collection: {COLLECTION_SOURCE}")
    print(f"Target Collection: {COLLECTION_TARGET}")
    print(f"Data Directory: {DATA_DIR}")
    print(f"\nOpen your browser to: http://localhost:{FLASK_PORT}")
    print(f"{'='*70}\n")
    
    app.run(debug=True, host="0.0.0.0", port=FLASK_PORT)
