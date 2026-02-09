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
    Features: Tiered candidate fetching, brand prioritization, length penalty, 
    and smart word matching (singular/plural, concatenated words).
    """

    try:
        mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
        client = pymongo.MongoClient(mongo_uri, serverSelectionTimeoutMS=2000)
        db = client["off"]
        collection = db["products"]
    except Exception as e:
        print(f"Error connecting to MongoDB: {e}")
        return []

    # Normalize query
    query_str = query_str.strip()
    if not query_str:
        return []
    
    full_query_norm = normalize_str(query_str)
    
    # Filter out short words (<= 3 chars) for search/coverage to avoid noise
    query_words = [w for w in full_query_norm.split() if len(w) > 3]
    if not query_words:
        query_words = [w for w in full_query_norm.split() if len(w) > 1]
    if not query_words:
        query_words = full_query_norm.split()
        
    # query_norm is now the "cleaned" version used for search and most scoring
    query_norm = " ".join(query_words)

    # Tiered search for candidates
    # We want to find documents matching as many words as possible first.
    candidates = []
    seen_ids = set()

    def add_candidates(filter_query, limit_count):
        if len(candidates) >= limit_count:
            return 0
        new_docs = list(collection.find(filter_query).limit(limit_count - len(candidates)))
        added = 0
        for d in new_docs:
            if d["_id"] not in seen_ids:
                candidates.append(d)
                seen_ids.add(d["_id"])
                added += 1
        return added
    # Tier 1: Match ALL query words in _keywords (Highest precision)
    add_candidates({"_keywords": {"$all": query_words}}, 100)
    print(f"Tier 1: {len(candidates)} candidates")
    # Tier 2: Match at least 2 words if possible
    if len(candidates) < 50 and len(query_words) >= 2:
        for i in range(len(query_words)):
            for j in range(i + 1, len(query_words)):
                add_candidates({"_keywords": {"$all": [query_words[i], query_words[j]]}}, 100)
    print(f"Tier 2: {len(candidates)} candidates")
    
    # Tier 3: Match any single word in multiple fields (Broadest)
    if len(candidates) < 100:
        word_filters = []
        for w in query_words:
            variants = [w]
            if w.endswith('s') and len(w) > 3: variants.append(w[:-1])
            elif not w.endswith('s') and len(w) > 3: variants.append(w + 's')
            
            for v in variants:
                word_filters.append({"_keywords": v})
                word_filters.append({"brands": {"$regex": re.escape(v), "$options": "i"}})
                word_filters.append({"product_name_fr": {"$regex": re.escape(v), "$options": "i"}})
            
        add_candidates({"$or": word_filters}, 400)
    print(f"Tier 3: {len(candidates)} candidates")
    # Ranking
    results = []
    for doc in candidates:
        name_fr = doc.get("product_name_fr") or ""
        name_en = doc.get("product_name") or ""
        brand = doc.get("brands") or ""
        
        # Combine brand and name into a single "identity" string for holistic matching
        # This is key for matching "SUZIWAN SAUCE SOJA" to "Suzi Wan" + "Sauce soja"
        fullname = f"{brand} {name_fr if name_fr else name_en}".strip()
        fullname_norm = normalize_str(fullname)
        
        # 1. Holistic similarity (Primary score)
        # SequenceMatcher handles things like missing spaces or slightly different orders
        # We use full_query_norm here to include the short words (len <= 3) for better holistic matching
        sim_score = SequenceMatcher(None, full_query_norm, fullname_norm).ratio()
        
        # 2. Word presence bonus
        # We check each word and its singular/plural variant to be more flexible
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
        # If the query is entirely within the name or vice versa (e.g. "SUCRE" in "AUCHAN SUCRE BLANC")
        contains_bonus = 0.2 if query_norm in fullname_norm or fullname_norm in query_norm else 0
        
        # 4. Length Penalty
        # Still useful but we make it milder as holistic sim is our main focus
        len_ratio = min(len(query_norm), len(fullname_norm)) / max(len(query_norm), len(fullname_norm))
        penalty = 1.0 - (0.25 * (1.0 - len_ratio) * (1.1 - coverage))
        # Final weighted score
        # Holistic similarity is now the dominant factor (75%)
        final_score = (
            (sim_score * 0.75) + 
            (coverage * 0.15) + 
            (contains_bonus * 0.1)
        ) * penalty

        results.append({
            "code": doc.get("code", ""),
            "product_name_fr": name_fr,
            "product_name": name_en,
            "generic_name_fr": doc.get("generic_name_fr", ""),
            "brands": brand,
            "score": round(min(1.0, final_score), 3),
            "match_details": {
                "sim": round(sim_score, 2),
                "cov": round(coverage, 2),
                "penalty": round(penalty, 2)
            }
        })

    # Sort and filter
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:limit]

if __name__ == "__main__":
    search_query = " ".join(sys.argv[1:])
    
    if search_query:
        print(f"\n--- Searching for: '{search_query}' ---")
        matches = fuzzy_find_product(search_query)
        for i, m in enumerate(matches):
            print(f"{i+1}. [{m['score']}] {m['product_name_fr'] or m['product_name']} ({m['brands'] or 'N/A'})")
            print(f"   Details: {m['match_details']}")
    else:
        test_queries = [
    "AUCHAN SUCRE BLANC",
    "VERGERS ASTERIX PO",
    "QUAKER CRUESLI CHO",
    "SUZIWAN SAUCE SOJA",
    "BARILLA SAUCE PEST",
    "BARILLA COQUILLETT",
    "OIGNON 1KG GAMME +",
    "PDT FRITE PUREE PO",
    "TOMATE RONDE EN GR",
    "FOURNEE DOREE BRIO",
    "BANANE ANTILLES 5",
    "AUCHAN WRAPS X6 370G",
    "NATURE VALLEY BARR",
    "LONGUE CONSERVATIO",
    "BANANE ANTILLES 3",
    "BLANC DE POIREAU 5",
    "FLEURY JB SUP CSN",
    "FINDUS EPINARDS BR",
    "FILET TRANCHE POUL",
    "FLEURY JB SUP CSN",
    "KLEENEX NOUV FAMIL",
    "BOITE DE MOUCHOIR"
  ]
        print(f"Running batch tests on {len(test_queries)} items...")
        for x in test_queries:
            matches = fuzzy_find_product(x, limit=1)
            if matches:
                m = matches[0]
                print(f"Query: '{x:20}' => Match: [{m['score']}] {m['product_name_fr'] or m['product_name']} ({m['brands'] or 'N/A'})")
            else:
                print(f"Query: '{x:20}' => No match found")