import pymongo
import os
import re
import unicodedata
from typing import Set, List, Optional, Dict, Any

def normalize_str(s):
    if not s: return ""
    # Remove accents
    normform = unicodedata.normalize('NFKD', s)
    s = "".join([c for c in normform if not unicodedata.combining(c)]).lower()
    # Remove non-alphanumeric characters (except spaces for bigrams)
    s = re.sub(r'[^a-z0-9\s]', '', s)
    return s.strip()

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

    def find_brand_in_text(self, text: str) -> Optional[str]:
        """Scans text for known brands using words and 2-word grams."""
        if not text: return None
        text_norm = normalize_str(text)
        print(text_norm)
        words = text_norm.split()
        
        # Check single words (common)
        for word in words:
            print(word)
            if len(word) >= 2 and word in self.brands:
                return word
        
        # Check bigrams (e.g., "BONNE MAMAN")
        if len(words) >= 2:
            for i in range(len(words) - 1):
                bi_gram = f"{words[i]} {words[i+1]}"
                if bi_gram in self.brands:
                    return bi_gram
        
        return None

def extract_brand_and_clean(text: str):
    brand = BrandLookup.get_instance().find_brand_in_text(text)
    if brand:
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