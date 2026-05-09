#!/usr/bin/env python3
"""Shared helpers for plastic-weight embedding experiments."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pymongo

BASE_DIR = Path(__file__).resolve().parent
MODEL_EXPERIMENT_DIR = BASE_DIR.parent
PROJECT_ROOT = BASE_DIR.parents[2]
PLASTIC_PREDICTIONS_DIR = PROJECT_ROOT / "experiments" / "plastic_predictions"

if str(PLASTIC_PREDICTIONS_DIR) not in sys.path:
    sys.path.insert(0, str(PLASTIC_PREDICTIONS_DIR))

from load_dataset import MONGO_URI, NUMERIC_COLS, _calculate_product_plastic, extract_features  # noqa: E402

DB_NAME = "off"
TRAIN_COLLECTION = "packagings_with_weights"
TEST_COLLECTION = "packagings_with_weights_cleaned"
DEFAULT_IMAGE_ROOT = PROJECT_ROOT / "cleandataset" / "data" / "final_dataset"
DEFAULT_WEIGHTS_IMAGE_ROOT = BASE_DIR / "images_packaging_from_weights"
EMBEDDINGS_DIR = BASE_DIR / "embeddings"
REPORTS_DIR = BASE_DIR / "reports"
SAVED_MODELS_DIR = BASE_DIR / "saved_models"


@dataclass
class EmbeddingDataset:
    df_train: pd.DataFrame
    df_test: pd.DataFrame
    image_root: Path


def safe_name(value: str) -> str:
    return value.replace("/", "__").replace(":", "_").replace(" ", "_")


def embedding_path(name: str, model_path: str) -> Path:
    return EMBEDDINGS_DIR / f"{safe_name(name)}__{safe_name(model_path)}.npz"


def _get_collection(mongo_uri: str, collection_name: str):
    client = pymongo.MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    return client[DB_NAME][collection_name]


def load_documents(mongo_uri: str, collection_name: str, max_docs: int | None) -> list[dict[str, Any]]:
    collection = _get_collection(mongo_uri, collection_name)
    query = {"packagings.0": {"$exists": True}}
    projection = {
        "product_name_fr": 1,
        "product_name": 1,
        "brands": 1,
        "barcode": 1,
        "code": 1,
        "quantity": 1,
        "packagings": 1,
        "packaging_materials_tags": 1,
        "categories": 1,
        "categories_tags": 1,
        "_keywords": 1,
        "ecoscore_tags": 1,
        "additives_n": 1,
        "plastic_weight_g": 1,
        "is_plastic": 1,
        "image_path": 1,
        "image": 1,
        "image_file": 1,
        "photo_path": 1,
        "path": 1,
        "_id": 1,
    }
    cursor = collection.find(query, projection)
    if max_docs:
        cursor = cursor.limit(max_docs)
    return list(cursor)


def row_id(row: pd.Series) -> str:
    value = row.get("barcode") or row.get("code") or row.get("_id")
    return str(value)


def build_text_description(row: pd.Series) -> str:
    """Build the metadata text embedded by text encoders."""
    parts: list[str] = []

    def add(label: str, value: Any) -> None:
        text = str(value or "").strip()
        if text:
            parts.append(f"{label}: {text}")

    add("name", row.get("name_text"))
    add("categories", row.get("categories_text"))
    add("brand", row.get("brand_text"))

    return " | ".join(parts) if parts else "unknown product packaging"


def prepare_frame(docs: list[dict[str, Any]]) -> pd.DataFrame:
    df = pd.DataFrame(docs)
    if df.empty:
        return df

    targets = df.apply(_calculate_product_plastic, axis=1, result_type="expand")
    df["is_plastic"] = targets[0]
    df["plastic_weight_g"] = targets[1]

    df_feat = extract_features(df.copy())
    for col in NUMERIC_COLS:
        df_feat[col] = pd.to_numeric(df_feat[col], errors="coerce")
    df_feat[NUMERIC_COLS] = df_feat[NUMERIC_COLS].replace([np.inf, -np.inf], np.nan).fillna(0.0)

    df_feat["plastic_weight_g"] = pd.to_numeric(df_feat["plastic_weight_g"], errors="coerce")
    df_feat = df_feat[np.isfinite(df_feat["plastic_weight_g"])].copy()
    df_feat["row_id"] = df_feat.apply(row_id, axis=1)
    df_feat["text_input"] = df_feat.apply(build_text_description, axis=1)
    return df_feat.reset_index(drop=True)


def select_training_rows(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    df = df[df["plastic_weight_g"] > 0].copy()
    if df.empty:
        return df
    p99 = np.percentile(df["plastic_weight_g"].values, 99)
    df = df[df["plastic_weight_g"] <= p99].copy()
    return df.reset_index(drop=True)


def load_embedding_dataset(
    mongo_uri: str = MONGO_URI,
    image_root: str | Path = DEFAULT_WEIGHTS_IMAGE_ROOT,
    max_docs: int | None = None,
) -> EmbeddingDataset:
    print("Loading TRAIN documents from MongoDB...", file=sys.stderr)
    train_docs = load_documents(mongo_uri, TRAIN_COLLECTION, max_docs)

    print("Loading TEST documents from MongoDB...", file=sys.stderr)
    test_max = min(max_docs, 200) if max_docs else None
    test_docs = load_documents(mongo_uri, TEST_COLLECTION, test_max)

    if not train_docs or not test_docs:
        raise RuntimeError("Missing documents in train or test collections.")

    print(f"Preparing {len(train_docs)} TRAIN documents...", file=sys.stderr)
    df_train = select_training_rows(prepare_frame(train_docs))
    print(f"Preparing {len(test_docs)} TEST documents...", file=sys.stderr)
    df_test = select_training_rows(prepare_frame(test_docs))

    if df_train.empty or df_test.empty:
        raise RuntimeError("No rows with positive plastic_weight_g survived filtering.")

    print(f"Using {len(df_train)} rows for training and {len(df_test)} for testing", file=sys.stderr)
    requested_root = Path(image_root).expanduser()
    if not requested_root.exists() and requested_root == DEFAULT_WEIGHTS_IMAGE_ROOT:
        requested_root = DEFAULT_IMAGE_ROOT
    print(f"Using image root: {requested_root}", file=sys.stderr)
    return EmbeddingDataset(df_train=df_train, df_test=df_test, image_root=requested_root)


def resolve_image_path(image_root: Path, row: pd.Series) -> Path | None:
    candidates: list[str] = []
    for field in ("image_path", "image", "image_file", "photo_path", "path"):
        value = row.get(field)
        if isinstance(value, str) and value.strip():
            candidates.append(value.strip())

    barcode = str(row.get("barcode") or row.get("code") or row.get("_id") or "").strip()
    if barcode:
        candidates.extend([f"{barcode}.jpg", f"{barcode}.jpeg", f"{barcode}.png", f"{barcode}.webp"])

    for candidate in candidates:
        path = Path(candidate)
        if path.exists():
            return path
        relative = image_root / candidate.lstrip("/")
        if relative.exists():
            return relative
        basename = image_root / Path(candidate).name
        if basename.exists():
            return basename
    return None


def image_paths_for_frame(df: pd.DataFrame, image_root: Path) -> list[str]:
    paths: list[str] = []
    missing = 0
    for _, row in df.iterrows():
        path = resolve_image_path(image_root, row)
        if path is None:
            missing += 1
            paths.append("")
        else:
            paths.append(str(path))
    print(f"Resolved {len(paths) - missing}/{len(paths)} image paths", file=sys.stderr)
    return paths


def save_embedding_file(
    output_path: Path,
    X_train: np.ndarray,
    X_test: np.ndarray,
    dataset: EmbeddingDataset,
    metadata: dict[str, Any],
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output_path,
        X_train=X_train.astype(np.float32),
        y_train=dataset.df_train["plastic_weight_g"].values.astype(float),
        train_ids=dataset.df_train["row_id"].astype(str).values,
        train_texts=dataset.df_train["text_input"].astype(str).values,
        X_test=X_test.astype(np.float32),
        y_test=dataset.df_test["plastic_weight_g"].values.astype(float),
        test_ids=dataset.df_test["row_id"].astype(str).values,
        test_texts=dataset.df_test["text_input"].astype(str).values,
        metadata=json.dumps(metadata, indent=2, sort_keys=True),
    )
    print(f"Saved embeddings to {output_path}", file=sys.stderr)


def load_embedding_file(path: str | Path) -> dict[str, Any]:
    data = np.load(path, allow_pickle=True)
    return {key: data[key] for key in data.files}
