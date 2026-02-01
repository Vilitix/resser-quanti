import pymongo
import os
import sys
import re
import unicodedata
from difflib import SequenceMatcher

def normalize_str(s):
    """
    Normalizes string by removing accents and converting to lowercase.
    """
    if not s:
        return ""
    normform = unicodedata.normalize('NFKD', s)
    return "".join([c for c in normform if not unicodedata.combining(c)]).lower()

def fuzzy_find_product(query_str, limit=5):
    """
    Performs a fuzzy search in the OFF products collection.
    Prioritizes matches in _keywords, then product_name_fr and generic_name_fr.
    Handles accent normalization for OCR compatibility.
    """

    try:
        mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
        client = pymongo.MongoClient(mongo_uri, serverSelectionTimeoutMS=2000)
        db = client["off"]
        collection = db["products"]
        # Verify connection
        client.admin.command('ping')
    except Exception as e:
        print(f"Error connecting to MongoDB: {e}")
        return []

    # Normalize query
    query_str = query_str.strip()
    if not query_str:
        return []
    
    query_norm = normalize_str(query_str)
    query_words = query_norm.split()

    # use $or (from mongodb) for candidates but we will sort them by match count in Python.
    word_filters = []
    for w in query_words:
        word_norm = normalize_str(w)
        word_filters.append({
            "$or": [
                {"_keywords": word_norm},
                {"_keywords": {"$regex": f"^{re.escape(word_norm)}", "$options": "i"}},
                {"product_name_fr": {"$regex": re.escape(word_norm), "$options": "i"}},
                {"product_name": {"$regex": re.escape(word_norm), "$options": "i"}},
                {"generic_name_fr": {"$regex": re.escape(word_norm), "$options": "i"}},
                {"brands": {"$regex": re.escape(word_norm), "$options": "i"}},
                {"brands_tags": {"$in": [f"en:{word_norm}", f"fr:{word_norm}", f"xx:{word_norm}", word_norm]}}
            ]
        })

    # Find candidates that match AT LEAST ONE word
    if not word_filters:
        return []
    #find products matching ALL words
    search_filter = {"$and": word_filters}
    candidates = list(collection.find(search_filter).limit(100))
    
    # If few results, try to find products matching N-1 words, then N-2, etc.
    # For simplicity, we fallback to a broad $or and let the Python ranking handle it
    if len(candidates) < 20:
        broader_filter = {"$or": [f["$or"] for f in word_filters for f in [f]]} # Flattening nested $ors
        # Actually more efficient:
        flat_or = []
        for wf in word_filters:
            flat_or.extend(wf["$or"])
        
        # We take more candidates when we use OR to ensure we don't miss the right one
        additional_candidates = list(collection.find({"$or": flat_or}).limit(500))
        
        # Deduplicate candidates by _id
        existing_ids = {c["_id"] for c in candidates}
        for c in additional_candidates:
            if c["_id"] not in existing_ids:
                candidates.append(c)
                existing_ids.add(c["_id"])

    # Ranking
    results = []
    for doc in candidates:
        name_fr = doc.get("product_name_fr") or ""
        name_en = doc.get("product_name") or ""
        generic_fr = doc.get("generic_name_fr") or ""
        
        # Normalize DB values for comparison
        name_norm = normalize_str(name_fr if name_fr else name_en)
        generic_norm = normalize_str(generic_fr)
        
        keywords = doc.get("_keywords", []) # Keywords are usually already lowercased and often unaccented
        brand_tags = [normalize_str(bt) for bt in doc.get("brands_tags", [])]
        brand = doc.get("brands", "Unknown")
        brand_norm = normalize_str(brand)
        
        code = doc.get("code", "")
    
        # Score 1: Keyword density matching
        kw_matches = sum(1 for word in query_words if word in keywords)
        kw_score = kw_matches / len(query_words) if query_words else 0
        
        # Word-start match in keywords is very strong for truncated OCR names
        kw_start_matches = sum(1 for qw in query_words if any(kw.startswith(qw) for kw in keywords))
        kw_start_score = kw_start_matches / len(query_words) if query_words else 0

        # Score 2: Product Name & Generic Name similarity (Normalized)
        name_sim = SequenceMatcher(None, query_norm, name_norm).ratio()
        gen_sim = SequenceMatcher(None, query_norm, generic_norm).ratio() if generic_norm else 0
        combined_name_sim = max(name_sim, gen_sim)

        # Score 3: Brand similarity (including tags)
        bt_matches = sum(1 for word in query_words if any(word in bt for bt in brand_tags))
        bt_score = bt_matches / len(query_words) if query_words else 0
        brand_sim = SequenceMatcher(None, query_norm, brand_norm).ratio() if brand else 0
        combined_brand_score = max(bt_score, brand_sim)

        # Combine scores with weights
        # Prioritize keywords and brand matches
        final_score = (kw_start_score * 0.35) + (kw_score * 0.15) + (combined_name_sim * 0.3) + (combined_brand_score * 0.2)

        results.append({
            "code": code,
            "product_name_fr": name_fr,
            "product_name": name_en,
            "generic_name_fr": generic_fr,
            "brands": brand,
            "score": round(final_score, 3),
            "match_details": {
                "kw_score": kw_score,
                "name_sim": combined_name_sim,
                "brand_score": combined_brand_score
            }
        })

    # Sort by total score descending
    results.sort(key=lambda x: x["score"], reverse=True)
    
    return results[:limit]

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python fuzzy_search.py <search_string>")
        sys.exit(1)
    
    search_query = " ".join(sys.argv[1:])
    print(f"Searching for: '{search_query}'...")
    
    matches = fuzzy_find_product(search_query)
    
    if not matches:
        print("No matches found.")
    else:
        print(f"\nTop {len(matches)} matches:")
        for idx, m in enumerate(matches, 1):
            print(f"{idx}. [{m['score']}] {m['product_name_fr'] or m['product_name']} ({m['brands']}) - Code: {m['code']}")
