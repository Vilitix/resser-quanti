"""
Download product images from OFF API for plastic weight estimation training.
Creates a CSV with image paths and known plastic quantities for model training/evaluation.
"""

import os
import csv
import re
import random
import requests
import time
from pathlib import Path
from pymongo import MongoClient
from datetime import datetime


# User agent to avoid being blocked by OFF API
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 AI Training Data Collection"
HEADERS = {"User-Agent": USER_AGENT}


def _is_plastic(material: str) -> bool:
    """Check if material is plastic."""
    indicators = ["plastic", "polyethylene", "polypropylene", "polystyrene",
                  "pvc", "pet", "hdpe", "ldpe", "pe-hd", "pe-ld", "pp", "ps",
                  "pete", "pa", "pve", "polycarbonate", "rpet"]
    if not isinstance(material, str):
        return False
    mat = material.lower()
    if not any(ind in mat for ind in indicators):
        return False
    if any(excl in mat for excl in ["bricks", "metal", "cardboard", "paper"]):
        specific = [ind for ind in indicators if ind != "plastic"]
        if not any(sp in mat for sp in specific):
            return False
    return True


def _parse_weight(weight_value) -> float:
    """Coerce weight to float (grams)."""
    if weight_value is None:
        return 0.0
    if isinstance(weight_value, (int, float)):
        return float(weight_value)
    if isinstance(weight_value, str):
        m = re.match(r"([0-9]+\.?[0-9]*)\s*(g|kg|mg)?", weight_value.strip(), re.I)
        if m:
            val = float(m.group(1))
            unit = (m.group(2) or "g").lower()
            if unit == "kg":
                val *= 1000
            elif unit == "mg":
                val /= 1000
            return val
    return 0.0


def _calculate_plastic_weight(product: dict) -> float:
    """Calculate total plastic weight for a product."""
    packagings = product.get("packagings", [])
    total_weight = 0.0
    
    for p in packagings:
        if isinstance(p, dict):
            mat = (p.get("material") or "").lower()
            if _is_plastic(mat):
                w = p.get("weight_measured") or p.get("weight")
                total_weight += _parse_weight(w)
    
    return total_weight


def download_product_images(num_products=25, output_dir="training_data", seed=42):
    """
    Download images for random products with known plastic quantities.
    
    Args:
        num_products: Number of products to download (default 25)
        output_dir: Directory to save images and CSV
        seed: Random seed for reproducibility
    
    Returns:
        Path to created CSV file
    """
    
    random.seed(seed)
    
    # Connect to MongoDB
    client = MongoClient('mongodb://localhost:27017/', serverSelectionTimeoutMS=5000)
    client.admin.command('ping')
    coll = client['off']['packagings_with_weights']
    
    # Query for products with packagings and barcode
    query = {
        'packagings': {'$exists': True, '$type': 'array'},
        'code': {'$exists': True, '$ne': ''}
    }
    projection = {
        'code': 1,
        'product_name_fr': 1,
        'product_name': 1,
        'packagings': 1,
        '_id': 0
    }
    
    # Get all matching products and filter for those with plastic
    all_products = []
    for doc in coll.find(query, projection):
        plastic_weight = _calculate_plastic_weight(doc)
        if plastic_weight > 0:  # Only keep products with non-zero plastic
            doc['plastic_weight_g'] = plastic_weight
            all_products.append(doc)
    
    print(f"Found {len(all_products)} products with positive plastic quantity in database")
    
    if len(all_products) < num_products * 3:
        sample_size = len(all_products)
    else:
        sample_size = num_products * 3  # Try 3x to account for missing images
    
    # Random sample - try more to account for missing images
    sample = random.sample(all_products, min(sample_size, len(all_products)))
    
    # Create output directory
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    images_dir = output_path / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    
    # CSV file path
    csv_path = output_path / "products_with_plastic.csv"
    
    # Prepare CSV data
    csv_rows = []
    successful_downloads = 0
    
    print(f"\nDownloading images for up to {num_products} products...")
    print("-" * 80)
    
    for idx, product in enumerate(sample, 1):
        if successful_downloads >= num_products:
            break
            
        barcode = product['code']
        plastic_weight = product.get('plastic_weight_g', 0)
        name = product.get('product_name_fr') or product.get('product_name') or 'Unknown'
        
        try:
            # Fetch product data from OFF API with user agent and longer delay for rate limiting
            url = f"https://world.openfoodfacts.org/api/v0/product/{barcode}.json"
            resp = requests.get(url, headers=HEADERS, timeout=10)
            
            if resp.status_code == 429:
                # Rate limited - wait longer
                print(f"[{idx:3d}] Rate limited. Waiting before retry...")
                time.sleep(5)
                resp = requests.get(url, headers=HEADERS, timeout=10)
            
            resp.raise_for_status()
            
            data = resp.json()
            
            # Get image URL
            image_url = None
            if 'image_url' in data and data['image_url']:
                image_url = data['image_url']
            elif 'images' in data and data['images']:
                front_image = data['images'].get('front')
                if front_image:
                    image_url = front_image.get('display') or front_image.get('small') or front_image.get('thumb')
            
            if not image_url:
                print(f"[{idx:3d}] ❌ {barcode} - No image")
                time.sleep(1)
                continue
            
            # Download image with user agent
            img_resp = requests.get(image_url, headers=HEADERS, timeout=10)
            img_resp.raise_for_status()
            
            # Save image  
            img_num = len(csv_rows) + 1
            img_filename = f"image_{img_num}.jpg"
            img_filepath = images_dir / img_filename
            
            with open(img_filepath, 'wb') as f:
                f.write(img_resp.content)
            
            # Add to CSV
            csv_rows.append({
                'image_path': str(img_filepath.relative_to(output_path)),
                'barcode': barcode,
                'product_name': name[:100],
                'plastic_weight_g': plastic_weight,
                'download_date': datetime.now().isoformat()
            })
            
            successful_downloads += 1
            print(f"[{successful_downloads:2d}/{num_products}] ✓ {barcode} - {name[:45]:45s} | {plastic_weight:6.2f}g")
            
            # Be respectful to the API
            time.sleep(2)
            
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 429:
                print(f"[{idx:3d}] ⏳ {barcode} - Rate limited, skipping")
            else:
                print(f"[{idx:3d}] ❌ {barcode} - HTTP {e.response.status_code}")
            time.sleep(1)
        except Exception as e:
            print(f"[{idx:3d}] ❌ {barcode} - {str(e)[:50]}")
            time.sleep(1)
            continue
    
    # Write CSV
    if csv_rows:
        with open(csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=csv_rows[0].keys())
            writer.writeheader()
            writer.writerows(csv_rows)
        
        print("\n" + "=" * 80)
        print(f"✓ Successfully downloaded {successful_downloads}/{num_products} images")
        print(f"✓ CSV saved to: {csv_path}")
        print(f"✓ Images saved to: {images_dir}")
        print(f"\nCSV columns: image_path, barcode, product_name, plastic_weight_g, download_date")
        print(f"Plastic weight statistics:")
        weights = [row['plastic_weight_g'] for row in csv_rows]
        print(f"  - Min: {min(weights):.2f}g")
        print(f"  - Max: {max(weights):.2f}g")
        print(f"  - Mean: {sum(weights)/len(weights):.2f}g")
    else:
        print(f"❌ No images downloaded successfully")
    
    return csv_path


if __name__ == "__main__":
    csv_file = download_product_images(num_products=25)
    print(f"\nReady to populate with AI predictions!")
    print(f"Load CSV: pd.read_csv('{csv_file}')")
