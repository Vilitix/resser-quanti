"""
load_dataset.py
===============
Load the `off.packagings_with_weights` MongoDB collection and convert it into
a scikit-learn-ready dataset (numpy arrays / pandas DataFrame).

Each document in `packagings_with_weights` represents one packaging component
that has been associated with a measured weight.  The goal is to predict
plastic-related properties (e.g. is it plastic? what is the plastic weight?)
from the available features.

Usage
-----
    from load_dataset import load_dataset

    X, y, df = load_dataset(
        target="is_plastic",      # or "plastic_weight_g"
        mongo_uri="mongodb://localhost:27017/",
    )

    # X  -> np.ndarray  (features, already encoded & imputed)
    # y  -> np.ndarray  (target vector)
    # df -> pd.DataFrame (raw / enriched data, useful for inspection)
"""

import os
import re
import warnings
from typing import Literal

import numpy as np
import pandas as pd
import pymongo
from scipy.sparse import hstack, issparse
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, MaxAbsScaler
from sklearn.impute import SimpleImputer
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.utils import resample

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DB_NAME = "off"
COLLECTION_NAME = "packagings_with_weights"

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")

# Plastic material indicators
PLASTIC_INDICATORS = [
    "plastic", "polyethylene", "polypropylene", "polystyrene",
    "pvc", "pet", "hdpe", "ldpe", "pe-hd", "pe-ld", "pp", "ps",
    "pete", "pa", "pve", "polycarbonate", "rpet"
]

# ---------------------------------------------------------------------------
# MongoDB helpers
# ---------------------------------------------------------------------------

def _get_collection(mongo_uri: str = MONGO_URI):
    """Return the collection handle."""
    client = pymongo.MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    db = client[DB_NAME]
    return db[COLLECTION_NAME]

# ---------------------------------------------------------------------------
# Feature engineering helpers
# ---------------------------------------------------------------------------

def _is_plastic(material: str) -> bool:
    if not isinstance(material, str): return False
    mat = material.lower()
    
    if not any(ind in mat for ind in PLASTIC_INDICATORS):
        return False
        
    # Exclusion for multi-material recycling instructions like "recycle-with-plastics-metal-and-bricks"
    if any(excl in mat for excl in ["bricks", "metal", "cardboard", "paper"]):
        # If it only matches "plastic" but also an exclusion, ignore it.
        # But if specifically matches something like "PET", it's still plastic.
        specific_plastics = [ind for ind in PLASTIC_INDICATORS if ind != "plastic"]
        if not any(sp in mat for sp in specific_plastics):
            return False
            
    return True

def _parse_weight(weight_value) -> float:
    """Coerce weight to float (grams)."""
    if weight_value is None: return 0.0
    if isinstance(weight_value, (int, float)): return float(weight_value)
    if isinstance(weight_value, str):
        m = re.match(r"([0-9]+\.?[0-9]*)\s*(g|kg|mg)?", weight_value.strip(), re.I)
        if m:
            val = float(m.group(1))
            unit = (m.group(2) or "g").lower()
            if unit == "kg": val *= 1000
            elif unit == "mg": val /= 1000
            return val
    return 0.0

def _calculate_product_plastic(product: dict) -> tuple[int, float]:
    """Calculate (has_plastic, total_weight) for a single product doc."""
    packagings = product.get("packagings", [])
    total_weight = 0.0
    has_plastic = 0
    
    for p in packagings:
        mat = p.get("material", "").lower()
        if _is_plastic(mat):
            has_plastic = 1
            w = p.get("weight_measured") or p.get("weight")
            # The target tracks the measured weight of plastic components.
            # Keep number_of_units as a separate feature rather than scaling the label.
            total_weight += _parse_weight(w)
            
    # Fallback if packagings array empty but materials tags say plastic
    if not has_plastic:
        tags = product.get("packaging_materials_tags")
        if isinstance(tags, list):
            if any(_is_plastic(t) for t in tags):
                has_plastic = 1
            
    return has_plastic, total_weight


def _safe_join_list(val, sep=" ") -> str:
    """Join a list of strings safely, or return '' for non-list values."""
    if isinstance(val, list):
        return sep.join(str(v) for v in val if v)
    return str(val) if val else ""


def _extract_packaging_shapes(packagings) -> str:
    """Extract all shape fields from the packagings array as text."""
    if not isinstance(packagings, list):
        return ""
    return " ".join(p.get("shape", "") for p in packagings if isinstance(p, dict))


def _extract_packaging_materials(packagings) -> str:
    """Extract all material fields from the packagings array as text."""
    if not isinstance(packagings, list):
        return ""
    return " ".join(p.get("material", "") for p in packagings if isinstance(p, dict))


def _count_packagings(packagings) -> int:
    if not isinstance(packagings, list):
        return 0
    return len(packagings)


def _total_units(packagings) -> float:
    if not isinstance(packagings, list):
        return 0.0
    total = 0.0
    for p in packagings:
        if isinstance(p, dict):
            try:
                total += float(p.get("number_of_units", 1))
            except (ValueError, TypeError):
                total += 1.0
    return total


# ---------------------------------------------------------------------------
# Core loader
# ---------------------------------------------------------------------------

def extract_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Exract features from raw product documents in a DataFrame.
    This preserves the logic used during training so it can be reused for inference.
    """
    # 1. Engineer targets (if they don't exist yet, e.g. during inference)
    if "is_plastic" not in df.columns:
        targets = df.apply(_calculate_product_plastic, axis=1, result_type="expand")
        df["is_plastic"] = targets[0]
        df["plastic_weight_g"] = targets[1]

    # ------------------------------------------------------------------
    # 2. Prepare text features
    # ------------------------------------------------------------------
    def _get_text(col_name):
        if col_name in df.columns:
            return df[col_name].fillna("")
        return pd.Series([""] * len(df))

    # Product name
    df["name_text"] = df.get(
        "product_name_fr",
        df.get("product_name", pd.Series([""] * len(df)))
    ).fillna("")
    
    # Brand
    df["brand_text"] = _get_text("brands").replace("", "inconnu")
    
    # Categories (e.g. "Sauces chili")
    df["categories_text"] = _get_text("categories")

    # Keywords (list → joined string, e.g. ["tabasco", "sauce"] → "tabasco sauce")
    keywords_col = "_keywords" if "_keywords" in df.columns else "keywords"
    df["keywords_text"] = df.get(keywords_col, pd.Series([[]] * len(df))).apply(
        lambda v: _safe_join_list(v)
    )
    
    # Ecoscore tags
    df["ecoscore_text"] = df.get("ecoscore_tags", pd.Series([[]] * len(df))).apply(
        lambda v: _safe_join_list(v)
    )

    # Packaging shapes & materials as text  (important for weight regression)
    packagings_col = df.get("packagings", pd.Series([[]] * len(df)))
    df["shapes_text"]    = packagings_col.apply(_extract_packaging_shapes)
    df["materials_text"] = packagings_col.apply(_extract_packaging_materials)

    # ------------------------------------------------------------------
    # 3. Prepare numeric features
    # ------------------------------------------------------------------
    df["additives_n"] = pd.to_numeric(_get_text("additives_n"), errors="coerce").fillna(0)

    # Number of packaging components
    df["n_packagings"] = packagings_col.apply(_count_packagings)

    # Total number of units across all packaging components
    df["total_units"] = packagings_col.apply(_total_units)

    # Product quantity parsed to grams  (e.g. "500 g" → 500, "1 kg" → 1000)
    df["quantity_g"] = df.get("quantity", pd.Series([""] * len(df))).apply(_parse_weight)

    return df

def get_preprocessor():
    """Return a fresh ColumnTransformer preprocessor."""
    return ColumnTransformer([
        # Text features via TF-IDF
        ("name_tfidf",      TfidfVectorizer(ngram_range=(1, 2), max_features=2000), "name_text"),
        ("brand_tfidf",     TfidfVectorizer(ngram_range=(1, 1), max_features=500),  "brand_text"),
        ("cat_tfidf",       TfidfVectorizer(ngram_range=(1, 2), max_features=1000), "categories_text"),
        ("kw_tfidf",        TfidfVectorizer(ngram_range=(1, 1), max_features=500),  "keywords_text"),
        ("eco_tfidf",       TfidfVectorizer(ngram_range=(1, 1), max_features=50),   "ecoscore_text"),
        # Upgraded: shapes and materials use bigrams to capture patterns like "PET bottle", "plastic film"
        ("shapes_tfidf",    TfidfVectorizer(ngram_range=(1, 2), max_features=400),  "shapes_text"),
        ("mats_tfidf",      TfidfVectorizer(ngram_range=(1, 2), max_features=400),  "materials_text"),
    ], remainder="drop")

NUMERIC_COLS = ["additives_n", "n_packagings", "total_units", "quantity_g"]

def load_dataset(
    target: Literal["is_plastic", "plastic_weight_g"] = "is_plastic",
    mongo_uri: str = MONGO_URI,
    max_docs: int | None = None,
    balance: bool = True,
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame, ColumnTransformer]:
    """
    Load products, calculate plastic targets, and build features.

    Returns
    -------
    X : np.ndarray
        Feature matrix.
    y : np.ndarray
        Target vector.
    df : pd.DataFrame
        DataFrame with extracted features.
    preprocessor : ColumnTransformer
        Fitted preprocessor.
    """
    collection = _get_collection(mongo_uri)
    
    # Fetch more fields for richer features
    query = {"packagings.0": {"$exists": True}}
    projection = {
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
        "_id": 0,
    }
    
    cursor = collection.find(query, projection)
    if max_docs:
        cursor = cursor.limit(max_docs)
        
    docs = list(cursor)
    if not docs:
        print("No products with packaging data found.")
        return np.array([]), np.array([]), pd.DataFrame(), None

    df = pd.DataFrame(docs)
    df = extract_features(df)
    
    # ------------------------------------------------------------------
    # 2. Balance the dataset (undersample majority class)
    # ------------------------------------------------------------------
    if balance and target == "is_plastic":
        df_pos = df[df["is_plastic"] == 1]
        df_neg = df[df["is_plastic"] == 0]
        n_minority = min(len(df_pos), len(df_neg))
        
        if n_minority == 0:
            print("[!] One class is empty — cannot balance.")
        else:
            print(f"Balancing: {len(df_pos)} plastic / {len(df_neg)} non-plastic "
                  f"→ undersample to {n_minority} each")
            df_majority = df_pos if len(df_pos) > len(df_neg) else df_neg
            df_minority = df_neg if len(df_pos) > len(df_neg) else df_pos
            
            df_majority_down = resample(
                df_majority, n_samples=n_minority, random_state=42, replace=False
            )
            df = pd.concat([df_minority, df_majority_down]).sample(
                frac=1, random_state=42
            ).reset_index(drop=True)
            print(f"Balanced dataset size: {len(df)} samples")

    # ------------------------------------------------------------------
    # 3. Preprocess features
    # ------------------------------------------------------------------
    preprocessor = get_preprocessor()
    X_text = preprocessor.fit_transform(df)
    
    # Add numeric features as a separate sparse matrix
    from scipy.sparse import csr_matrix, hstack
    numeric_data = df[NUMERIC_COLS].values.astype(float)
    X_numeric = csr_matrix(numeric_data)
    
    X = hstack([X_text, X_numeric])
    y = df[target].values
    
    print(f"Dataset loaded: X={X.shape}, y={y.shape}")
    print(f"  Text features:    {X_text.shape[1]} dims")
    print(f"  Numeric features: {X_numeric.shape[1]} dims")
    
    return X, y, df, preprocessor



# ---------------------------------------------------------------------------
# Quick sanity check
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    uri = sys.argv[1] if len(sys.argv) > 1 else MONGO_URI
    tgt = sys.argv[2] if len(sys.argv) > 2 else "is_plastic"

    print(f"=== Loading dataset from {uri} ===")
    print(f"=== Target: {tgt} ===\n")

    X, y, df = load_dataset(target=tgt, mongo_uri=uri, max_docs=50_000)

    if X.size == 0:
        print("[!] Dataset is empty — check MongoDB connection and collection.")
        sys.exit(1)

    print("\n=== Sample feature columns ===")
    display_cols = [
        "name_text", "brand_text", "categories_text", "shapes_text",
        "n_packagings", "is_plastic", "plastic_weight_g",
    ]
    print(df[[c for c in display_cols if c in df.columns]].head(10).to_string(index=False))

    print("\n=== Target value counts / stats ===")
    if tgt == "is_plastic":
        print(df[tgt].value_counts().to_string())
    else:
        print(df[tgt].describe().to_string())
