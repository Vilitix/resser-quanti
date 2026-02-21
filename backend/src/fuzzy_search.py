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

def _find_candidates(collection, query_words, brand_hint=None, limit_count=100):
    candidates = []
    seen_ids = set()

    def add_candidates(filter_query, batch_limit):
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
        
        # 0.2: Brand + Any meaningful words (with minimal fuzziness for plurals)
        # Filter out words that are part of the brand itself to ensure we match the product name
        safe_words = [w for w in query_words if w not in brand_hint]
        if not safe_words: 
            safe_words = query_words
            
        if len(candidates) < limit_count and safe_words:
            # Create regex for safe words to handle simple plurals
            regex_safe_words = []
            for w in safe_words:
                if len(w) > 3:
                     # Allow singular/plural flexibility (e.g. epinards -> epinard?)
                     base = w[:-1] if w.endswith('s') else w
                     regex_safe_words.append(re.compile(f"^{re.escape(base)}s?$", re.IGNORECASE))
                else:
                     regex_safe_words.append(w)
            
            # Since we can't easily do "$in" with regex list in one go reliably across all mongo versions for array fields without $elemMatch structure complexity,
            # Let's try explicit variants directly in the list
            expanded_safe_words = []
            for w in safe_words:
                expanded_safe_words.append(w)
                if len(w) > 3:
                    if w.endswith('s'): expanded_safe_words.append(w[:-1])
                    else: expanded_safe_words.append(w + 's')
            
            add_candidates({
                "brands": brand_regex,
                "_keywords": {"$in": expanded_safe_words}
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

def _score_candidate(doc, query_name_norm, query_words, brand_norm_hint=None):
    name_fr = doc.get("product_name_fr") or ""
    name_en = doc.get("product_name") or ""
    brand = doc.get("brands") or ""
    
    # Normalize product name
    prod_name_norm = normalize_str(name_fr if name_fr else name_en)
    doc_brand_norm = normalize_str(brand)

    # 1. Name Similarity (Primary)
    # Compare the query Name (without brand) against the Product Name (without brand)
    sim_score = SequenceMatcher(None, query_name_norm, prod_name_norm).ratio()
    
    # 2. Word presence bonus (Focus on name words)
    words_hit = 0
    keywords = doc.get("_keywords", [])
    
    # Filter out brand words from query_words for this check to avoid double counting brand matches
    name_query_words = [w for w in query_words if w not in (brand_norm_hint or "")]
    if not name_query_words:
        name_query_words = query_words

    for w in name_query_words:
        variants = [w]
        if w.endswith('s') and len(w) > 3: variants.append(w[:-1])
        elif not w.endswith('s') and len(w) > 3: variants.append(w + 's')
        
        # Check if word is in the PRODUCT NAME or keywords (exclude brand field from here implicitly)
        if any(v in prod_name_norm or v in keywords for v in variants):
            words_hit += 1
                
    coverage = words_hit / len(name_query_words) if name_query_words else 0
    
    # 3. Exact containment bonus (Name only)
    query_clean = " ".join(name_query_words)
    contains_bonus = 0.2 if (query_clean and (query_clean in prod_name_norm or prod_name_norm in query_clean)) else 0
    
    # 4. Brand Match (Separate Factor)
    brand_score = 0.0
    if brand_norm_hint and doc_brand_norm:
        if brand_norm_hint == doc_brand_norm:
            brand_score = 1.0
        elif brand_norm_hint in doc_brand_norm or doc_brand_norm in brand_norm_hint:
            brand_score = 0.8
        else:
            brand_score = SequenceMatcher(None, brand_norm_hint, doc_brand_norm).ratio()
            if brand_score < 0.6: brand_score = 0.0 # Threshold for noise
            
    # 5. Combined Score Logic
    # If Brand was provided, it splits the weight. If not, Name is 100%.
    
    if brand_norm_hint:
        # Heavily penalize if Name doesn't match, even if Brand does.
        # Structure: 60% Name Sim, 20% Name Coverage, 20% Brand Match
        # BUT: If Name Sim is very low (< 0.2), Brand shouldn't save it (unless it's a generic product case?)
        
        final_score = (
            (sim_score * 0.5) + 
            (coverage * 0.2) + 
            (contains_bonus * 0.1) +
            (brand_score * 0.2)
        )
        
        # Penalty: If name similarity is trash, tank the score.
        if sim_score < 0.2:
            final_score *= 0.5
            
    else:
        # Classic single string search (User didn't provide separate Name/Brand)
        # Revert to holistic? No, because we separated query_name_norm.
        # Assuming query_name_norm IS the full string here.
        final_score = (sim_score * 0.7) + (coverage * 0.2) + (contains_bonus * 0.1)

    return {
        "score": min(1.0, final_score),
        "details": {
            "name_sim": round(sim_score, 2),
            "cov": round(coverage, 2),
            "brand_score": round(brand_score if brand_norm_hint else 0, 2),
        }
    }

def _search_core(query_str, brand_hint=None, limit=5):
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
    query_name_norm = normalize_str(query_str) # Just the name part
    
    # Full string for candidate generation (still useful to find matches)
    full_query_str = f"{brand_hint} {query_str}".strip()
    full_query_norm = normalize_str(full_query_str)
    
    # Generate search words from the FULL query to find candidates
    all_words = [w for w in full_query_norm.split() if len(w) > 2]
    
    # 1. Find Candidates
    candidates = _find_candidates(collection, all_words, brand_hint=normalized_brand, limit_count=100)

    # 2. Rank Candidates
    results = []
    for doc in candidates:
        # CRITICAL: Pass 'query_name_norm' (just name) and 'normalized_brand' separately
        # 'all_words' contains everything, so scoring needs to be careful (handled inside).
        scoring = _score_candidate(doc, query_name_norm, all_words, brand_norm_hint=normalized_brand)
        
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

def fuzzy_search_from_llm(llm_item, limit=5):
    """
    Search using output from PipelineLLM.
    Expects either a ReceiptItem object or a json like:
    {
       "normalized_name": "...",
       "brand": "..."
    }
    """
    if hasattr(llm_item, "normalized_name"):
        name = getattr(llm_item, "normalized_name", "")
        brand = getattr(llm_item, "brand", "")
    else:
        name = llm_item.get("normalized_name", "")
        brand = llm_item.get("brand", "")
    
    # If using LLM Item, we treat name and brand as distinctly useful hints
    return _search_core(name, brand_hint=brand, limit=limit)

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
            {"normalized_name": "SAUCE SOJA", "brand": "SUZIWAN"},
            {"normalized_name": "CRUESLI CHOCOLAT", "brand": "QUAKER"},
            {"normalized_name": "SUCRE BLANC", "brand": "AUCHAN"},
            {"normalized_name": "SAUCE PESTO", "brand": "BARILLA"},
        ]
        
        print(f"Running LLM-style tests...")
        for t in test_cases:
            print(f"\nQuery: Name='{t['normalized_name']}', Brand='{t['brand']}'")
            matches = fuzzy_search_from_llm(t, limit=1)
            if matches:
                 m = matches[0]
                 print(f"Match: [{m['score']}] {m['product_name_fr'] or m['product_name']} ({m['brands']})")
                 print(f"Details: {m['match_details']}")
            else:
                 print("No match found")