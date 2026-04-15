"""
export_cleaned_data.py
======================
Export validated cleaned dataset to various formats for analysis and training.

Supports:
- JSON export (one item per line)
- CSV export (flattened structure)
- Summary statistics
- Dataset analysis

Usage
-----
    # Export to JSON
    python export_cleaned_data.py --format json --output cleaned_data.jsonl
    
    # Export to CSV
    python export_cleaned_data.py --format csv --output cleaned_data.csv
    
    # Show statistics
    python export_cleaned_data.py --stats
    
    # Show sample items
    python export_cleaned_data.py --sample 5
"""

import os
import sys
import json
import csv
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any

import pymongo
import pandas as pd

# ============================================================================
# Configuration
# ============================================================================

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DB_NAME = "off"
COLLECTION_CLEANED = "packagings_with_weights_cleaned"

# ============================================================================
# Helper Functions
# ============================================================================

def get_collection():
    """Get the cleaned collection."""
    client = pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    db = client[DB_NAME]
    return db[COLLECTION_CLEANED]


def flatten_document(doc: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
    """Flatten a nested document for CSV export."""
    result = {}
    
    for key, value in doc.items():
        new_key = f"{prefix}{key}" if prefix else key
        
        if isinstance(value, dict):
            result.update(flatten_document(value, f"{new_key}_"))
        elif isinstance(value, list):
            if value and isinstance(value[0], dict):
                # Flatten list of dicts
                for idx, item in enumerate(value[:5]):  # Limit to 5 items
                    result.update(flatten_document(item, f"{new_key}_{idx}_"))
            else:
                # Flatten list of primitives
                result[new_key] = " | ".join(str(v) for v in value[:10])
        else:
            result[new_key] = value
    
    return result


def get_statistics():
    """Calculate and display statistics about the cleaned dataset."""
    collection = get_collection()
    
    count = collection.count_documents({})
    print(f"\n{'='*70}")
    print(f"Cleaned Dataset Statistics")
    print(f"{'='*70}")
    print(f"Total validated items: {count}")
    
    if count == 0:
        print("No validated items found.")
        return
    
    # Sample documents for analysis
    sample = list(collection.aggregate([
        {"$sample": {"size": min(100, count)}}
    ]))
    
    df = pd.json_normalize(sample)
    
    print(f"\nFields in dataset:")
    for i, col in enumerate(df.columns, 1):
        non_null = df[col].notna().sum()
        null_pct = (1 - non_null / len(df)) * 100
        print(f"  {i:2}. {col:40} ({non_null:5} non-null, {null_pct:5.1f}% missing)")
    
    # Stats on key fields
    if "product_name" in df.columns:
        print(f"\nProduct names:")
        print(f"  Unique: {df['product_name'].nunique()}")
        print(f"  Examples: {', '.join(df['product_name'].dropna().head(3).tolist())}")
    
    if "brands" in df.columns:
        print(f"\nBrands:")
        print(f"  Unique: {df['brands'].nunique()}")
        print(f"  Examples: {', '.join(df['brands'].dropna().head(3).tolist())}")
    
    # Packaging info stats
    if "packagings" in df.columns:
        print(f"\nPackaging statistics:")
        packagings_lens = df["packagings"].apply(
            lambda x: len(x) if isinstance(x, list) else 0
        )
        print(f"  Avg packaging components: {packagings_lens.mean():.2f}")
        print(f"  Max packaging components: {packagings_lens.max()}")
    
    # Validation metadata
    if "validation_date" in df.columns:
        print(f"\nValidation:")
        first_val = df["validation_date"].min()
        last_val = df["validation_date"].max()
        print(f"  First validation: {first_val}")
        print(f"  Last validation: {last_val}")
    
    print(f"\n{'='*70}\n")


def export_to_json(output_path: str):
    """Export cleaned dataset to JSON Lines format (one JSON per line)."""
    collection = get_collection()
    
    count = collection.count_documents({})
    print(f"Exporting {count} items to JSON Lines format...")
    
    with open(output_path, 'w') as f:
        for i, doc in enumerate(collection.find()):
            # Convert ObjectId to string for JSON serialization
            doc['_id'] = str(doc.get('_id', ''))
            f.write(json.dumps(doc, default=str) + '\n')
            
            if (i + 1) % 1000 == 0:
                print(f"  Exported {i + 1} / {count} items...")
    
    file_size = Path(output_path).stat().st_size / (1024 * 1024)
    print(f"✓ Successfully exported to {output_path} ({file_size:.1f} MB)")


def export_to_csv(output_path: str):
    """Export cleaned dataset to CSV format (flattened structure)."""
    collection = get_collection()
    
    count = collection.count_documents({})
    print(f"Exporting {count} items to CSV format (with flattening)...")
    
    docs = []
    for i, doc in enumerate(collection.find()):
        doc['_id'] = str(doc.get('_id', ''))
        flat_doc = flatten_document(doc)
        docs.append(flat_doc)
        
        if (i + 1) % 1000 == 0:
            print(f"  Processed {i + 1} / {count} items...")
    
    if docs:
        df = pd.DataFrame(docs)
        df.to_csv(output_path, index=False)
        file_size = Path(output_path).stat().st_size / (1024 * 1024)
        print(f"✓ Successfully exported to {output_path} ({file_size:.1f} MB)")
        print(f"  Columns: {len(df.columns)}")
    else:
        print("✗ No documents found to export")


def show_samples(num_samples: int = 5):
    """Display sample validated items."""
    collection = get_collection()
    
    count = collection.count_documents({})
    
    if count == 0:
        print("No validated items found.")
        return
    
    num_samples = min(num_samples, count)
    samples = list(collection.find().limit(num_samples))
    
    print(f"\n{'='*70}")
    print(f"Sample Validated Items (showing {num_samples} of {count})")
    print(f"{'='*70}\n")
    
    for i, doc in enumerate(samples, 1):
        print(f"Item {i}:")
        print(f"  ID: {doc.get('_id')}")
        print(f"  Product: {doc.get('product_name', 'N/A')}")
        print(f"  Brand: {doc.get('brands', 'N/A')}")
        print(f"  Barcode: {doc.get('barcode') or doc.get('code', 'N/A')}")
        print(f"  Quantity: {doc.get('quantity', 'N/A')}")
        
        packagings = doc.get('packagings', [])
        if packagings:
            print(f"  Packaging:")
            for pkg in packagings[:2]:
                if isinstance(pkg, dict):
                    print(f"    - {pkg.get('material', 'Unknown')} " +
                          f"({pkg.get('weight', 'Unknown')} weight)")
        
        if 'validation_date' in doc:
            print(f"  Validated: {doc['validation_date']}")
        
        print()
    
    print(f"{'='*70}\n")


# ============================================================================
# Main
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Export and analyze validated plastic packaging dataset"
    )
    parser.add_argument(
        "--format",
        choices=["json", "csv"],
        help="Export format (json or csv)"
    )
    parser.add_argument(
        "--output",
        type=str,
        help="Output file path"
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Show dataset statistics"
    )
    parser.add_argument(
        "--sample",
        type=int,
        metavar="N",
        help="Show N sample items"
    )
    
    args = parser.parse_args()
    
    # Check MongoDB connection
    try:
        collection = get_collection()
        collection.estimated_document_count()
        print(f"✓ Connected to MongoDB at {MONGO_URI}")
    except Exception as e:
        print(f"✗ Failed to connect to MongoDB: {e}")
        sys.exit(1)
    
    # Execute requested action
    if args.stats:
        get_statistics()
    
    elif args.sample is not None:
        show_samples(args.sample)
    
    elif args.format and args.output:
        if args.format == "json":
            export_to_json(args.output)
        elif args.format == "csv":
            export_to_csv(args.output)
    
    else:
        # Default: show stats and sample
        get_statistics()
        show_samples(3)
        
        print("Available commands:")
        print("  --stats               Show detailed statistics")
        print("  --sample N            Show N sample items")
        print("  --format json|csv     Export format")
        print("  --output FILE         Output file path")
        print("\nExamples:")
        print("  python export_cleaned_data.py --stats")
        print("  python export_cleaned_data.py --sample 10")
        print("  python export_cleaned_data.py --format json --output data.jsonl")
        print("  python export_cleaned_data.py --format csv --output data.csv")


if __name__ == "__main__":
    main()
