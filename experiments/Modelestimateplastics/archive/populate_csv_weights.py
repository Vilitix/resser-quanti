"""
Populate the CSV with actual plastic weight data from database and MongoDB.
"""

import csv
import re
from pymongo import MongoClient
from pathlib import Path

# Product barcodes in order
BARCODES = [
    '7613404176726', '3256225041725', '3017760329798', '3760034770146',
    '3564700438244', '3560070618385', '3270160739127', '3254381049890',
    '2403086078396', '0029981012352', '3245411573669', '8032589293018',
    '4099200417158', '3033491010071', '3023470020016', '3245415141000',
    '3560070432295', '3560070917051', '3336972109081', '7627535713231',
    '3019081239657', '3560071474300', '3450970069069', '3413160100324',
    '4000430006098'
]

def _is_plastic(material: str) -> bool:
    indicators = ["plastic", "polyethylene", "polypropylene", "polystyrene",
                  "pvc", "pet", "hdpe", "ldpe", "pe-hd", "pe-ld", "pp", "ps",
                  "pete", "pa", "pve", "polycarbonate", "rpet"]
    if not isinstance(material, str): return False
    mat = material.lower()
    if not any(ind in mat for ind in indicators): return False
    if any(excl in mat for excl in ["bricks", "metal", "cardboard", "paper"]):
        specific = [ind for ind in indicators if ind != "plastic"]
        if not any(sp in mat for sp in specific): return False
    return True

def _parse_weight(weight_value) -> float:
    if weight_value is None: return 0.0
    if isinstance(weight_value, (int, float)): return float(weight_value)
    if isinstance(weight_value, str):
        m = re.match(r"([0-9]+\.?[0-9]*)\s*(g|kg|mg)?", weight_value.strip(), re.I)
        if m:
            val = float(m.group(1))
            unit = (m.group(2) or "g").lower()
            if unit == "kg": val *= 1000
            elif unit == "mg": val /= 1000
            return val
    return 0.0

def _calculate_plastic_weight(product: dict) -> float:
    packagings = product.get("packagings", [])
    total_weight = 0.0
    for p in packagings:
        if isinstance(p, dict):
            mat = (p.get("material") or "").lower()
            if _is_plastic(mat):
                w = p.get("weight_measured") or p.get("weight")
                total_weight += _parse_weight(w)
    return total_weight

# Connect to MongoDB
client = MongoClient('mongodb://localhost:27017/', serverSelectionTimeoutMS=5000)
coll = client['off']['packagings_with_weights']

# Get plastic weights for each barcode
plastic_weights = {}
for barcode in BARCODES:
    doc = coll.find_one({'code': barcode})
    if doc:
        plastic_weights[barcode] = _calculate_plastic_weight(doc)
    else:
        plastic_weights[barcode] = 0.0

# Read existing CSV
csv_file = Path('training_data/products_with_plastic.csv')
rows = []
with open(csv_file, 'r', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    for row in reader:
        barcode = row['barcode']
        row['plastic_weight_g_off'] = f"{plastic_weights.get(barcode, 0):.2f}"
        rows.append(row)

# Write updated CSV
with open(csv_file, 'w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print(f"✓ Updated CSV with plastic weights from database")
print(f"✓ {csv_file}")
print("\nSample data:")
for i, row in enumerate(rows[:3], 1):
    print(f"  {i}. {row['barcode']} - {row['product_name'][:50]:50s} - {row['plastic_weight_g_off']:>6s}g")
