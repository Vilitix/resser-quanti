"""
graph_pipeline.py  (renamed from Graphpipeline.py)

LangGraph-based receipt processing pipeline.
Changes vs. old file:
  - Imports ReceiptItem from receipt_item (no LLM dependency at import time)
  - dictionnary_ticket CSV loaded once at module level (not per-request)
  - Error propagation guard applied after every fallible node
  - image_to_plastic_node left as a stub (feature not yet implemented)
  - On CUDA, plastic weight uses Qwen3-Embedding-4B (full or GGUF path) + qwen_textonly_xgboost.joblib (see plastic_qwen_embed);
    full GPU Docker path is validated manually. CPU uses Mongo + TF-IDF + sklearn joblibs.
"""

import os
import gc
import time
import json
import re
import torch
from typing import TypedDict, List, Optional, Dict, Any
from langgraph.graph import StateGraph, END

import cleanocr
import ocr
import pipelinellm
import extract_from_ocr
import fuzzy_search
import dbtoplastic
import dictionnary_ticket
import image_to_plastic
import brand_lookup
import gpu_residency
from receipt_item import ReceiptItem

# --- Module-level CSV cache: loaded once, not per request ---
_mapping_table: Optional[dict] = None

def _get_mapping_table() -> dict:
    global _mapping_table
    if _mapping_table is None:
        _mapping_table = dictionnary_ticket.load_from_csv()
    return _mapping_table

def invalidate_mapping_cache() -> None:
    """Call this after saving changes to the CSV so the next request reloads."""
    global _mapping_table
    _mapping_table = None


# ---------------------------------------------------------------------------
# 1. Graph State
# ---------------------------------------------------------------------------
class GraphState(TypedDict):
    path: str                               # Input: Path to image/pdf
    ocr_text: Optional[str]                 # Intermediate: Raw text from OCR
    chain: Optional[str]                    # Intermediate: Identified store (e.g. "Auchan")
    items: List[ReceiptItem]                # The single list of items being enriched
    stats: Dict[str, Any]                   # Logging: Durations, hardware info
    error: Optional[str]                    # Error handling
    use_llm: bool                           # Config: Whether to use LLM for extraction


# ---------------------------------------------------------------------------
# 2. Helper: error guard
# ---------------------------------------------------------------------------
def _has_error(state: GraphState) -> bool:
    return bool(state.get("error"))


# ---------------------------------------------------------------------------
# 3. Nodes
# ---------------------------------------------------------------------------
def ocr_node(state: GraphState) -> Dict[str, Any]:
    print("--- [NODE: OCR] ---", flush=True)
    t0 = time.time()
    try:
        gpu_residency.prepare_for_ocr()
        ocr_text = ocr.get_ocr_text(state["path"])
        try:
            gpu_residency.on_ocr_finished()
        except Exception as e:
            print(f"Warning: on_ocr_finished: {e}", flush=True)
        print(f"OCR text acquired (length: {len(ocr_text)}).\n{ocr_text}\n", flush=True)
        return {
            "ocr_text": ocr_text,
            "stats": {**state.get("stats", {}), "ocr_duration": round(time.time() - t0, 2)},
        }
    except Exception as e:
        print(f"OCR Error: {e}", flush=True)
        return {"error": f"OCR Error: {e}"}


def clean_ocr_node(state: GraphState) -> Dict[str, Any]:
    print("--- [NODE: CLEAN OCR] ---", flush=True)
    t0 = time.time()
    ocr_text = state.get("ocr_text")
    if not ocr_text:
        return {"error": "No OCR text found for cleaning"}
    try:
        cleaned = cleanocr.clean_ocr_text(ocr_text)
        print(f"Cleaned OCR text (length: {len(cleaned)}).\n{cleaned}...\n", flush=True)
        return {
            "ocr_text": cleaned,
            "stats": {**state.get("stats", {}), "clean_ocr_duration": round(time.time() - t0, 2)},
        }
    except Exception as e:
        print(f"Clean OCR Error: {e}", flush=True)
        return {"error": f"Clean OCR Error: {e}"}


def extraction_node(state: GraphState) -> Dict[str, Any]:
    """Pure Extraction Node — calls LLM or regex depending on hardware."""
    print("--- [NODE: EXTRACTION & LOOKUP] ---", flush=True)
    t0 = time.time()
    ocr_text = state.get("ocr_text")
    if not ocr_text:
        return {"error": "No OCR text found for extraction"}

    try:
        if state.get("use_llm", True):
            llm_result = pipelinellm.extract_info_from_ticket(ocr_text)
            items = llm_result.get("items", [])
            chain = llm_result.get("chain", "unknown")
            print(f"LLM Extraction — Chain: {chain} — {len(items)} items.", flush=True)
            if items:
                print(f"Sample item: {items[0]}", flush=True)
        else:
            old_result_str = extract_from_ocr.extract_to_json(ocr_text)
            old_result = json.loads(old_result_str)
            chain = old_result.get("chain", "unknown")
            items = [
                ReceiptItem(raw_line=it, normalized_name=it)
                for it in old_result.get("items", [])
            ]
            print(f"Regex Extraction — Chain: {chain} — {len(items)} items.", flush=True)

        # NOTE: mapping lookup is deferred to mapping_lookup_node, which runs after
        # clean_post_llm. At that point normalized_name is in its final clean state,
        # matching exactly what the user confirmed via the frontend.

        try:
            gpu_residency.on_extraction_finished()
        except Exception as e:
            print(f"Warning: on_extraction_finished: {e}", flush=True)
        return {
            "items": items,
            "chain": chain,
            "stats": {**state.get("stats", {}), "extraction_duration": round(time.time() - t0, 2)},
        }
    except Exception as e:
        print(f"Extraction Error: {e}", flush=True)
        return {"error": f"Extraction Error: {e}"}


def mapping_lookup_node(state: GraphState) -> Dict[str, Any]:
    """Checks cleaned normalized names against the saved CSV mapping table.

    Runs AFTER clean_post_llm so the name being looked up matches exactly
    what the user confirmed via the frontend (/api/mapping/confirm sends
    item.ocr_name = the cleaned normalized_name).
    """
    print("--- [NODE: MAPPING LOOKUP] ---", flush=True)
    t0 = time.time()
    try:
        items = state.get("items", [])
        chain = state.get("chain", "unknown")
        mapping_table = _get_mapping_table()

        for item in items:
            if item.barcode:  # already resolved (shouldn't happen here, but guard anyway)
                continue
            barcode = (
                dictionnary_ticket.is_in_table(mapping_table, item.normalized_name, chain)
                or dictionnary_ticket.is_in_table(mapping_table, item.raw_line, chain)
            )
            if barcode:
                item.barcode = barcode if barcode.upper() != "VRAC" else None
                item.is_bulk = barcode.upper() == "VRAC"
                item.source = "mapping"
                print(f"  [MAPPING HIT] '{item.normalized_name}' -> {barcode}", flush=True)

        return {
            "items": items,
            "stats": {**state.get("stats", {}), "mapping_lookup_duration": round(time.time() - t0, 2)},
        }
    except Exception as e:
        print(f"Mapping Lookup Error: {e}", flush=True)
        return {"error": f"Mapping Lookup Error: {e}"}




def brand_detection_node(state: GraphState) -> Dict[str, Any]:
    """Detects brands from the brands_db.brands_unique MongoDB collection."""
    print("--- [NODE: BRAND DETECTION (DB)] ---", flush=True)
    t0 = time.time()
    try:
        items = state.get("items", [])

        lookup = brand_lookup.BrandLookup.get_instance()
        for item in items:
            if not item.brand or item.brand.lower() == "none":
                found = lookup.find_brands_in_text(item.normalized_name)
                if not found:
                    found = lookup.find_brands_in_text(item.raw_line)
                if found:
                    item.brand = found

        return {
            "items": items,
            "stats": {**state.get("stats", {}), "brand_detection_duration": round(time.time() - t0, 2)},
        }
    except Exception as e:
        print(f"Brand Detection Error: {e}", flush=True)
        return {"error": f"Brand Detection Error: {e}"}


def clean_post_llm_node(state: GraphState) -> Dict[str, Any]:
    print("--- [NODE: CLEAN POST LLM] ---", flush=True)
    t0 = time.time()
    try:
        items = state.get("items", [])
        for item in items:
            name = re.sub(r'^[\*\.\-\s]+', '', item.normalized_name).strip()
            name = name.replace(',', '').replace('(', '').replace(')', '')
            item.normalized_name = re.sub(r'\s+', ' ', name).strip()
            if item.brand:
                item.brand = item.brand.strip()

        return {
            "items": items,
            "stats": {**state.get("stats", {}), "clean_post_llm_duration": round(time.time() - t0, 2)},
        }
    except Exception as e:
        print(f"Clean Post LLM Error: {e}", flush=True)
        return {"error": f"Clean Post LLM Error: {e}"}


def fuzzy_enrichment_node(state: GraphState) -> Dict[str, Any]:
    print("--- [NODE: FUZZY ENRICHMENT] ---", flush=True)
    t0 = time.time()
    try:
        items = state.get("items", [])
        for item in items:
            if not item.barcode and not getattr(item, 'is_bulk', False):
                query_name = item.normalized_name
                query_brand = item.brand or ""
                matches = fuzzy_search.fuzzy_search_from_llm(item, limit=1)
                if matches:
                    best = matches[0]
                    score = best.get("score", 0.0)
                    
                    if score < 0.5:
                        item.source = "fuzzy_low_score"
                        item.db_name = None
                        item.barcode = None
                        print(f"  [FUZZY SKIP] '{query_name}' score={score} < 0.5 -> marking not found", flush=True)
                    else:
                        item.barcode = best.get("code")
                        item.source = "fuzzy"
                        item.db_name = best.get("product_name_fr") or best.get("product_name")
                        if best.get("brands"):
                            item.brand = best.get("brands")
                        print(
                            f"  [FUZZY HIT] '{query_name}' (brand: '{query_brand}') "
                            f"-> '{item.db_name}' | score={score} | details={best.get('match_details')}",
                            flush=True
                        )
                else:
                    item.source = "fuzzy_low_score"
                    item.db_name = None
                    item.barcode = None
                    print(f"  [FUZZY MISS] '{query_name}' (brand: '{query_brand}') -> no match", flush=True)

        return {
            "items": items,
            "stats": {**state.get("stats", {}), "fuzzy_enrichment_duration": round(time.time() - t0, 2)},
        }
    except Exception as e:
        print(f"Fuzzy Enrichment Error: {e}", flush=True)
        return {"error": f"Fuzzy Enrichment Error: {e}"}


def get_plastic_info_node(state: GraphState) -> Dict[str, Any]:
    print("--- [NODE: GET PLASTIC INFO] ---", flush=True)
    t0 = time.time()
    try:
        items = state.get("items", [])
        for item in items:
            if item.barcode:
                info = dbtoplastic.get_plastic_info(item.barcode)
                if "error" not in info:
                    item.plastic_info = info
                    item.db_name = info.get("product_name") or item.db_name

        return {
            "items": items,
            "stats": {**state.get("stats", {}), "get_plastic_info_duration": round(time.time() - t0, 2)},
        }
    except Exception as e:
        print(f"Get Plastic Info Error: {e}", flush=True)
        return {"error": f"Get Plastic Info Error: {e}"}


_classification_model_payload = None
_regression_model_payload = None

def barcode_to_plastic_node(state: GraphState) -> Dict[str, Any]:
    """Predicts plastic weight: CUDA uses Qwen3-Embedding + XGB joblib; CPU keeps Mongo + sklearn path."""
    print("--- [NODE: BARCODE TO PLASTIC] ---", flush=True)
    t0 = time.time()
    items = state.get("items", [])
    chain = state.get("chain")

    stats_extra: Dict[str, Any] = {}

    if torch.cuda.is_available():
        stats_extra["plastic_prediction_backend"] = "qwen_embedding_xgb"
        import plastic_qwen_embed

        try:
            gpu_residency.prepare_for_plastic()
            plastic_qwen_embed.predict_plastic_weights_qwen(items, chain)
        except Exception as e:
            print(f"Qwen plastic prediction error: {e}", flush=True)
        finally:
            if not gpu_residency.warm_idle_enabled():
                try:
                    plastic_qwen_embed.release_embedding_if_configured_after_plastic()
                except Exception as e:
                    print(f"Warning: release_embedding_if_configured_after_plastic: {e}", flush=True)
                try:
                    gc.collect()
                    torch.cuda.empty_cache()
                except Exception:
                    pass
                pipelinellm.schedule_warm_llm()
    else:
        stats_extra["plastic_prediction_backend"] = "mongo_sklearn"
        global _classification_model_payload
        global _regression_model_payload

        import glob
        import joblib

        if _classification_model_payload is None or _regression_model_payload is None:
            PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
            models_dir = os.path.join(PROJECT_ROOT, "experiments", "plastic_predictions", "saved_models")

            if _classification_model_payload is None:
                files_clf = glob.glob(os.path.join(models_dir, "best_model_is_plastic_*.joblib"))
                if files_clf:
                    latest_clf = max(files_clf, key=os.path.getctime)
                    print(f"Loading classification model: {os.path.basename(latest_clf)}", flush=True)
                    _classification_model_payload = joblib.load(latest_clf)
                else:
                    print("No classification model found in saved_models directory.", flush=True)

            if _regression_model_payload is None:
                files_reg = glob.glob(os.path.join(models_dir, "best_model_plastic_weight_g_*.joblib"))
                if files_reg:
                    latest_reg = max(files_reg, key=os.path.getctime)
                    print(f"Loading regression model: {os.path.basename(latest_reg)}", flush=True)
                    _regression_model_payload = joblib.load(latest_reg)
                else:
                    print("No regression model found in saved_models directory.", flush=True)

        if _classification_model_payload or _regression_model_payload:
            from predict_plastic import predict_is_plastic, predict_plastic_weight

            for item in items:
                if item.barcode:
                    is_plastic_pred = False

                    if _classification_model_payload:
                        try:
                            is_plastic_pred = predict_is_plastic(_classification_model_payload, item.barcode)
                        except Exception as e:
                            print(f"Error predicting is_plastic for {item.barcode}: {e}", flush=True)

                    if not _classification_model_payload and item.plastic_info:
                        is_plastic_pred = item.plastic_info.get("has_plastic", False)

                    if is_plastic_pred and _regression_model_payload:
                        try:
                            weight = predict_plastic_weight(_regression_model_payload, item.barcode)
                            if weight is not None and weight > 0:
                                item.estimated_plastic_weight = weight
                        except Exception as e:
                            print(f"Error predicting plastic weight for {item.barcode}: {e}", flush=True)

    return {
        "items": items,
        "stats": {
            **state.get("stats", {}),
            **stats_extra,
            "barcode_to_plastic_duration": round(time.time() - t0, 2),
        },
    }


# ---------------------------------------------------------------------------
# 4. Flow logic
# ---------------------------------------------------------------------------
def route_after_node(state: GraphState):
    """Generic error checker for conditional edges."""
    return "error" if _has_error(state) else "ok"

def check_needed_fuzzy(state: GraphState):
    if _has_error(state):
        return "error"
    items = state.get("items", [])
    if not items:
        return "fuzzy"
    all_found = all(item.barcode is not None for item in items)
    return "plastic" if all_found else "fuzzy"


# ---------------------------------------------------------------------------
# 5. Graph construction
# ---------------------------------------------------------------------------
workflow = StateGraph(GraphState)

workflow.add_node("ocr",              ocr_node)
workflow.add_node("clean",            clean_ocr_node)
workflow.add_node("extract",          extraction_node)
workflow.add_node("clean_post_llm",   clean_post_llm_node)
workflow.add_node("mapping_lookup",   mapping_lookup_node)
workflow.add_node("brand_detection",  brand_detection_node)
workflow.add_node("fuzzy_enrich",     fuzzy_enrichment_node)
workflow.add_node("get_plastic_info", get_plastic_info_node)
workflow.add_node("barcode_to_plastic", barcode_to_plastic_node)

workflow.set_entry_point("ocr")

workflow.add_conditional_edges("ocr",     route_after_node, {"ok": "clean",          "error": END})
workflow.add_conditional_edges("clean",   route_after_node, {"ok": "extract",        "error": END})
workflow.add_conditional_edges("extract", route_after_node, {"ok": "clean_post_llm", "error": END})

# After cleaning: look up mapping FIRST (uses clean normalized_name), then detect brands
workflow.add_conditional_edges("clean_post_llm", route_after_node, {"ok": "mapping_lookup", "error": END})
workflow.add_conditional_edges("mapping_lookup", route_after_node, {"ok": "brand_detection", "error": END})

workflow.add_conditional_edges(
    "brand_detection",
    check_needed_fuzzy,
    {"fuzzy": "fuzzy_enrich", "plastic": "get_plastic_info", "error": END},
)

workflow.add_conditional_edges("fuzzy_enrich", route_after_node, {"ok": "get_plastic_info", "error": END})
workflow.add_conditional_edges("get_plastic_info", route_after_node, {"ok": "barcode_to_plastic", "error": END})
workflow.add_conditional_edges("barcode_to_plastic", route_after_node, {"ok": END, "error": END})



app_graph = workflow.compile()


def export_pipeline_graph_png(output_path: str | None = None) -> str:
    """Write a PNG of the LangGraph workflow (Mermaid render via langchain_core).

    Default path is ``receipt_pipeline_graph.png`` next to this module.
    Requires network access unless you switch draw_method to Pyppeteer locally.
    """
    path = output_path or os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "receipt_pipeline_graph.png",
    )
    app_graph.get_graph().draw_mermaid_png(
        output_file_path=path,
        max_retries=3,
        retry_delay=1.0,
    )
    return path


# ---------------------------------------------------------------------------
# 6. Public runner (used by tests / CLI)
# ---------------------------------------------------------------------------
def run_receipt_pipeline(file_path: str, use_llm: bool = True):
    initial_state = {
        "path": file_path,
        "ocr_text": None,
        "chain": None,
        "items": [],
        "stats": {"start_time": time.time()},
        "error": None,
        "use_llm": use_llm,
    }
    try:
        return app_graph.invoke(initial_state)
    finally:
        gpu_residency.restore_idle_after_pipeline()


if __name__ == "__main__":
    print("Graph Ready.")
    try:
        out = export_pipeline_graph_png()
        print(f"Pipeline graph PNG written to: {out}", flush=True)
    except Exception as e:
        print(f"Could not export graph PNG (network or deps): {e}", flush=True)

