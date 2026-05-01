"""Brand lookup utilities.

Functions and a small singleton class to detect and extract brand names
from receipt text using the brands database. Helps separate brands from
product names to produce cleaner inputs for model training.
"""

import pymongo
import os
import re
import unicodedata
from typing import Set, List, Optional, Dict, Any
from normalize_utils import normalize_str as _normalize_base


def normalize_str(s: str) -> str:
    """Brand-aware normalization: strips accents, lowercases, removes non-alphanumeric."""
    return _normalize_base(s, strip_non_alnum=True)


class BrandLookup:
    _instance = None
    brands: Set[str] = set()

    def __init__(self):
        self.load_brands()

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def load_brands(self):
        """Loads brands from MongoDB brands_db.brands_unique into memory."""
        try:
            mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
            client = pymongo.MongoClient(mongo_uri, serverSelectionTimeoutMS=2000)
            db = client["brands_db"]
            collection = db["brands_unique"]
            
            # Load brands
            cursor = collection.find({}, {"name": 1})
            for doc in cursor:
                name = doc.get("name")
                if name:
                    norm_name = normalize_str(name)
                    if len(norm_name) >= 2: # Ignore too short brands like 'u'
                        self.brands.add(norm_name)
            
            print(f"Loaded {len(self.brands)} brands from DB (fully normalized).")
        except Exception as e:
            print(f"Error loading brands: {e}")

    def find_brands_in_text(self, text: str) -> List[str]:
        """Scans text for known brands using words and 2-word grams."""
        if not text: return []
        text_norm = normalize_str(text)
        words = text_norm.split()
        
        found_brands = []

        # Check single words (common)
        for word in words:
            if len(word) >= 2 and word in self.brands:
                found_brands.append(word)
        
        # Check bigrams (e.g., "BONNE MAMAN")
        if len(words) >= 2:
            for i in range(len(words) - 1):
                bi_gram = f"{words[i]} {words[i+1]}"
                if bi_gram in self.brands:
                    found_brands.append(bi_gram)
        
        return list(set(found_brands))

def extract_brand_and_clean(text: str):
    brands = BrandLookup.get_instance().find_brands_in_text(text)
    if brands:
        # Just use the first one for the basic extraction function
        brand = brands[0]
        pattern = re.compile(rf'\b{re.escape(brand)}\b', re.IGNORECASE)
        cleaned = pattern.sub('', text).replace('  ', ' ').strip()
        return cleaned, brand
    return text, None


if __name__ == "__main__":
    # --- TEST SECTION ---
    print("--- Starting Isolation Tests for brand_lookup.py ---")
    
    try:
        # 1. Test Initialization
        print("Testing initialization...")
        lookup = BrandLookup.get_instance()
        assert len(lookup.brands) > 0, "Should have loaded brands from DB"
        print(f"Loaded {len(lookup.brands)} brands.")
        
        # 2. Test Extraction
        print("Testing extraction...")
        test_text = "LARDONS FUMÉS SANS NITRITE HERTA 150 G"
        cleaned, brand = extract_brand_and_clean(test_text)
        print(cleaned,brand)        
        print(f"Original: {test_text}")
        print(f"Cleaned: {cleaned}")
        print(f"Brand: {brand}")
        
        print("\n[SUCCESS] All brand_lookup tests passed.")
        
    except Exception as e:
        print(f"[ERROR] Test failed: {e}")
        import traceback
        traceback.print_exc()

    print("--- End of Tests ---")