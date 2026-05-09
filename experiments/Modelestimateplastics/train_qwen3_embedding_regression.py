#!/usr/bin/env python3
"""Train a plastic-weight regressor using Qwen3 text embeddings.

Uses Qwen3-Embedding-4B to generate dense embeddings from combined product
text metadata. These embeddings serve as direct features for regression,
avoiding explicit text generation.

Pipeline:
1. Load documents from MongoDB
2. For each product: combine text fields (name, categories, brand, etc.)
3. Embed product text using Qwen3-Embedding via Transformers
4. Stack embeddings as feature matrix
5. Train Ridge regression with cross-validation
6. Evaluate and save model + report
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import pymongo
from sklearn.compose import TransformedTargetRegressor
from xgboost import XGBRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV

try:
    import torch
    import torch.nn.functional as F
    from transformers import AutoModel, AutoTokenizer
    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent.parent
PLASTIC_PREDICTIONS_DIR = PROJECT_ROOT / "experiments" / "plastic_predictions"

if str(PLASTIC_PREDICTIONS_DIR) not in sys.path:
    sys.path.insert(0, str(PLASTIC_PREDICTIONS_DIR))

from load_dataset import MONGO_URI, NUMERIC_COLS, _calculate_product_plastic, extract_features  # noqa: E402

DEFAULT_OUTPUT_REPORT = BASE_DIR / "test_results" / "qwen_embedding_regression_report.json"
DEFAULT_MODEL_PATH = os.environ.get(
    "QWEN_EMBEDDING_MODEL_PATH",
    "Qwen/Qwen3-Embedding-4B",
)

DB_NAME = "off"
TRAIN_COLLECTION = "packagings_with_weights"
TEST_COLLECTION = "packagings_with_weights_cleaned"
EMBEDDING_DIM = 2560  # Qwen3-Embedding-4B native output dimension
EMBEDDING_TASK = "Estimate plastic packaging weight from product metadata"


@dataclass
class EmbeddingBackend:
    model: Any
    tokenizer: Any
    device: str
    embedding_dim: int
    model_path: str
    max_length: int


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Train regressor using Qwen3 text embeddings."
    )
    parser.add_argument("--mongo-uri", default=MONGO_URI, help="MongoDB URI")
    parser.add_argument("--max-docs", type=int, default=None, help="Optional cap on loaded rows")
    parser.add_argument("--test-size", type=float, default=0.2, help="Holdout split ratio")
    parser.add_argument("--random-state", type=int, default=42, help="Random seed")
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH), help="Hugging Face embedding model path")
    parser.add_argument("--n-ctx", type=int, default=8192, help="Maximum token length for embeddings")
    parser.add_argument("--n-batch", type=int, default=1, help="Embedding batch size")
    parser.add_argument("--n-gpu-layers", type=int, default=-1, help=argparse.SUPPRESS)
    parser.add_argument("--output-report", default=str(DEFAULT_OUTPUT_REPORT), help="JSON report path")
    parser.add_argument(
        "--save-model",
        default=str(BASE_DIR / "saved_models" / "qwen_embedding_ridge.joblib"),
        help="Joblib model path",
    )
    return parser.parse_args()


def _get_collection(mongo_uri: str, collection_name: str):
    client = pymongo.MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    return client[DB_NAME][collection_name]


def _load_documents(mongo_uri: str, collection_name: str, max_docs: int | None) -> list[dict[str, Any]]:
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
        "_id": 1,
    }
    cursor = collection.find(query, projection)
    if max_docs:
        cursor = cursor.limit(max_docs)
    return list(cursor)


def _build_text_description(row: pd.Series) -> str:
    """Build combined text from all product metadata."""
    parts: list[str] = []

    def add(label: str, value: Any) -> None:
        text = str(value or "").strip()
        if text:
            parts.append(f"{label}: {text}")

    add("name", row.get("name_text"))
    add("categories", row.get("categories_text"))
    add("keywords", row.get("keywords_text"))
    add("ecoscore", row.get("ecoscore_text"))
    add("shapes", row.get("shapes_text"))
    add("materials", row.get("materials_text"))
    add("brand", row.get("brand_text"))
    add("quantity", row.get("quantity"))

    return " | ".join(parts) if parts else "unknown product packaging"


def _prepare_frame(docs: list[dict[str, Any]]) -> pd.DataFrame:
    df = pd.DataFrame(docs)
    if df.empty:
        return df

    targets = df.apply(_calculate_product_plastic, axis=1, result_type="expand")
    df["is_plastic"] = targets[0]
    df["plastic_weight_g"] = targets[1]

    df_feat = extract_features(df.copy())

    # Ensure numeric columns are valid
    for col in NUMERIC_COLS:
        df_feat[col] = pd.to_numeric(df_feat[col], errors="coerce")
    df_feat[NUMERIC_COLS] = df_feat[NUMERIC_COLS].replace([np.inf, -np.inf], np.nan).fillna(0.0)

    # Target variable
    if "plastic_weight_g" not in df_feat.columns:
        df_feat["plastic_weight_g"] = 0.0
    df_feat["plastic_weight_g"] = pd.to_numeric(df_feat["plastic_weight_g"], errors="coerce")
    df_feat = df_feat[np.isfinite(df_feat["plastic_weight_g"])]

    # Combined text for embedding
    df_feat["text_input"] = df_feat.apply(_build_text_description, axis=1)

    return df_feat.reset_index(drop=True)


def _select_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Filter rows with valid targets."""
    if df.empty:
        return df

    df = df[df["plastic_weight_g"] > 0].copy()
    if df.empty:
        return df

    p99 = np.percentile(df["plastic_weight_g"].values, 99)
    df = df[df["plastic_weight_g"] <= p99].copy()
    return df.reset_index(drop=True)


def _load_embedding_backend(model_path: str, n_ctx: int, n_batch: int, n_gpu_layers: int) -> EmbeddingBackend:
    """Load Qwen3 text embedding model using Hugging Face Transformers."""
    if not HAS_TRANSFORMERS:
        raise RuntimeError("Transformers is not available. pip install transformers>=4.51.0 torch")
    _ = (n_batch, n_gpu_layers)

    print(f"Loading Qwen embedding model via transformers: {model_path}", file=sys.stderr)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model_kwargs: dict[str, Any] = {
        "torch_dtype": torch.float16 if device == "cuda" else torch.float32,
        "low_cpu_mem_usage": True,
        "trust_remote_code": True,
    }
    if device == "cuda":
        model_kwargs["device_map"] = "auto"

    model = AutoModel.from_pretrained(
        model_path,
        **model_kwargs,
    )
    tokenizer = AutoTokenizer.from_pretrained(
        model_path,
        padding_side="left",
        trust_remote_code=True,
    )
    if device == "cpu":
        model.to(device)
    model.eval()

    actual_dim = int(getattr(model.config, "hidden_size", EMBEDDING_DIM))

    return EmbeddingBackend(
        model=model,
        tokenizer=tokenizer,
        device=device,
        embedding_dim=actual_dim,
        model_path=model_path,
        max_length=n_ctx,
    )


def _last_token_pool(last_hidden_states: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
    left_padding = attention_mask[:, -1].sum() == attention_mask.shape[0]
    if left_padding:
        return last_hidden_states[:, -1]

    sequence_lengths = attention_mask.sum(dim=1) - 1
    batch_size = last_hidden_states.shape[0]
    return last_hidden_states[
        torch.arange(batch_size, device=last_hidden_states.device),
        sequence_lengths,
    ]


def _embedding_input(text: str) -> str:
    return f"Instruct: {EMBEDDING_TASK}\nQuery: {text}"


def _embed_text_batch(backend: EmbeddingBackend, texts: list[str]) -> np.ndarray:
    """Generate normalized Qwen3 embeddings for a batch of product texts."""
    inputs = backend.tokenizer(
        [_embedding_input(text) for text in texts],
        padding=True,
        truncation=True,
        max_length=backend.max_length,
        return_tensors="pt",
    ).to(backend.model.device)

    with torch.inference_mode():
        outputs = backend.model(**inputs)
        embeddings = _last_token_pool(outputs.last_hidden_state, inputs["attention_mask"])
        embeddings = F.normalize(embeddings, p=2, dim=1)

    return embeddings.to(torch.float32).cpu().numpy().astype(np.float32)


def _build_embeddings_matrix(
    df: pd.DataFrame, 
    backend: EmbeddingBackend, 
    batch_size: int,
) -> np.ndarray:
    """Generate embeddings for all rows."""
    embeddings = []
    failed_count = 0

    batch_size = max(1, batch_size)
    texts = df["text_input"].fillna("").astype(str).tolist()

    for start in range(0, len(texts), batch_size):
        end = min(start + batch_size, len(texts))
        if end % 10 == 0 or end == len(texts):
            print(f"Embedding rows {start + 1}-{end}/{len(df)}", file=sys.stderr)

        try:
            batch_embeddings = _embed_text_batch(backend, texts[start:end])
            if batch_embeddings.shape[1] != backend.embedding_dim:
                print(
                    f"Warning: batch embedding dim is {batch_embeddings.shape[1]}, "
                    f"expected {backend.embedding_dim}",
                    file=sys.stderr,
                )
                if batch_embeddings.shape[1] < backend.embedding_dim:
                    pad_width = backend.embedding_dim - batch_embeddings.shape[1]
                    batch_embeddings = np.pad(batch_embeddings, ((0, 0), (0, pad_width)), mode="constant")
                else:
                    batch_embeddings = batch_embeddings[:, :backend.embedding_dim]

            embeddings.extend(batch_embeddings)
        except Exception as e:
            print(f"Error embedding rows {start + 1}-{end}: {e}", file=sys.stderr)
            failed_count += end - start
            embeddings.extend(np.zeros((end - start, backend.embedding_dim), dtype=np.float32))

    if failed_count > 0:
        print(f"Warning: {failed_count}/{len(df)} embeddings failed or were invalid", file=sys.stderr)

    result = np.array(embeddings, dtype=np.float32)
    print(f"Embeddings matrix shape: {result.shape}", file=sys.stderr)
    return result


def _cache_path_for_model(model_path: str) -> Path:
    safe_model_name = model_path.replace("/", "__").replace(":", "_")
    return BASE_DIR / "test_results" / f"embeddings_cache_text_only_material_v2_{safe_model_name}.npz"


def _rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(mean_squared_error(y_true, y_pred)))


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "rmse": _rmse(y_true, y_pred),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "r2": float(r2_score(y_true, y_pred)),
    }


def main() -> int:
    args = _parse_args()

    print("Loading TRAIN documents from MongoDB...", file=sys.stderr)
    train_docs = _load_documents(args.mongo_uri, TRAIN_COLLECTION, args.max_docs)
    
    print("Loading TEST documents from MongoDB...", file=sys.stderr)
    # Don't apply max_docs to test set unless we want to, but let's apply it if the user wants a quick test loop
    test_max = min(args.max_docs, 200) if args.max_docs else None 
    test_docs = _load_documents(args.mongo_uri, TEST_COLLECTION, test_max)

    if not train_docs or not test_docs:
        print("Missing documents in train or test collections.")
        return 1

    print(f"Preparing {len(train_docs)} TRAIN documents...", file=sys.stderr)
    df_train = _prepare_frame(train_docs)
    df_train = _select_rows(df_train)
    
    print(f"Preparing {len(test_docs)} TEST documents...", file=sys.stderr)
    df_test = _prepare_frame(test_docs)
    df_test = _select_rows(df_test)

    if df_train.empty or df_test.empty:
        print("No rows with positive plastic_weight_g survived filtering.")
        return 1

    print(f"Using {len(df_train)} rows for training and {len(df_test)} for testing", file=sys.stderr)

    # Load embedding model
    legacy_cache_path = BASE_DIR / "test_results" / "embeddings_cache.npz"
    if legacy_cache_path.exists():
        legacy_cache_path.unlink()
        print(f"Removed legacy embeddings cache: {legacy_cache_path}", file=sys.stderr)

    cache_path = _cache_path_for_model(args.model_path)
    if cache_path.exists() and not args.max_docs:
        print(f"Loading cached embeddings from {cache_path}...", file=sys.stderr)
        cache = np.load(cache_path)
        X_train, y_train = cache["X_train"], cache["y_train"]
        X_test, y_test = cache["X_test"], cache["y_test"]
        
        @dataclass
        class DummyBackend:
            embedding_dim: int
            model_path: str
            max_length: int
        embedding_backend = DummyBackend(
            embedding_dim=int(cache.get("embedding_dim", X_train.shape[1])),
            model_path=str(cache.get("model_path", args.model_path)),
            max_length=int(cache.get("max_length", args.n_ctx)),
        )
    else:
        embedding_backend = _load_embedding_backend(
            args.model_path, args.n_ctx, args.n_batch, args.n_gpu_layers
        )
        print(f"Embedding backend loaded", file=sys.stderr)

        # Generate embeddings
        print("Generating TRAIN embeddings (this may take a while)...", file=sys.stderr)
        X_train = _build_embeddings_matrix(df_train, embedding_backend, args.n_batch)
        y_train = df_train["plastic_weight_g"].values.astype(float)
        
        print("Generating TEST embeddings...", file=sys.stderr)
        X_test = _build_embeddings_matrix(df_test, embedding_backend, args.n_batch)
        y_test = df_test["plastic_weight_g"].values.astype(float)
        
        if not args.max_docs:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            np.savez(
                cache_path, 
                X_train=X_train, y_train=y_train, 
                X_test=X_test, y_test=y_test,
                embedding_dim=embedding_backend.embedding_dim,
                model_path=getattr(embedding_backend, "model_path", args.model_path),
                max_length=getattr(embedding_backend, "max_length", args.n_ctx),
            )
            print(f"Embeddings saved to cache: {cache_path}", file=sys.stderr)

        embedding_backend.model = None
        embedding_backend.tokenizer = None
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        print("Released embedding model from memory before regression training", file=sys.stderr)

    print(f"Train Feature shape: {X_train.shape}", file=sys.stderr)
    print(f"Test Feature shape: {X_test.shape}", file=sys.stderr)

    # XGBoost regression with feature scaling and GridSearch
    # Using roughly the same grid bounds as your custom setup
    param_grid = {
        'n_estimators': [350],
        'learning_rate': [0.05],
        'max_depth': [5],
        'colsample_bytree': [0.05],  # equivalent to max_features='sqrt' for the 2560-d embedding space
        'subsample': [0.8]                # subsampling helps tree generalization
    }
    
    xgb_grid = GridSearchCV(
        XGBRegressor(tree_method="hist", device="cuda", random_state=args.random_state),
        param_grid=param_grid,
        cv=3,
        n_jobs=2,  # Best practice: n_jobs=2 works well with GPU sharing to not freeze context
        verbose=3,
        scoring="neg_root_mean_squared_error",
    )
    
    xgb_pipeline = make_pipeline(StandardScaler(), xgb_grid)
    
    model = TransformedTargetRegressor(
        regressor=xgb_pipeline,
        func=np.log1p,
        inverse_func=np.expm1,
    )

    print("Training and tuning XGBoost regression...", file=sys.stderr)
    model.fit(X_train, y_train)
    
    # Extract the fitted GridSearchCV object from the pipeline
    fitted_grid = model.regressor_[-1]
    print(f"Best XGB parameters found: {fitted_grid.best_params_}", file=sys.stderr)

    # Evaluate
    y_train_pred = model.predict(X_train)
    y_test_pred = model.predict(X_test)

    train_metrics = _metrics(y_train, y_train_pred)
    test_metrics = _metrics(y_test, y_test_pred)

    print(f"\nTrain metrics: {train_metrics}", file=sys.stderr)
    print(f"Test metrics: {test_metrics}", file=sys.stderr)

    # Save model
    Path(args.save_model).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, args.save_model)
    print(f"Model saved to {args.save_model}", file=sys.stderr)

    # Save report
    # We serialize the best_params_ from the fitted grid so it can be saved in JSON
    best_params = {k: v for k, v in fitted_grid.best_params_.items()}
    
    report = {
        "n_samples_train": len(df_train),
        "n_samples_test": len(df_test),
        "n_features": X_train.shape[1],
        "embedding_dim": embedding_backend.embedding_dim,
        "test_size": args.test_size,
        "train_metrics": train_metrics,
        "test_metrics": test_metrics,
        "best_params": best_params,
        "model_path": args.save_model,
        "embedding_model": embedding_backend.model_path,
        "uses_images": False,
    }

    Path(args.output_report).parent.mkdir(parents=True, exist_ok=True)
    with open(args.output_report, "w") as f:
        json.dump(report, f, indent=2)
    print(f"Report saved to {args.output_report}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())
