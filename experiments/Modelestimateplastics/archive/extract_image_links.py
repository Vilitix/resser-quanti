"""
Generate direct image download links from OFF API for manual download.
Creates a CSV template to track downloads and populate with AI predictions.
"""

import requests
import csv
import time
import re
from pathlib import Path

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 AI Training Data Collection"
HEADERS = {"User-Agent": USER_AGENT}

# Product barcodes (from database query)
BARCODES = [
    '7613404176726', '3256225041725', '3017760329798', '3760034770146',
    '3564700438244', '3560070618385', '3270160739127', '3254381049890',
    '2403086078396', '0029981012352', '3245411573669', '8032589293018',
    '4099200417158', '3033491010071', '3023470020016', '3245415141000',
    '3560070432295', '3560070917051', '3336972109081', '7627535713231',
    '3019081239657', '3560071474300', '3450970069069', '3413160100324',
    '4000430006098'
]

def extract_image_url(barcode):
    """Fetch JSON from OFF API and extract image URL."""
    try:
        url = f"https://world.openfoodfacts.org/api/v0/product/{barcode}.json"
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        image_url = None
        product_name = data.get('product', {}).get('product_name', 'Unknown')
        
        if 'image_url' in data and data['image_url']:
            image_url = data['image_url']
        elif 'images' in data and data['images']:
            front = data['images'].get('front')
            if front:
                image_url = front.get('display') or front.get('small') or front.get('thumb')
        
        return {
            'barcode': barcode,
            'product_name': product_name,
            'image_url': image_url,
            'status': 'ready'
        }
    except Exception as e:
        return {
            'barcode': barcode,
            'product_name': '',
            'image_url': '',
            'status': f'error: {str(e)[:40]}'
        }

# Create output directory
output_dir = Path('training_data')
output_dir.mkdir(exist_ok=True)

# Generate image links
print("Fetching product data from OFF API...")
print("-" * 100)

products = []
for idx, barcode in enumerate(BARCODES, 1):
    result = extract_image_url(barcode)
    products.append(result)
    
    if result['image_url']:
        print(f"[{idx:2d}/25] ✓ {barcode} - {result['product_name'][:50]:50s}")
    else:
        print(f"[{idx:2d}/25] ⚠ {barcode} - No image URL available")
    
    time.sleep(1)  # Be respectful to API

# Save image URLs file
image_urls_file = output_dir / 'image_urls_to_download.txt'
with open(image_urls_file, 'w') as f:
    f.write("Direct Image Download Links\n")
    f.write("=" * 80 + "\n\n")
    for i, prod in enumerate(products, 1):
        if prod['image_url']:
            f.write(f"Image {i}: {prod['barcode']}\n")
            f.write(f"Product: {prod['product_name']}\n")
            f.write(f"URL: {prod['image_url']}\n")
            f.write(f"Save as: image_{i}.jpg\n\n")

print("\n" + "=" * 100)
print(f"✓ Image URLs saved to: {image_urls_file}")

# Create CSV template for populated results
csv_file = output_dir / 'products_with_plastic.csv'
with open(csv_file, 'w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=[
        'image_num',
        'barcode', 
        'product_name',
        'image_path',
        'plastic_weight_g_off',
        'plastic_weight_g_model1',
        'plastic_weight_g_model2',
        'notes'
    ])
    writer.writeheader()
    
    for i, prod in enumerate(products, 1):
        writer.writerow({
            'image_num': i,
            'barcode': prod['barcode'],
            'product_name': prod['product_name'],
            'image_path': f"images/image_{i}.jpg",
            'plastic_weight_g_off': '',  # Fill in from database or OFF API
            'plastic_weight_g_model1': '',  # Fill in with AI model predictions
            'plastic_weight_g_model2': '',  # Fill in with different AI model
            'notes': ''
        })

print(f"✓ CSV template saved to: {csv_file}")
print(f"\nSteps to complete:")
print(f"1. Download images using URLs from {image_urls_file}")
print(f"2. Save them as image_1.jpg, image_2.jpg, ... in {output_dir}/images/")
print(f"3. Run your AI models on the images")
print(f"4. Fill in plastic_weight_g_model1, model2 columns in {csv_file}")
print(f"5. Run stats/comparison on the results")
