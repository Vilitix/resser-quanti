import os
import time
import json
import re
from typing import TypedDict, List, Optional, Dict, Any
from langgraph.graph import StateGraph, END

# Import your existing modules
import cleanocr
import ocr
import pipelinellm
import extract_from_ocr
import fuzzy_search
import dbtoplastic
import dictionnary_ticket
import image_to_plastic
import brand_lookup # New module for DB brands

# 1. Define the Graph State
class GraphState(TypedDict):
    path: str                               # Input: Path to image/pdf
    ocr_text: Optional[str]                 # Intermediate: Raw text from OCR
    chain: Optional[str]                    # Intermediate: Identified store (e.g. "Auchan")
    items: List[pipelinellm.ReceiptItem]    # The single list of items being enriched
    stats: Dict[str, Any]                   # Logging: Durations, hardware info
    error: Optional[str]                    # Error handling
    use_llm: bool                           # Config: Whether to use LLM for extraction

# 2. Define the Nodes

def ocr_node(state: GraphState) -> Dict[str, Any]:
    print("--- [NODE: OCR] ---", flush=True)
    t0 = time.time()
    try:
        ocr_text = ocr.get_ocr_text(state["path"])
        print(f"OCR text acquired (length: {len(ocr_text)}). \n {ocr_text}\n", flush=True)
        return {
            "ocr_text": ocr_text,
            "stats": {**state.get("stats", {}), "ocr_duration": round(time.time() - t0, 2)}
        }
    except Exception as e:
        print(f"OCR Error: {str(e)}", flush=True)
        return {"error": f"OCR Error: {str(e)}"}

def clean_ocr_node(state: GraphState) -> Dict[str, Any]:
    print("--- [NODE: CLEAN OCR] ---", flush=True)
    t0 = time.time()
    ocr_text = state.get("ocr_text")
    if not ocr_text: return {"error": "No OCR text found for cleaning"}
    try:
        cleaned_ocr_text = cleanocr.clean_ocr_text(ocr_text)
        print(f"Cleaned OCR text (length: {len(cleaned_ocr_text)}). Snippet:\n{cleaned_ocr_text}...\n", flush=True)
        return {
            "ocr_text": cleaned_ocr_text,
            "stats": {**state.get("stats", {}), "clean_ocr_duration": round(time.time() - t0, 2)}
        }
    except Exception as e:
        print(f"Clean OCR Error: {str(e)}", flush=True)
        return {"error": f"Clean OCR Error: {str(e)}"}

def extraction_node(state: GraphState) -> Dict[str, Any]:
    """Pure Extraction Node (Keep LLM as is)."""
    print("--- [NODE: EXTRACTION & LOOKUP] ---", flush=True)
    t0 = time.time()
    ocr_text = state.get("ocr_text")
    if not ocr_text: return {"error": "No OCR text found for extraction"}

    try:
        if state.get("use_llm", True):
            llm_result = pipelinellm.extract_info_from_ticket(ocr_text)
            items = llm_result.get("items", [])
            chain = llm_result.get("chain", "unknown")
            print(f"LLM Extraction Complete - Chain: {chain} - Found {len(items)} items.", flush=True)
            if items:
                print(f"Sample LLM item: {items[0]}", flush=True)
        else:
            old_result_str = extract_from_ocr.extract_to_json(ocr_text)
            old_result = json.loads(old_result_str)
            chain = old_result.get("chain", "unknown")
            items = [
                pipelinellm.ReceiptItem(raw_line=it, normalized_name=it)
                for it in old_result.get("items", [])
            ]
            print(f"Regex Extraction Complete - Chain: {chain} - Found {len(items)} items.", flush=True)
        
        # Immediate Barcode Lookup
        mapping_table = dictionnary_ticket.load_from_csv()
        for item in items:
            barcode = dictionnary_ticket.is_in_table(mapping_table, item.raw_line, chain)
            if barcode:
                item.barcode = barcode
                item.source = "mapping"
        
        return {
            "items": items,
            "chain": chain,
            "stats": {**state.get("stats", {}), "extraction_duration": round(time.time() - t0, 2)}
        }
    except Exception as e:
        print(f"Extraction Error: {str(e)}", flush=True)
        return {"error": f"Extraction Error: {str(e)}"}

def brand_detection_node(state: GraphState) -> Dict[str, Any]:
    """New Node: Detects brands from the brands_db.brands_unique collection."""
    print("--- [NODE: BRAND DETECTION (DB)] ---", flush=True)
    t0 = time.time()
    items = state.get("items", [])
    
    # Initialize brand lookup (Singleton)
    lookup = brand_lookup.BrandLookup.get_instance()
    
    for item in items:
        # If LLM didn't find a brand, check our database
        if not item.brand or item.brand.lower() == "none":
            # Search in normalized_name first (as it's been cleaned post-llm)
            # but fallback to raw_line if nothing found
            found_brand = lookup.find_brand_in_text(item.normalized_name)
            if not found_brand:
                found_brand = lookup.find_brand_in_text(item.raw_line)
                
            if found_brand:
                item.brand = found_brand.upper()
                # Clean the brand name from the displayed item name
                # We use a case-insensitive regex for more robust cleaning
                pattern = re.compile(rf'\b{re.escape(found_brand)}\b', re.IGNORECASE)
                item.normalized_name = pattern.sub('', item.normalized_name).replace('  ', ' ').strip()
    
    return {
        "items": items,
        "stats": {**state.get("stats", {}), "brand_detection_duration": round(time.time() - t0, 2)}
    }

def clean_post_llm_node(state: GraphState) -> Dict[str, Any]:
    print("--- [NODE: CLEAN POST LLM] ---", flush=True)
    t0 = time.time()
    items = state.get("items", [])
    for item in items:
        # Strip leading symbols like '*' or dots that LLM might leave
        name = re.sub(r'^[\*\.\-\s]+', '', item.normalized_name).strip()
        # Remove commas and parentheses as requested
        name = name.replace(',', '').replace('(', '').replace(')', '')
        # Clean double spaces that might result from removals
        item.normalized_name = re.sub(r'\s+', ' ', name).strip()
        
        if item.brand:
            item.brand = item.brand.strip()
            
    return {
        "items": items,
        "stats": {**state.get("stats", {}), "clean_post_llm_duration": round(time.time() - t0, 2)}
    }

def fuzzy_enrichment_node(state: GraphState) -> Dict[str, Any]:
    print("--- [NODE: FUZZY ENRICHMENT] ---", flush=True)
    t0 = time.time()
    items = state.get("items", [])
    for item in items:
        if not item.barcode:
            matches = fuzzy_search.fuzzy_search_from_llm(item, limit=1)
            if matches:
                item.barcode = matches[0].get("code")
                item.source = "fuzzy"
                item.db_name = matches[0].get("product_name_fr") or matches[0].get("product_name")
        
    return {
        "items": items,
        "stats": {**state.get("stats", {}), "fuzzy_enrichment_duration": round(time.time() - t0, 2)}
    }

def get_plastic_info_node(state: GraphState) -> Dict[str, Any]:
    print("--- [NODE: GET PLASTIC INFO] ---", flush=True)
    t0 = time.time()
    items = state.get("items", [])
    for item in items:
        if item.barcode:
            info = dbtoplastic.get_plastic_info(item.barcode)
            if "error" not in info:
                item.plastic_info = info
                item.db_name = info.get("product_name") or item.db_name
                
    return {
        "items": items,
        "stats": {**state.get("stats", {}), "get_plastic_info_duration": round(time.time() - t0, 2)}
    }

def image_to_plastic_node(state: GraphState) -> Dict[str, Any]:
    print("--- [NODE: IMAGE TO PLASTIC] ---", flush=True)
    t0 = time.time()
    return {
        "stats": {**state.get("stats", {}), "image_to_plastic_duration": round(time.time() - t0, 2)}
    }

# 3. Define Flow Logic

def check_ocr_success(state: GraphState):
    if state.get("error"): return END
    return "clean"

def check_needed_fuzzy(state: GraphState):
    items = state.get("items", [])
    if not items: return "fuzzy"
    all_found = all(item.barcode is not None for item in items)
    return "plastic" if all_found else "fuzzy"

# 4. Construct the Graph

workflow = StateGraph(GraphState)

workflow.add_node("ocr", ocr_node)
workflow.add_node("clean", clean_ocr_node)
workflow.add_node("extract", extraction_node)
workflow.add_node("brand_detection", brand_detection_node) # Target Node from instruction
workflow.add_node("clean_post_llm", clean_post_llm_node)
workflow.add_node("fuzzy_enrich", fuzzy_enrichment_node)
workflow.add_node("get_plastic_info", get_plastic_info_node)
workflow.add_node("image_to_plastic", image_to_plastic_node)

workflow.set_entry_point("ocr")

workflow.add_conditional_edges("ocr", check_ocr_success, {"clean": "clean", END: END})
workflow.add_edge("clean", "extract")
workflow.add_edge("extract", "clean_post_llm")
workflow.add_edge("clean_post_llm", "brand_detection")

# Conditional Edge from Brand Detection to Plastic or Fuzzy
workflow.add_conditional_edges(
    "brand_detection",
    check_needed_fuzzy,
    {
        "fuzzy": "fuzzy_enrich",
        "plastic": "get_plastic_info"
    }
)

workflow.add_edge("fuzzy_enrich", "get_plastic_info")
workflow.add_edge("get_plastic_info", "image_to_plastic")
workflow.add_edge("image_to_plastic", END)

app_graph = workflow.compile()

# 5. Runner

def run_receipt_pipeline(file_path: str, use_llm: bool = True):
    initial_state = {
        "path": file_path,
        "ocr_text": None,
        "chain": None,
        "items": [],
        "stats": {"start_time": time.time()},
        "error": None,
        "use_llm": use_llm
    }
    final_state = app_graph.invoke(initial_state)
    return final_state

if __name__ == "__main__":
    print("Graph Ready.")