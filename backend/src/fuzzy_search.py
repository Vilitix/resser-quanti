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

def _get_collection():
    try:
        mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
        client = pymongo.MongoClient(mongo_uri, serverSelectionTimeoutMS=2000)
        db = client["off"]
        return db["products"]
    except Exception as e:
        print(f"Error connecting to MongoDB: {e}")
        return None

def _find_candidates(collection, query_words, brand_hint=None, category_hint=None, limit_count=100):
    candidates = []
    seen_ids = set()

    def add_candidates(filter_query, batch_limit):
        if category_hint:
            cat = category_hint.lower().strip()

            # Check both English and French category tags
            filter_query["categories_tags"] = {
                "$in": [f"en:{cat}", f"fr:{cat}"]
            }

        if len(candidates) >= limit_count:
            return 0
        
        needed = limit_count - len(candidates)
        # Fetch slightly more to account for duplicates already seen
        docs = list(collection.find(filter_query).limit(needed + 50))
        
        added = 0
        for d in docs:
            if len(candidates) >= limit_count:
                break
            if d["_id"] not in seen_ids:
                candidates.append(d)
                seen_ids.add(d["_id"])
                added += 1
        return added

    # Tier 0: Brand Specific Search (Highest Priority)
    if brand_hint:
        brand_regex = {"$regex": re.escape(brand_hint), "$options": "i"}
        
        # 0.1: Brand + All Words (Very specific)
        add_candidates({
            "brands": brand_regex,
            "_keywords": {"$all": query_words}
        }, limit_count)
        
        # 0.2: Brand + Any meaningful words
        # Filter out words that are part of the brand itself to ensure we match the product name
        safe_words = [w for w in query_words if w not in brand_hint]
        if not safe_words: 
            safe_words = query_words
            
        if len(candidates) < limit_count and safe_words:
             add_candidates({
                "brands": brand_regex,
                "_keywords": {"$in": safe_words}
            }, limit_count)

    # Tier 1: Match ALL query words in _keywords (Highest precision for non-brand focused)
    add_candidates({"_keywords": {"$all": query_words}}, limit_count)
    
    # Tier 2: Match at least 2 words if possible (if we have >2 words)
    if len(candidates) < (limit_count // 2) and len(query_words) >= 2:
        for i in range(len(query_words)):
            for j in range(i + 1, len(query_words)):
                 if len(candidates) >= limit_count: break
                 add_candidates({"_keywords": {"$all": [query_words[i], query_words[j]]}}, limit_count)

    # Tier 3: Match any single word in multiple fields (Broadest)
    if len(candidates) < limit_count:
        word_filters = []
        for w in query_words:
            variants = [w]
            if w.endswith('s') and len(w) > 3: variants.append(w[:-1])
            elif not w.endswith('s') and len(w) > 3: variants.append(w + 's')
            
            for v in variants:
                word_filters.append({"_keywords": v})
                word_filters.append({"brands": {"$regex": re.escape(v), "$options": "i"}})
                word_filters.append({"product_name_fr": {"$regex": re.escape(v), "$options": "i"}})
            
        if word_filters:
            add_candidates({"$or": word_filters}, limit_count)
            
    return candidates

def _score_candidate(doc, full_query_norm, query_words, brand_norm_hint=None):
    name_fr = doc.get("product_name_fr") or ""
    name_en = doc.get("product_name") or ""
    brand = doc.get("brands") or ""
    
    # Combine brand and name into a single "identity" string for holistic matching
    fullname = f"{brand} {name_fr if name_fr else name_en}".strip()
    fullname_norm = normalize_str(fullname)
    
    # 1. Holistic similarity (Primary score)
    sim_score = SequenceMatcher(None, full_query_norm, fullname_norm).ratio()
    
    # 2. Word presence bonus
    words_hit = 0
    keywords = doc.get("_keywords", [])
    
    for w in query_words:
        variants = [w]
        if w.endswith('s') and len(w) > 3: variants.append(w[:-1])
        elif not w.endswith('s') and len(w) > 3: variants.append(w + 's')
        
        if any(v in fullname_norm or v in keywords for v in variants):
            words_hit += 1
                
    coverage = words_hit / len(query_words) if query_words else 0
    
    # 3. Exact containment bonus
    query_clean = " ".join(query_words)
    contains_bonus = 0.2 if query_clean in fullname_norm or fullname_norm in query_clean else 0
    
    # 4. Brand Specific Bonus (Smart Brand Usage)
    brand_bonus = 0.0
    if brand_norm_hint:
        # Check if the document's BRAND field matches the provided brand hint
        doc_brand_norm = normalize_str(brand)
        
        # Check for inclusion
        if brand_norm_hint in doc_brand_norm or doc_brand_norm in brand_norm_hint:
             brand_bonus = 0.20
        
        # Check for strong similarity
        if doc_brand_norm and SequenceMatcher(None, brand_norm_hint, doc_brand_norm).ratio() > 0.8:
            brand_bonus = 0.30

    # 5. Length Penalty
    len_ratio = min(len(full_query_norm), len(fullname_norm)) / max(len(full_query_norm), len(fullname_norm))
    penalty = 1.0 - (0.25 * (1.0 - len_ratio) * (1.1 - coverage))
    
    # Final weighted score
    final_score = (
        (sim_score * 0.6) + 
        (coverage * 0.1) + 
        (contains_bonus * 0.1) +
        (brand_bonus) 
    ) * penalty
    
    return {
        "score": min(1.0, final_score),
        "details": {
            "sim": round(sim_score, 2),
            "cov": round(coverage, 2),
            "brand_bonus": round(brand_bonus, 2),
            "penalty": round(penalty, 2)
        }
    }

def _search_core(query_str, brand_hint=None, category_hint=None, limit=5):
    """
    Core search function that handles candidate fetching and ranking.
    """
    collection = _get_collection()
    if collection is None:
        return []

    query_str = query_str.strip()
    brand_hint = brand_hint.strip() if brand_hint else ""

    if not query_str and not brand_hint:
        return []
        
    normalized_brand = normalize_str(brand_hint) if brand_hint else ""
    full_query_str = f"{brand_hint} {query_str}".strip()
    full_query_norm = normalize_str(full_query_str)
    
    # Generate search words
    words = [w for w in full_query_norm.split() if len(w) > 3]
    if not words:
        words = [w for w in full_query_norm.split() if len(w) > 1]
    if not words:
        words = full_query_norm.split()
    
    query_words = words

    # 1. Find Candidates
    candidates = _find_candidates(collection, query_words, brand_hint=normalized_brand, category_hint=category_hint,limit_count=100)

    # Fallback: If no candidates found with category_hint, try without brand hint to get more results
    
    if not candidates and category_hint:
        print(f"Fallback: No items in '{category_hint}'. Retrying without category filter...")
        candidates = _find_candidates(collection, query_words, brand_hint=normalized_brand, category_hint=None,limit_count=100)

    if not candidates and brand_hint:
        print("Final Fallback: No items with brand. Retrying all...")
        candidates = _find_candidates(collection, query_words, brand_hint=None, category_hint=None,limit_count=100)

    # 2. Rank Candidates
    results = []
    for doc in candidates:
        scoring = _score_candidate(doc, full_query_norm, query_words, brand_norm_hint=normalized_brand)
        
        results.append({
            "code": doc.get("code", ""),
            "product_name_fr": doc.get("product_name_fr"),
            "product_name": doc.get("product_name"),
            "generic_name_fr": doc.get("generic_name_fr", ""),
            "brands": doc.get("brands"),
            "score": round(scoring["score"], 3),
            "match_details": scoring["details"]
        })

    # Sort and return
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:limit]

def fuzzy_find_product(query_str, limit=5):
    """
    Classic entry point: Search using a single query string.
    """
    return _search_core(query_str, limit=limit)

def fuzzy_search_from_llm(llm_item_json, limit=5):
    """
    Search using output from PipelineLLM.
    Expects json like:
    {
       "normalized_name": "...",
       "brand": "..."
       ""category": "..." (optional)
    }
    """
    name = llm_item_json.get("normalized_name", "")
    brand = llm_item_json.get("brand", "")
    category = llm_item_json.get("category", "")
    
    # If using LLM Item, we treat name and brand as distinctly useful hints
    return _search_core(name, brand_hint=brand, category_hint=category, limit=limit)

if __name__ == "__main__":
    import json
    
    search_query = " ".join(sys.argv[1:])
    
    if search_query:
        print(f"\n--- Searching for: '{search_query}' ---")
        matches = fuzzy_find_product(search_query)
        for i, m in enumerate(matches):
            print(f"{i+1}. [{m['score']}] {m['product_name_fr'] or m['product_name']} ({m['brands'] or 'N/A'})")
            print(f"   Details: {m['match_details']}")
    else:
        # Example Test for new functionality
        test_cases = [
            {"normalized_name": "SAUCE SOJA", "brand": "SUZIWAN", "category": "sauces"},
            {"normalized_name": "CRUESLI CHOCOLAT", "brand": "QUAKER", "category": "cereals"},
            {"normalized_name": "SUCRE BLANC", "brand": "AUCHAN", "category": "sugars"},
            {"normalized_name": "SAUCE PESTO", "brand": "BARILLA", "category": "sauces"},
        ]
        
        print(f"Running LLM-style tests...")
        for t in test_cases:
            print(f"\nQuery: Name='{t['normalized_name']}', Brand='{t['brand']}', Category='{t['category']}'")
            matches = fuzzy_search_from_llm(t, limit=1)
            if matches:
                 m = matches[0]
                 print(f"Match: [{m['score']}] {m['product_name_fr'] or m['product_name']} ({m['brands']})")
                 print(f"Details: {m['match_details']}")
            else:
                 print("No match found")