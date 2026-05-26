#!/usr/bin/env python3
"""Simulate receipt-level plastic-weight error on the clean test set.

The clean holdout is product-level (Mongo ``packagings_with_weights_cleaned``). This script
draws many synthetic receipts of fixed size (default 15 lines) by sampling test products
with replacement, then reports:

- **|sum(pred - true)|** per receipt (primary): mean over simulations plus 95% CI on that mean
  and a 95% interval for one random simulated receipt (percentiles across simulations)
- **signed_sum_error_g**: mean of ``sum(pred - true)`` (can cancel out)
- **abs_item_sum_error_g**: mean of ``sum(|pred - true|)`` (no cancellation)

Per-item metrics on the full test set are included for comparison.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from common import (
    MONGO_URI,
    REPORTS_DIR,
    SAVED_MODELS_DIR,
    TEST_COLLECTION,
    load_embedding_dataset,
    load_embedding_file,
)
from train_xgboost import metrics as per_item_metrics

DEFAULT_XGB_MODEL = SAVED_MODELS_DIR / "qwen_textonly_xgboost.joblib"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Receipt-level error simulation on the embedding test split."
    )
    parser.add_argument(
        "embedding_file",
        nargs="?",
        default=None,
        help="Embedding .npz aligned to the clean holdout (with --model or --fit-on-train).",
    )
    parser.add_argument(
        "--mongo-uri",
        default=MONGO_URI,
        help=f"Mongo URI for clean holdout ({TEST_COLLECTION}).",
    )
    parser.add_argument(
        "--predictions-csv",
        default=None,
        help="Use existing test predictions CSV (row_id, y_true, y_pred, ...).",
    )
    parser.add_argument(
        "--model",
        default=str(DEFAULT_XGB_MODEL),
        help=f"Trained joblib model (default: {DEFAULT_XGB_MODEL.name}).",
    )
    parser.add_argument(
        "--fit-on-train",
        action="store_true",
        help="Fit a fresh XGBoost on X_train/y_train from the npz (slow; for quick checks).",
    )
    parser.add_argument("--receipt-size", type=int, default=15, help="Lines per synthetic receipt.")
    parser.add_argument(
        "--n-receipts",
        type=int,
        default=1000,
        help="Number of synthetic receipts to average over.",
    )
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument(
        "--confidence-level",
        type=float,
        default=0.95,
        help="Confidence level for intervals (default 0.95).",
    )
    parser.add_argument("--output-report", default=None)
    return parser.parse_args()


def _t_critical(confidence: float, n: int) -> float:
    """Two-sided t critical value for n samples (fallback to normal if scipy missing)."""
    if n < 2:
        return 0.0
    alpha = 1.0 - confidence
    try:
        from scipy import stats

        return float(stats.t.ppf(1.0 - alpha / 2.0, df=n - 1))
    except ImportError:
        return 1.96 if n >= 30 else 2.0


def mean_confidence_interval(
    samples: np.ndarray, confidence: float = 0.95
) -> tuple[float, float, float]:
    """Return (mean, ci_low, ci_high) for the mean of *samples* (CI on the estimate)."""
    samples = np.asarray(samples, dtype=float)
    n = len(samples)
    mean = float(np.mean(samples))
    if n < 2:
        return mean, mean, mean
    se = float(np.std(samples, ddof=1) / np.sqrt(n))
    half = _t_critical(confidence, n) * se
    return mean, mean - half, mean + half


def percentile_interval(samples: np.ndarray, confidence: float = 0.95) -> tuple[float, float]:
    """Return (low, high) central interval for one draw from *samples*."""
    samples = np.asarray(samples, dtype=float)
    if len(samples) == 0:
        return 0.0, 0.0
    alpha = (1.0 - confidence) / 2.0
    lo, hi = np.percentile(samples, [100.0 * alpha, 100.0 * (1.0 - alpha)])
    return float(lo), float(hi)


def load_clean_holdout(mongo_uri: str = MONGO_URI) -> tuple[np.ndarray, np.ndarray]:
    """Load the manually audited clean holdout (~120 products) from MongoDB."""
    df_test = load_embedding_dataset(mongo_uri=mongo_uri).df_test
    ids = df_test["row_id"].astype(str).values
    y_true = df_test["plastic_weight_g"].astype(float).values
    print(
        f"Clean holdout `{TEST_COLLECTION}`: {len(y_true)} products",
        file=sys.stderr,
    )
    return ids, y_true


def align_to_holdout(
    holdout_ids: np.ndarray,
    holdout_y_true: np.ndarray,
    pred_ids: np.ndarray,
    pred_y_true: np.ndarray,
    pred_y_pred: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Keep only clean-holdout rows, in Mongo order; y_true always from the holdout."""
    pred_map: dict[str, float] = {}
    for rid, yp in zip(pred_ids.astype(str), pred_y_pred.astype(float)):
        pred_map[str(rid)] = float(yp)

    y_true_out: list[float] = []
    y_pred_out: list[float] = []
    missing: list[str] = []
    for rid, yt in zip(holdout_ids.astype(str), holdout_y_true.astype(float)):
        key = str(rid)
        if key not in pred_map:
            missing.append(key)
            continue
        y_true_out.append(float(yt))
        y_pred_out.append(pred_map[key])

    if missing:
        raise RuntimeError(
            f"Predictions missing {len(missing)}/{len(holdout_ids)} clean-holdout ids "
            f"(example: {missing[:5]})"
        )
    if len(y_true_out) != len(holdout_ids):
        raise RuntimeError("Could not align all clean-holdout rows with predictions.")

    return np.array(y_true_out, dtype=float), np.array(y_pred_out, dtype=float)


def load_predictions_csv(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    ids: list[str] = []
    y_true: list[float] = []
    y_pred: list[float] = []
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            ids.append(str(row["row_id"]))
            y_true.append(float(row["y_true"]))
            y_pred.append(float(row["y_pred"]))
    if not ids:
        raise RuntimeError(f"No rows in {path}")
    return (
        np.array(ids, dtype=str),
        np.array(y_true, dtype=float),
        np.array(y_pred, dtype=float),
    )


def predict_holdout_from_embedding(
    embedding_file: Path,
    model_path: Path,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    data = load_embedding_file(embedding_file)
    model = joblib.load(model_path)
    npz_ids = data["test_ids"].astype(str)
    X_test = data["X_test"].astype(np.float32)
    y_pred_all = model.predict(X_test)
    return npz_ids, np.asarray(y_pred_all, dtype=float), data["y_test"].astype(float)


def fit_and_predict_test(embedding_file: Path, random_state: int) -> tuple[np.ndarray, np.ndarray]:
    from sklearn.compose import TransformedTargetRegressor
    from sklearn.model_selection import GridSearchCV
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from xgboost import XGBRegressor

    data = load_embedding_file(embedding_file)
    X_train = data["X_train"].astype(np.float32)
    y_train = data["y_train"].astype(float)
    X_test = data["X_test"].astype(np.float32)
    y_test = data["y_test"].astype(float)

    grid = GridSearchCV(
        XGBRegressor(tree_method="hist", device="cuda", random_state=random_state),
        param_grid={
            "n_estimators": [350],
            "learning_rate": [0.05],
            "max_depth": [5],
            "colsample_bytree": [0.05],
            "subsample": [0.8],
            "reg_lambda": [1.0],
            "reg_alpha": [0.0],
        },
        cv=3,
        n_jobs=2,
        scoring="neg_root_mean_squared_error",
    )
    model = TransformedTargetRegressor(
        regressor=make_pipeline(StandardScaler(), grid),
        func=np.log1p,
        inverse_func=np.expm1,
    )
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)
    return y_test, np.asarray(y_pred, dtype=float)


def receipt_error_averages(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    *,
    receipt_size: int = 15,
    n_receipts: int = 1000,
    random_state: int = 42,
    confidence_level: float = 0.95,
) -> dict[str, float]:
    """Average receipt-level error metrics over random receipts of fixed size."""
    y_true = np.asarray(y_true, dtype=float).reshape(-1)
    y_pred = np.asarray(y_pred, dtype=float).reshape(-1)
    if y_true.shape != y_pred.shape:
        raise ValueError("y_true and y_pred must have the same length")
    if len(y_true) == 0:
        raise ValueError("empty test arrays")
    if receipt_size < 1:
        raise ValueError("receipt_size must be >= 1")

    errors = y_pred - y_true
    rng = np.random.default_rng(random_state)
    n_pool = len(errors)

    signed_sums = np.empty(n_receipts, dtype=float)
    abs_signed_sums = np.empty(n_receipts, dtype=float)
    abs_item_sums = np.empty(n_receipts, dtype=float)

    for i in range(n_receipts):
        idx = rng.integers(0, n_pool, size=receipt_size)
        line_errors = errors[idx]
        signed_sum = float(np.sum(line_errors))
        signed_sums[i] = signed_sum
        abs_signed_sums[i] = abs(signed_sum)
        abs_item_sums[i] = float(np.sum(np.abs(line_errors)))

    abs_sum_mean, abs_sum_ci_lo, abs_sum_ci_hi = mean_confidence_interval(
        abs_signed_sums, confidence_level
    )
    abs_sum_pct_lo, abs_sum_pct_hi = percentile_interval(abs_signed_sums, confidence_level)

    signed_mean, signed_ci_lo, signed_ci_hi = mean_confidence_interval(signed_sums, confidence_level)
    abs_item_mean, abs_item_ci_lo, abs_item_ci_hi = mean_confidence_interval(
        abs_item_sums, confidence_level
    )
    pct = int(round(confidence_level * 100))

    return {
        "n_test_products": float(n_pool),
        "receipt_size": float(receipt_size),
        "n_receipts_simulated": float(n_receipts),
        "confidence_level": float(confidence_level),
        "confidence_pct": float(pct),
        # Primary: |sum(pred - true)| per receipt
        "abs_signed_sum_error_g_mean": abs_sum_mean,
        "abs_signed_sum_error_g_ci_low": abs_sum_ci_lo,
        "abs_signed_sum_error_g_ci_high": abs_sum_ci_hi,
        "abs_signed_sum_error_g_receipt_pct_low": abs_sum_pct_lo,
        "abs_signed_sum_error_g_receipt_pct_high": abs_sum_pct_hi,
        "abs_signed_sum_error_g_std": float(np.std(abs_signed_sums, ddof=1)),
        # Other receipt metrics
        "signed_sum_error_g_mean": signed_mean,
        "signed_sum_error_g_ci_low": signed_ci_lo,
        "signed_sum_error_g_ci_high": signed_ci_hi,
        "signed_sum_error_g_std": float(np.std(signed_sums, ddof=1)),
        "abs_item_sum_error_g_mean": abs_item_mean,
        "abs_item_sum_error_g_ci_low": abs_item_ci_lo,
        "abs_item_sum_error_g_ci_high": abs_item_ci_hi,
        "abs_item_sum_error_g_std": float(np.std(abs_item_sums, ddof=1)),
        "mean_abs_error_per_item_g": float(np.mean(abs_item_sums) / receipt_size),
        "per_item_mae_g": float(mean_absolute_error(y_true, y_pred)),
        "per_item_rmse_g": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "per_item_r2": float(r2_score(y_true, y_pred)),
    }


def format_report(result: dict[str, Any]) -> str:
    pct = int(result.get("confidence_pct", 95))
    lines = [
        f"Clean holdout ({result.get('test_collection', TEST_COLLECTION)}): "
        f"{int(result['n_test_products'])} products",
        f"Simulated receipts: {int(result['n_receipts_simulated'])} x {int(result['receipt_size'])} lines",
        "",
        f"|sum(pred-true)| per receipt  (primary, {pct}% intervals):",
        f"  mean over {int(result['n_receipts_simulated'])} simulations: "
        f"{result['abs_signed_sum_error_g_mean']:.3f} g",
        f"  {pct}% CI on that mean: "
        f"[{result['abs_signed_sum_error_g_ci_low']:.3f}, {result['abs_signed_sum_error_g_ci_high']:.3f}] g",
        f"  {pct}% interval for one random receipt: "
        f"[{result['abs_signed_sum_error_g_receipt_pct_low']:.3f}, "
        f"{result['abs_signed_sum_error_g_receipt_pct_high']:.3f}] g",
        f"  (std across simulated receipts: {result['abs_signed_sum_error_g_std']:.3f} g)",
        "",
        "Other receipt metrics:",
        f"  signed sum sum(pred-true):  {result['signed_sum_error_g_mean']:.3f} g  "
        f"{pct}% CI [{result['signed_sum_error_g_ci_low']:.3f}, {result['signed_sum_error_g_ci_high']:.3f}]",
        f"  sum(|error|) per receipt: {result['abs_item_sum_error_g_mean']:.3f} g  "
        f"{pct}% CI [{result['abs_item_sum_error_g_ci_low']:.3f}, {result['abs_item_sum_error_g_ci_high']:.3f}]",
        "",
        "Full test set (per product):",
        f"  MAE:  {result['per_item_mae_g']:.3f} g",
        f"  RMSE: {result['per_item_rmse_g']:.3f} g",
        f"  R2:   {result['per_item_r2']:.4f}",
    ]
    return "\n".join(lines)


def main() -> int:
    args = parse_args()
    holdout_ids, holdout_y_true = load_clean_holdout(args.mongo_uri)
    source: dict[str, Any] = {
        "receipt_size": args.receipt_size,
        "n_receipts": args.n_receipts,
        "test_collection": TEST_COLLECTION,
        "n_clean_holdout": int(len(holdout_y_true)),
    }

    if args.predictions_csv:
        pred_ids, pred_y_true, y_pred = load_predictions_csv(Path(args.predictions_csv))
        source["predictions_csv"] = str(args.predictions_csv)
        y_true, y_pred = align_to_holdout(holdout_ids, holdout_y_true, pred_ids, pred_y_true, y_pred)
    elif args.embedding_file and args.fit_on_train:
        print("Fitting XGBoost on train split, then evaluating clean holdout...", file=sys.stderr)
        _, y_pred_all = fit_and_predict_test(Path(args.embedding_file), args.random_state)
        data = load_embedding_file(Path(args.embedding_file))
        y_true, y_pred = align_to_holdout(
            holdout_ids,
            holdout_y_true,
            data["test_ids"].astype(str),
            data["y_test"].astype(float),
            y_pred_all,
        )
        source["embedding_file"] = str(args.embedding_file)
        source["fit_on_train"] = True
    elif args.embedding_file and args.model:
        pred_ids, y_pred_all, npz_y_test = predict_holdout_from_embedding(
            Path(args.embedding_file), Path(args.model)
        )
        y_true, y_pred = align_to_holdout(
            holdout_ids, holdout_y_true, pred_ids, npz_y_test, y_pred_all
        )
        source["embedding_file"] = str(args.embedding_file)
        source["model"] = str(args.model)
    else:
        print(
            "Provide --predictions-csv, or embedding_file + --model (default model path set), "
            "or embedding_file + --fit-on-train.",
            file=sys.stderr,
        )
        return 2

    receipt_stats = receipt_error_averages(
        y_true,
        y_pred,
        receipt_size=args.receipt_size,
        n_receipts=args.n_receipts,
        random_state=args.random_state,
        confidence_level=args.confidence_level,
    )
    receipt_stats["test_collection"] = TEST_COLLECTION
    item_stats = per_item_metrics(y_true, y_pred)

    report = {
        "saved_at": datetime.now().isoformat(),
        "source": source,
        "receipt_simulation": receipt_stats,
        "test_per_item_metrics": item_stats,
    }

    text = format_report({**receipt_stats, **item_stats})
    print(text)

    if args.output_report:
        out = Path(args.output_report)
    else:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = REPORTS_DIR / f"receipt_error_{args.receipt_size}lines_{stamp}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w") as handle:
        json.dump(report, handle, indent=2)
    print(f"\nSaved report to {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
