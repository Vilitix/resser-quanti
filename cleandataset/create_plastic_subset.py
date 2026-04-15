"""
create_plastic_subset.py
=======================
Create a filtered MongoDB collection containing only items with plastic packaging.

This script:
1. Connects to the OFF database (packagings_with_weights collection)
2. Filters for items that contain plastic materials
3. Saves the filtered subset to a new collection (packagings_with_weights_plastic)
4. Creates indexes for efficient querying

Usage
-----
    python create_plastic_subset.py
    
    Optional environment variables:
    - MONGO_URI: MongoDB connection string (default: mongodb://localhost:27017/)
    - COLLECTION_SOURCE: Source collection name (default: packagings_with_weights)
    - COLLECTION_TARGET: Target collection name (default: packagings_with_weights_plastic)
"""

import os
import re
import pymongo
from typing import List, Dict, Any

# ============================================================================
# Configuration
# ============================================================================

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DB_NAME = "off"
COLLECTION_SOURCE = os.getenv("COLLECTION_SOURCE", "packagings_with_weights")
COLLECTION_TARGET = os.getenv("COLLECTION_TARGET", "packagings_with_weights_plastic")

# Plastic material indicators (from load_dataset.py)
PLASTIC_INDICATORS = [
    "plastic", "polyethylene", "polypropylene", "polystyrene",
    "pvc", "pet", "hdpe", "ldpe", "pe-hd", "pe-ld", "pp", "ps",
    "pete", "pa", "pve", "polycarbonate", "rpet"
]

# ============================================================================
# Helper Functions
# ============================================================================

def is_plastic(material: str) -> bool:
    """Check if a material string indicates plastic."""
    if not isinstance(material, str):
        return False
    
    mat = material.lower()
    
    if not any(ind in mat for ind in PLASTIC_INDICATORS):
        return False
    
    # Exclusion for multi-material recycling instructions
    if any(excl in mat for excl in ["bricks", "metal", "cardboard", "paper"]):
        specific_plastics = [ind for ind in PLASTIC_INDICATORS if ind != "plastic"]
        if not any(sp in mat for sp in specific_plastics):
            return False
    
    return True


def has_plastic_packaging(product: Dict[str, Any]) -> bool:
    """
    Check if a product document has any plastic packaging components.
    
    Returns True if:
    - Any packagings array element has a material indicating plastic
    - OR packaging_materials_tags contains plastic indicators
    """
    # Check packagings array
    packagings = product.get("packagings", [])
    if isinstance(packagings, list):
        for packaging in packagings:
            if isinstance(packaging, dict):
                material = packaging.get("material", "")
                if is_plastic(material):
                    return True
    
    # Fallback to packaging_materials_tags
    tags = product.get("packaging_materials_tags", [])
    if isinstance(tags, list):
        for tag in tags:
            if is_plastic(tag):
                return True
    
    return False


# ============================================================================
# Main Processing
# ============================================================================

def create_plastic_subset():
    """Create a filtered collection with only plastic items."""
    
    print(f"Connecting to MongoDB at {MONGO_URI}...")
    try:
        client = pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")
        print("✓ Connected to MongoDB")
    except Exception as e:
        print(f"✗ Failed to connect: {e}")
        return False
    
    db = client[DB_NAME]
    collection_source = db[COLLECTION_SOURCE]
    collection_target = db[COLLECTION_TARGET]
    
    # Drop existing target collection to start fresh
    print(f"Clearing existing '{COLLECTION_TARGET}' collection...")
    collection_target.drop()
    
    # Query all documents from source
    print(f"Querying all documents from '{COLLECTION_SOURCE}'...")
    query = {"packagings.0": {"$exists": True}}
    projection = {
        "product_name_fr": 1,
        "product_name": 1,
        "brands": 1,
        "barcode": 1,
        "code": 1,
        "quantity": 1,
        "packagings": 1,
        "packaging_materials_tags": 1,
        "categories": 1,
        "categories_tags": 1,
        "_keywords": 1,
        "ecoscore_tags": 1,
        "additives_n": 1,
        "_id": 1,
    }
    
    cursor = collection_source.find(query, projection)
    total_count = collection_source.count_documents(query)
    print(f"Total documents with packagings: {total_count}")
    
    # Filter and insert plastic items
    plastic_count = 0
    batch_size = 1000
    batch = []
    
    print(f"Filtering for plastic items...")
    for idx, doc in enumerate(cursor):
        if has_plastic_packaging(doc):
            batch.append(doc)
            plastic_count += 1
            
            if len(batch) >= batch_size:
                collection_target.insert_many(batch)
                print(f"  Inserted {len(batch)} documents (total plastic so far: {plastic_count})")
                batch = []
        
        if (idx + 1) % 10000 == 0:
            print(f"  Processed {idx + 1} / {total_count} documents...")
    
    # Insert remaining batch
    if batch:
        collection_target.insert_many(batch)
        print(f"  Inserted {len(batch)} documents")
    
    # Create indexes for efficient querying
    print(f"Creating indexes on '{COLLECTION_TARGET}'...")
    collection_target.create_index("_id")
    collection_target.create_index("barcode")
    collection_target.create_index("code")
    collection_target.create_index("brands")
    
    print(f"\n{'='*70}")
    print(f"✓ Successfully created plastic subset")
    print(f"  Total source documents: {total_count}")
    print(f"  Documents with plastic: {plastic_count}")
    print(f"  Percentage: {100 * plastic_count / total_count:.1f}%")
    print(f"  Target collection: {COLLECTION_TARGET}")
    print(f"{'='*70}")
    
    return True


if __name__ == "__main__":
    create_plastic_subset()
