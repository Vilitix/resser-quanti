#!/usr/bin/env python3
"""Train and compare baseline vs Gemma-structured-augmented regressors.

Gemma is used as a visual descriptor only (6-line structured output), not as a
direct plastic-weight estimator.

Baseline: DB features only.
Augmented: DB features + structured Gemma descriptor features.

Usage:
    python experiments/plastic_predictions/train_regression_cleaned_compare.py
    python experiments/plastic_predictions/train_regression_cleaned_compare.py \
        --mongo-uri mongodb://localhost:27017/ \
        --max-docs 2000 \
        --gemma-checkpoint cleandataset/data/gemma_plastic_reasoning_checkpoint.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import pymongo
from scipy.sparse import csr_matrix, hstack
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

from load_dataset import (
    MONGO_URI,
    NUMERIC_COLS,
    _calculate_product_plastic,
    extract_features,
    get_preprocessor,
)

SCRIPT_PATH = Path(__file__).resolve()
PROJECT_ROOT = SCRIPT_PATH.parents[2]

DB_NAME = "off"
COLLECTION_CLEANED = "packagings_with_weights_cleaned"
DEFAULT_REASONING_CHECKPOINT = str(PROJECT_ROOT / "cleandataset/data/gemma_plastic_reasoning_checkpoint.json")
DEFAULT_STRUCTURED_CHECKPOINT = str(PROJECT_ROOT / "cleandataset/data/gemma_cleaned_checkpoint.json")
SAVED_MODELS_DIR = Path(__file__).resolve().parent / "saved_models"


def resolve_project_path(path_like: str) -> Path:
    """Resolve a path relative to repository root when not absolute."""
    p = Path(path_like).expanduser()
    if p.is_absolute():
        return p
    return PROJECT_ROOT / p


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare baseline vs structured-Gemma augmented regressors on cleaned data.")
    parser.add_argument("--mongo-uri", default=MONGO_URI, help="MongoDB URI")
    parser.add_argument("--max-docs", type=int, default=None, help="Optional cap on number of cleaned docs")
    parser.add_argument("--gemma-reasoning-checkpoint", default=DEFAULT_REASONING_CHECKPOINT, help="Gemma reasoning checkpoint path")
    parser.add_argument("--gemma-structured-checkpoint", default=DEFAULT_STRUCTURED_CHECKPOINT, help="Gemma structured 6-line checkpoint path")
    parser.add_argument("--print-gemma-example", action="store_true", help="Print one Gemma example in raw chars + parsed features")
    parser.add_argument("--example-barcode", default="", help="Optional barcode to select a specific example")
    parser.add_argument("--example-only", action="store_true", help="Print example and exit without training")
    parser.add_argument("--test-size", type=float, default=0.2, help="Test split ratio")
    parser.add_argument("--random-state", type=int, default=42, help="Random seed")
    parser.add_argument("--output-report", default=str(PROJECT_ROOT / "experiments/plastic_predictions/test_results/cleaned_compare_report.json"), help="JSON report path")
    return parser.parse_args()


def load_cleaned_docs(mongo_uri: str, max_docs: int | None) -> list[dict[str, Any]]:
    client = pymongo.MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    col = client[DB_NAME][COLLECTION_CLEANED]
    projection = {
        "_id": 1,
        "barcode": 1,
        "code": 1,
        "product_name_fr": 1,
        "product_name": 1,
        "brands": 1,
        "quantity": 1,
        "packagings": 1,
        "packaging_materials_tags": 1,
        "categories": 1,
        "categories_tags": 1,
        "_keywords": 1,
        "ecoscore_tags": 1,
        "additives_n": 1,
    }
    cursor = col.find({}, projection)
    if max_docs:
        cursor = cursor.limit(max_docs)
    return list(cursor)


def load_gemma_checkpoint(path: str) -> dict[str, Any]:
    p = resolve_project_path(path)
    if not p.exists():
        return {"results": []}
    with p.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        return {"results": []}
    payload.setdefault("results", [])
    return payload


def build_gemma_index(results: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    for row in results:
        if not isinstance(row, dict):
            continue
        item_id = str(row.get("item_id") or "").strip()
        barcode = str(row.get("barcode") or "").strip()
        if item_id:
            index[f"id:{item_id}"] = row
        if barcode:
            index[f"barcode:{barcode}"] = row
    return index


def _extract_total_triplet(text: str) -> tuple[float, float, float]:
    if not text:
        return 0.0, 0.0, 0.0

    patterns = [
        r"4\)[^\n]*?total[^\n]*?(\d+(?:\.\d+)?)\s*(?:g|grams)?\s*/\s*(\d+(?:\.\d+)?)\s*(?:g|grams)?\s*/\s*(\d+(?:\.\d+)?)",
        r"total[^\n]*?(\d+(?:\.\d+)?)\s*(?:g|grams)?\s*/\s*(\d+(?:\.\d+)?)\s*(?:g|grams)?\s*/\s*(\d+(?:\.\d+)?)",
        r"(\d+(?:\.\d+)?)\s*(?:g|grams)?\s*/\s*(\d+(?:\.\d+)?)\s*(?:g|grams)?\s*/\s*(\d+(?:\.\d+)?)",
    ]

    lower = text.lower()
    for pattern in patterns:
        match = re.search(pattern, lower, flags=re.IGNORECASE)
        if match:
            a, b, c = float(match.group(1)), float(match.group(2)), float(match.group(3))
            return a, b, c

    return 0.0, 0.0, 0.0


def _extract_confidence(text: str) -> float:
    if not text:
        return 0.0
    match = re.search(r"confidence\s*[:\-]?\s*(\d+(?:\.\d+)?)", text, flags=re.IGNORECASE)
    return float(match.group(1)) if match else 0.0


def _extract_part_count(text: str) -> float:
    if not text:
        return 0.0
    part_lines = 0
    capture = False
    for line in text.splitlines():
        lower = line.strip().lower()
        if lower.startswith("1)") and "visible packaging components" in lower:
            capture = True
            continue
        if capture and re.match(r"^\d\)", lower):
            break
        if capture and lower:
            if lower.startswith(("-", "*")) or re.match(r"^\d+\.", lower):
                part_lines += 1
            elif len(lower) > 4:
                part_lines += 1
    return float(max(1, part_lines)) if capture else 0.0


def _extract_quantity_g(text: str) -> float:
    if not text:
        return 0.0
    match = re.search(r"(\d+(?:\.\d+)?)\s*(?:g|gram|grams)\b", text, flags=re.IGNORECASE)
    return float(match.group(1)) if match else 0.0


def _line_value(output: str, key: str) -> str:
    if not output:
        return ""
    pattern = rf"^\s*{re.escape(key)}\s*:\s*(.+)$"
    for line in output.splitlines():
        m = re.match(pattern, line.strip(), flags=re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return ""


def _score_plastic_likelihood(text: str) -> float:
    if not text:
        return 0.0
    lower = text.lower()
    score = 0.0
    score += 1.0 * len(re.findall(r"\bhigh\b", lower))
    score += 0.5 * len(re.findall(r"\bmedium\b", lower))
    score += 0.2 * len(re.findall(r"\blow\b", lower))
    score += 0.8 * len(re.findall(r"\bplastic\b", lower))
    return score


def _contains_any(text: str, tokens: list[str]) -> bool:
    lower = text.lower()
    for token in tokens:
        token_lower = token.lower()
        # Use strict word boundaries for simple tokens to avoid substring leaks.
        if re.fullmatch(r"[a-z0-9_]+", token_lower):
            if re.search(rf"\b{re.escape(token_lower)}\b", lower):
                return True
        elif token_lower in lower:
            return True
    return False


def _split_csv_tokens(text: str) -> list[str]:
    if not text:
        return []
    return [p.strip().lower() for p in re.split(r",|;", text) if p.strip()]


def _parse_part_likelihoods(package_parts: str, plastic_line: str) -> dict[str, str]:
    known_parts = {
        "tray", "lid", "film", "bag", "bottle", "cap", "cup", "wrap", "box", "carton", "container", "jar", "can", "sleeve", "clamshell", "pouch", "sachet"
    }
    allowed_levels = {"high", "medium", "low", "unknown"}

    out: dict[str, str] = {}
    for token in _split_csv_tokens(plastic_line):
        if "=" not in token:
            continue
        part, level = [x.strip() for x in token.split("=", 1)]
        if part in known_parts and level in allowed_levels:
            out[part] = level

    # Backfill explicit parts if only package_parts was provided.
    for part in _split_csv_tokens(package_parts):
        if part in known_parts and part not in out:
            out[part] = "unknown"

    return out


def _extract_notes_tag(notes: str, tag: str, default: str = "unknown") -> str:
    if not notes:
        return default
    m = re.search(rf"\b{re.escape(tag)}\s*=\s*([^;\n]+)", notes, flags=re.IGNORECASE)
    return m.group(1).strip().lower() if m else default


def _extract_quantity_ml(text: str) -> float:
    if not text:
        return 0.0
    match = re.search(r"(\d+(?:\.\d+)?)\s*(?:ml|milliliters?)\b", text, flags=re.IGNORECASE)
    if match:
        return float(match.group(1))
    match = re.search(r"(\d+(?:\.\d+)?)\s*(?:l|liters?)\b", text, flags=re.IGNORECASE)
    if match:
        return float(match.group(1)) * 1000.0
    return 0.0


def _extract_piece_count(text: str) -> float:
    if not text:
        return 0.0
    patterns = [
        r"\bx\s*(\d+)\b",
        r"\b(\d+)\s*(?:pieces?|pi[eè]ces?|tranches?|units?)\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return float(match.group(1))
    return 0.0


def _size_class(quantity_g: float, quantity_ml: float, piece_count: float) -> tuple[float, float, float]:
    proxy = max(quantity_g, quantity_ml)
    if proxy <= 0 and piece_count > 0:
        proxy = piece_count * 30.0

    if proxy <= 0:
        return 0.0, 0.0, 0.0
    if proxy < 250:
        return 1.0, 0.0, 0.0
    if proxy < 800:
        return 0.0, 1.0, 0.0
    return 0.0, 0.0, 1.0


def _part_plastic_prob(part_present: float, part_name: str, all_text: str, plastic_line: str) -> float:
    if part_present < 0.5:
        return 0.0

    lower_line = plastic_line.lower()
    lower_all = all_text.lower()

    if part_name in lower_line and "high" in lower_line:
        return 0.9
    if part_name in lower_line and "medium" in lower_line:
        return 0.6
    if part_name in lower_line and "low" in lower_line:
        return 0.2
    if _contains_any(lower_all, ["plastic", "pet", "pp", "polyethylene", "polypropylene"]):
        return 0.75
    if _contains_any(lower_all, ["cardboard", "paperboard", "paper"]):
        return 0.25
    return 0.5


def _level_to_prob(level: str) -> float:
    mapping = {
        "high": 0.9,
        "medium": 0.6,
        "low": 0.2,
        "unknown": 0.5,
    }
    return mapping.get(level.lower(), 0.5)


def structured_features_for_doc(doc: dict[str, Any], gemma_index: dict[str, dict[str, Any]]) -> list[float]:
    doc_id = str(doc.get("_id"))
    barcode = str(doc.get("barcode") or doc.get("code") or "").strip()
    gemma = gemma_index.get(f"id:{doc_id}") or gemma_index.get(f"barcode:{barcode}") or {}

    output = str(gemma.get("output") or "")
    raw = str(gemma.get("raw_output") or "")
    merged = output if output else raw

    package_parts = _line_value(output, "package_parts")
    material_hints = _line_value(output, "visible_material_hints")
    quantity_text = _line_value(output, "visible_size_or_quantity_text")
    plastic_line = _line_value(output, "plastic_likelihood_by_part")
    notes = _line_value(output, "notes_for_weight_estimation")

    object_text = _line_value(output, "object")
    name_text = str(doc.get("name_text") or doc.get("product_name") or doc.get("product_name_fr") or "")
    category_text = str(doc.get("categories_text") or doc.get("categories") or "")
    keyword_text = str(doc.get("keywords_text") or doc.get("_keywords") or "")

    combined_text = " ".join(
        [object_text, package_parts, material_hints, quantity_text, plastic_line, notes, name_text, category_text, keyword_text]
    ).lower()

    part_likelihoods = _parse_part_likelihoods(package_parts=package_parts, plastic_line=plastic_line)

    if package_parts:
        part_count = float(len([p for p in re.split(r",| and | et ", package_parts) if p.strip()]))
    else:
        part_count = 0.0

    quantity_g = _extract_quantity_g(quantity_text)
    quantity_ml = _extract_quantity_ml(quantity_text)
    piece_count = _extract_piece_count(quantity_text)
    unknown_count = sum(1 for field in [package_parts, material_hints, quantity_text, plastic_line, notes] if "unknown" in field.lower())
    has_plastic_token = 1.0 if re.search(r"\bplastic|pet|pp|poly\w*\b", f"{package_parts} {material_hints}", flags=re.IGNORECASE) else 0.0
    plastic_score = _score_plastic_likelihood(plastic_line)

    tray_present = 1.0 if ("tray" in part_likelihoods or "clamshell" in part_likelihoods or _contains_any(combined_text, ["tray", "clamshell"])) else 0.0
    lid_present = 1.0 if ("lid" in part_likelihoods or _contains_any(combined_text, ["lid", "seal"])) else 0.0
    film_present = 1.0 if ("film" in part_likelihoods or _contains_any(combined_text, ["film", "wrap", "sealing film"])) else 0.0
    bag_present = 1.0 if ("bag" in part_likelihoods or "pouch" in part_likelihoods or "sachet" in part_likelihoods or _contains_any(combined_text, ["bag", "pouch", "sachet"])) else 0.0
    bottle_present = 1.0 if ("bottle" in part_likelihoods or _contains_any(combined_text, ["bottle"])) else 0.0
    cap_present = 1.0 if ("cap" in part_likelihoods or _contains_any(combined_text, ["cap", "closure", "screw cap"])) else 0.0
    cup_tumbler_present = 1.0 if ("cup" in part_likelihoods or _contains_any(combined_text, ["cup", "tumbler", "pot"])) else 0.0
    wrap_present = 1.0 if ("wrap" in part_likelihoods or _contains_any(combined_text, ["wrap", "wrapping", "wrapper"])) else 0.0

    tray_plastic_prob = _level_to_prob(part_likelihoods.get("tray", part_likelihoods.get("clamshell", "unknown"))) if tray_present > 0 else _part_plastic_prob(tray_present, "tray", combined_text, plastic_line)
    lid_plastic_prob = _level_to_prob(part_likelihoods.get("lid", "unknown")) if lid_present > 0 else _part_plastic_prob(lid_present, "lid", combined_text, plastic_line)
    film_plastic_prob = _level_to_prob(part_likelihoods.get("film", part_likelihoods.get("wrap", "unknown"))) if film_present > 0 else _part_plastic_prob(film_present, "film", combined_text, plastic_line)
    bag_plastic_prob = _level_to_prob(part_likelihoods.get("bag", part_likelihoods.get("pouch", part_likelihoods.get("sachet", "unknown")))) if bag_present > 0 else _part_plastic_prob(bag_present, "bag", combined_text, plastic_line)
    bottle_plastic_prob = _level_to_prob(part_likelihoods.get("bottle", "unknown")) if bottle_present > 0 else _part_plastic_prob(bottle_present, "bottle", combined_text, plastic_line)
    cap_plastic_prob = _level_to_prob(part_likelihoods.get("cap", "unknown")) if cap_present > 0 else _part_plastic_prob(cap_present, "cap", combined_text, plastic_line)
    cup_plastic_prob = _level_to_prob(part_likelihoods.get("cup", "unknown")) if cup_tumbler_present > 0 else _part_plastic_prob(cup_tumbler_present, "cup", combined_text, plastic_line)

    cardboard_indicator = 1.0 if _contains_any(combined_text, ["cardboard", "paperboard", "box", "carton", "sleeve", "paper"]) else 0.0
    glass_indicator = 1.0 if _contains_any(combined_text, ["glass"]) else 0.0
    metal_indicator = 1.0 if _contains_any(combined_text, ["metal", "tin", "steel", "foil", "aluminium"]) else 0.0

    thin_film_indicator = 1.0 if _contains_any(combined_text, ["film", "wrap", "laminate", "sachet", "pouch"]) else 0.0
    multilayer_laminate_indicator = 1.0 if _contains_any(combined_text, ["laminate", "foil-lined", "metallized", "multilayer"]) else 0.0
    rigid_container_indicator = 1.0 if _contains_any(combined_text, ["tray", "clamshell", "container", "bottle", "jar", "cup"]) else 0.0
    clear_plastic_indicator = 1.0 if _contains_any(combined_text, ["clear plastic", "transparent plastic", "clear film"]) else 0.0
    dark_plastic_indicator = 1.0 if _contains_any(combined_text, ["black plastic", "dark plastic", "opaque plastic"]) else 0.0

    notes_category = _extract_notes_tag(notes, "category", default="unknown")
    is_frozen_item = 1.0 if (notes_category == "frozen" or _contains_any(combined_text, ["frozen", "surgel", "icy", "ice", "frais surgel", "congel"])) else 0.0
    is_snack_item = 1.0 if (notes_category == "snack" or _contains_any(combined_text, ["snack", "chips", "cookie", "biscuit", "bar", "nuts", "cacahu", "cranberr"])) else 0.0
    is_fresh_produce_item = 1.0 if (notes_category == "fresh_produce" or _contains_any(combined_text, ["fresh", "salad", "lettuce", "tomat", "fruit", "vegetable", "mache", "produce"])) else 0.0
    is_ready_meal_item = 1.0 if (notes_category == "ready_meal" or _contains_any(combined_text, ["ready", "meal", "pizza", "ravioli", "poele", "nems", "prepared", "fish sticks"])) else 0.0
    is_beverage_item = 1.0 if (notes_category == "beverage" or _contains_any(combined_text, ["beverage", "juice", "jus", "milk", "lait", "sauce bottle", "drink", "bottle"])) else 0.0

    prior_inner_film = max(
        0.6 * is_frozen_item,
        0.55 * is_snack_item,
        0.35 * is_ready_meal_item,
        0.25 * is_fresh_produce_item,
    )
    prior_tray = max(
        0.65 * is_frozen_item,
        0.45 * is_ready_meal_item,
        0.35 * is_fresh_produce_item,
        0.15 * is_snack_item,
    )

    film_inside_cardboard_present = 1.0 if (film_present > 0 and cardboard_indicator > 0) else 0.0

    size_small, size_medium, size_large = _size_class(quantity_g=quantity_g, quantity_ml=quantity_ml, piece_count=piece_count)
    notes_fill = _extract_notes_tag(notes, "fill_level", default="unknown")
    fill_level_high = 1.0 if (notes_fill == "high" or _contains_any(notes.lower(), ["fill", "full", "dominated", "large volume"])) else 0.0

    output_chars = float(len(output))
    raw_chars = float(len(raw))
    gemma_ok = 1.0 if str(gemma.get("status") or "") == "ok" else 0.0

    return [
        gemma_ok,
        part_count,
        tray_present,
        tray_plastic_prob,
        lid_present,
        lid_plastic_prob,
        film_present,
        film_plastic_prob,
        bag_present,
        bag_plastic_prob,
        bottle_present,
        bottle_plastic_prob,
        cap_present,
        cap_plastic_prob,
        cup_tumbler_present,
        cup_plastic_prob,
        wrap_present,
        film_inside_cardboard_present,
        is_frozen_item,
        is_snack_item,
        is_fresh_produce_item,
        is_ready_meal_item,
        is_beverage_item,
        prior_inner_film,
        prior_tray,
        clear_plastic_indicator,
        dark_plastic_indicator,
        thin_film_indicator,
        multilayer_laminate_indicator,
        rigid_container_indicator,
        glass_indicator,
        metal_indicator,
        cardboard_indicator,
        quantity_g,
        quantity_ml,
        piece_count,
        plastic_score,
        has_plastic_token,
        float(unknown_count),
        size_small,
        size_medium,
        size_large,
        fill_level_high,
        output_chars,
        raw_chars,
        float(len(merged)),
    ]


def gemma_features_for_doc(doc: dict[str, Any], gemma_index: dict[str, dict[str, Any]]) -> list[float]:
    doc_id = str(doc.get("_id"))
    barcode = str(doc.get("barcode") or doc.get("code") or "").strip()
    gemma = gemma_index.get(f"id:{doc_id}") or gemma_index.get(f"barcode:{barcode}") or {}

    raw = str(gemma.get("raw_output") or "")
    total_min, total_likely, total_max = _extract_total_triplet(raw)
    confidence = _extract_confidence(raw)
    part_count = _extract_part_count(raw)

    prompt_tokens = float(gemma.get("prompt_tokens") or 0)
    completion_tokens = float(gemma.get("completion_tokens") or 0)
    output_chars = float(len(raw))
    has_end_marker = 1.0 if "END OF ESTIMATE" in raw else 0.0
    truncated = 1.0 if gemma.get("truncated") else 0.0
    gemma_ok = 1.0 if str(gemma.get("status") or "") == "ok" else 0.0

    return [
        gemma_ok,
        total_min,
        total_likely,
        total_max,
        max(total_max - total_min, 0.0),
        confidence,
        part_count,
        prompt_tokens,
        completion_tokens,
        output_chars,
        has_end_marker,
        truncated,
    ]


GEMMA_FEATURE_NAMES = [
    "gemma_ok",
    "gemma_total_min_g",
    "gemma_total_likely_g",
    "gemma_total_max_g",
    "gemma_total_range_g",
    "gemma_confidence",
    "gemma_part_count",
    "gemma_prompt_tokens",
    "gemma_completion_tokens",
    "gemma_output_chars",
    "gemma_has_end_marker",
    "gemma_truncated",
]

GEMMA_STRUCTURED_FEATURE_NAMES = [
    "gemma_struct_ok",
    "gemma_struct_part_count",
    "gemma_struct_tray_present",
    "gemma_struct_tray_plastic_prob",
    "gemma_struct_lid_present",
    "gemma_struct_lid_plastic_prob",
    "gemma_struct_film_present",
    "gemma_struct_film_plastic_prob",
    "gemma_struct_bag_present",
    "gemma_struct_bag_plastic_prob",
    "gemma_struct_bottle_present",
    "gemma_struct_bottle_plastic_prob",
    "gemma_struct_cap_present",
    "gemma_struct_cap_plastic_prob",
    "gemma_struct_cup_tumbler_present",
    "gemma_struct_cup_plastic_prob",
    "gemma_struct_wrap_present",
    "gemma_struct_film_inside_cardboard_present",
    "gemma_struct_is_frozen_item",
    "gemma_struct_is_snack_item",
    "gemma_struct_is_fresh_produce_item",
    "gemma_struct_is_ready_meal_item",
    "gemma_struct_is_beverage_item",
    "gemma_struct_prior_inner_film_likelihood",
    "gemma_struct_prior_tray_likelihood",
    "gemma_struct_clear_plastic_indicator",
    "gemma_struct_dark_plastic_indicator",
    "gemma_struct_thin_film_indicator",
    "gemma_struct_multilayer_laminate_indicator",
    "gemma_struct_rigid_container_indicator",
    "gemma_struct_glass_indicator",
    "gemma_struct_metal_indicator",
    "gemma_struct_cardboard_indicator",
    "gemma_struct_quantity_g",
    "gemma_struct_quantity_ml",
    "gemma_struct_piece_count",
    "gemma_struct_plastic_score",
    "gemma_struct_has_plastic_token",
    "gemma_struct_unknown_count",
    "gemma_struct_size_small",
    "gemma_struct_size_medium",
    "gemma_struct_size_large",
    "gemma_struct_fill_level_high",
    "gemma_struct_output_chars",
    "gemma_struct_raw_chars",
    "gemma_struct_merged_chars",
]


def metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "r2": float(r2_score(y_true, y_pred)),
    }


def print_gemma_example(
    df_feat: pd.DataFrame,
    structured_index: dict[str, dict[str, Any]],
    example_barcode: str,
) -> bool:
    if df_feat.empty:
        print("[gemma-example] No rows available")
        return False

    chosen_row = None
    if example_barcode:
        for _, row in df_feat.iterrows():
            bc = str(row.get("barcode") or row.get("code") or "").strip()
            if bc == example_barcode:
                chosen_row = row
                break

    if chosen_row is None:
        chosen_row = df_feat.iloc[0]

    doc = chosen_row.to_dict()
    doc_id = str(doc.get("_id") or "")
    barcode = str(doc.get("barcode") or doc.get("code") or "").strip()
    name = str(doc.get("product_name_fr") or doc.get("product_name") or "Unknown")

    structured_row = structured_index.get(f"id:{doc_id}") or structured_index.get(f"barcode:{barcode}") or {}

    structured_output = str(structured_row.get("output") or "")
    structured_raw = str(structured_row.get("raw_output") or "")
    structured_features = structured_features_for_doc(doc, structured_index)

    print("\n=== GEMMA EXAMPLE (CHAR-LEVEL, PRE-TOKENIZATION) ===")
    print(f"item_id={doc_id}")
    print(f"barcode={barcode}")
    print(f"product_name={name}")

    print("\n[structured_output]")
    print(f"chars={len(structured_output)}")
    print(structured_output if structured_output else "<empty>")

    print("\n[structured_raw_output]")
    print(f"chars={len(structured_raw)}")
    print(structured_raw if structured_raw else "<empty>")

    print("\n[structured_feature_vector]")
    for k, v in zip(GEMMA_STRUCTURED_FEATURE_NAMES, structured_features):
        print(f"{k}={v}")

    print("=== END GEMMA EXAMPLE ===\n")
    return True


def main() -> int:
    args = parse_args()

    # Normalize user-provided relative paths to repository root.
    args.gemma_reasoning_checkpoint = str(resolve_project_path(args.gemma_reasoning_checkpoint))
    args.gemma_structured_checkpoint = str(resolve_project_path(args.gemma_structured_checkpoint))
    args.output_report = str(resolve_project_path(args.output_report))

    docs = load_cleaned_docs(args.mongo_uri, args.max_docs)
    if not docs:
        print("No cleaned documents found.")
        return 1

    df = pd.DataFrame(docs)
    targets = df.apply(_calculate_product_plastic, axis=1, result_type="expand")
    df["is_plastic"] = targets[0]
    df["plastic_weight_g"] = targets[1]

    # Regression target quality filter: keep rows with measurable plastic weight.
    df = df[df["plastic_weight_g"] > 0].copy()
    if df.empty:
        print("No rows with plastic_weight_g > 0 found in cleaned collection.")
        return 1

    p99 = np.percentile(df["plastic_weight_g"].values, 99)
    df = df[df["plastic_weight_g"] <= p99].copy()

    df_feat = extract_features(df.copy())
    # Defensive cleanup: engineered fields can still contain NaN/inf depending on source docs.
    for col in NUMERIC_COLS:
        df_feat[col] = pd.to_numeric(df_feat[col], errors="coerce")
    df_feat[NUMERIC_COLS] = df_feat[NUMERIC_COLS].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    df_feat["plastic_weight_g"] = pd.to_numeric(df_feat["plastic_weight_g"], errors="coerce")
    df_feat = df_feat[np.isfinite(df_feat["plastic_weight_g"])].copy()
    y = df_feat["plastic_weight_g"].values.astype(float)

    preprocessor = get_preprocessor()
    x_text = preprocessor.fit_transform(df_feat)
    x_num = csr_matrix(df_feat[NUMERIC_COLS].values.astype(float))
    x_baseline = hstack([x_text, x_num])

    checkpoint_structured = load_gemma_checkpoint(args.gemma_structured_checkpoint)
    structured_index = build_gemma_index(checkpoint_structured.get("results", []))
    structured_matrix = np.array([structured_features_for_doc(row, structured_index) for _, row in df_feat.iterrows()], dtype=float)
    x_structured = csr_matrix(structured_matrix)
    x_augmented_structured = hstack([x_baseline, x_structured])

    if args.print_gemma_example:
        found = print_gemma_example(
            df_feat=df_feat,
            structured_index=structured_index,
            example_barcode=args.example_barcode,
        )
        if args.example_only:
            return 0 if found else 1

    idx = np.arange(len(y))
    idx_train, idx_test = train_test_split(idx, test_size=args.test_size, random_state=args.random_state)

    x_b_train, x_b_test = x_baseline[idx_train], x_baseline[idx_test]
    x_a_train, x_a_test = x_augmented_structured[idx_train], x_augmented_structured[idx_test]
    y_train, y_test = y[idx_train], y[idx_test]

    baseline_model = RandomForestRegressor(n_estimators=250, n_jobs=-1, random_state=args.random_state)
    baseline_model.fit(x_b_train, y_train)
    baseline_pred = baseline_model.predict(x_b_test)

    augmented_model = RandomForestRegressor(n_estimators=250, n_jobs=-1, random_state=args.random_state)
    augmented_model.fit(x_a_train, y_train)
    augmented_pred = augmented_model.predict(x_a_test)

    baseline_metrics = metrics(y_test, baseline_pred)
    augmented_metrics = metrics(y_test, augmented_pred)

    print("\n=== Cleaned Dataset Regression Comparison ===")
    print(f"samples={len(y)} train={len(idx_train)} test={len(idx_test)}")
    print(f"baseline  rmse={baseline_metrics['rmse']:.3f} mae={baseline_metrics['mae']:.3f} r2={baseline_metrics['r2']:.4f}")
    print(f"aug_struct rmse={augmented_metrics['rmse']:.3f} mae={augmented_metrics['mae']:.3f} r2={augmented_metrics['r2']:.4f}")
    print(
        "delta(struct-baseline) rmse={:.3f} mae={:.3f} r2={:.4f}".format(
            augmented_metrics["rmse"] - baseline_metrics["rmse"],
            augmented_metrics["mae"] - baseline_metrics["mae"],
            augmented_metrics["r2"] - baseline_metrics["r2"],
        )
    )

    SAVED_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    baseline_path = SAVED_MODELS_DIR / f"cleaned_baseline_rf_{stamp}.joblib"
    augmented_path = SAVED_MODELS_DIR / f"cleaned_aug_structured_rf_{stamp}.joblib"

    joblib.dump(
        {
            "model": baseline_model,
            "preprocessor": preprocessor,
            "numeric_cols": NUMERIC_COLS,
            "target": "plastic_weight_g",
            "source_collection": COLLECTION_CLEANED,
            "metrics": baseline_metrics,
            "saved_at": datetime.now().isoformat(),
        },
        baseline_path,
    )

    joblib.dump(
        {
            "model": augmented_model,
            "preprocessor": preprocessor,
            "numeric_cols": NUMERIC_COLS,
            "gemma_structured_feature_names": GEMMA_STRUCTURED_FEATURE_NAMES,
            "target": "plastic_weight_g",
            "source_collection": COLLECTION_CLEANED,
            "gemma_structured_checkpoint": args.gemma_structured_checkpoint,
            "metrics": augmented_metrics,
            "saved_at": datetime.now().isoformat(),
        },
        augmented_path,
    )

    report = {
        "saved_at": datetime.now().isoformat(),
        "dataset": {
            "mongo_uri": args.mongo_uri,
            "collection": COLLECTION_CLEANED,
            "rows": int(len(y)),
            "train_rows": int(len(idx_train)),
            "test_rows": int(len(idx_test)),
            "gemma_structured_checkpoint": args.gemma_structured_checkpoint,
        },
        "baseline": {"model": str(baseline_path), "metrics": baseline_metrics},
        "augmented_structured": {"model": str(augmented_path), "metrics": augmented_metrics},
        "delta": {
            "structured_vs_baseline": {
                "rmse": augmented_metrics["rmse"] - baseline_metrics["rmse"],
                "mae": augmented_metrics["mae"] - baseline_metrics["mae"],
                "r2": augmented_metrics["r2"] - baseline_metrics["r2"],
            },
        },
        "gemma_structured_features": GEMMA_STRUCTURED_FEATURE_NAMES,
    }

    report_path = Path(args.output_report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)

    print(f"report={report_path}")
    print(f"baseline_model={baseline_path}")
    print(f"augmented_structured_model={augmented_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
