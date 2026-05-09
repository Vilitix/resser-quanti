#!/usr/bin/env python3
"""Train and evaluate XGBoost from a saved embedding .npz file."""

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
from sklearn.compose import TransformedTargetRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from common import REPORTS_DIR, SAVED_MODELS_DIR, load_embedding_file


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train XGBoost on saved embeddings.")
    parser.add_argument("embedding_file", help="Embedding .npz file")
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--device", default="cuda", choices=["cuda", "cpu"])
    parser.add_argument("--cv", type=int, default=3)
    parser.add_argument("--no-cv-shuffle", action="store_true", help="Disable CV shuffle (not recommended)")
    parser.add_argument("--n-jobs", type=int, default=2)
    parser.add_argument("--n-estimators", type=int, nargs="+", default=[350])
    parser.add_argument("--learning-rate", type=float, nargs="+", default=[0.05])
    parser.add_argument("--max-depth", type=int, nargs="+", default=[5])
    parser.add_argument("--colsample-bytree", type=float, nargs="+", default=[0.05])
    parser.add_argument("--subsample", type=float, nargs="+", default=[0.8])
    parser.add_argument("--reg-lambda", type=float, nargs="+", default=[1.0])
    parser.add_argument("--reg-alpha", type=float, nargs="+", default=[0.0])
    parser.add_argument("--output-report", default=None)
    parser.add_argument("--save-model", default=None)
    parser.add_argument("--predictions-csv", default=None)
    parser.add_argument(
        "--train-predictions-csv",
        default=None,
        help="Optional path to also save train-set predictions CSV.",
    )
    parser.add_argument(
        "--save-train-predictions",
        action="store_true",
        help="If set, save train predictions to reports folder when --train-predictions-csv is not provided.",
    )
    parser.add_argument(
        "--drop-null-vectors",
        action="store_true",
        help="Drop rows where all feature values are near zero.",
    )
    parser.add_argument(
        "--null-vector-atol",
        type=float,
        default=1e-12,
        help="Absolute tolerance used to detect null vectors.",
    )
    parser.add_argument(
        "--image-presence-embedding-file",
        default=None,
        help="Optional image-only embedding .npz used to detect missing-image rows by zero vectors.",
    )
    parser.add_argument(
        "--missing-image-train-action",
        choices=["keep", "drop", "subsample"],
        default="keep",
        help="How to handle missing-image rows in TRAIN when image-presence file is provided.",
    )
    parser.add_argument(
        "--missing-image-train-subsample-ratio",
        type=float,
        default=0.5,
        help="When action=subsample, keep this fraction of missing-image train rows.",
    )
    return parser.parse_args()


def rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(mean_squared_error(y_true, y_pred)))


def metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "rmse": rmse(y_true, y_pred),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "r2": float(r2_score(y_true, y_pred)),
    }


def metadata_from(data: dict[str, Any]) -> dict[str, Any]:
    raw = data.get("metadata")
    if raw is None:
        return {}
    if isinstance(raw, np.ndarray):
        raw = raw.item()
    try:
        return json.loads(str(raw))
    except json.JSONDecodeError:
        return {"raw": str(raw)}


def write_predictions(
    path: Path,
    ids: np.ndarray,
    y_true: np.ndarray,
    y_pred: np.ndarray,
    texts: np.ndarray | None = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if texts is None:
        texts = np.array([""] * len(ids), dtype=str)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["row_id", "y_true", "y_pred", "error", "abs_error", "text_input"],
        )
        writer.writeheader()
        for row_id, truth, pred, text in zip(ids, y_true, y_pred, texts):
            error = float(pred - truth)
            writer.writerow(
                {
                    "row_id": row_id,
                    "y_true": float(truth),
                    "y_pred": float(pred),
                    "error": error,
                    "abs_error": abs(error),
                    "text_input": text,
                }
            )


def non_null_mask(X: np.ndarray, atol: float) -> np.ndarray:
    return np.any(np.abs(X) > atol, axis=1)


def _aligned_presence_mask(
    base_ids: np.ndarray,
    presence_ids: np.ndarray,
    presence_non_null: np.ndarray,
) -> np.ndarray:
    mapping = {rid: bool(flag) for rid, flag in zip(presence_ids.astype(str), presence_non_null)}
    missing = [rid for rid in base_ids.astype(str) if rid not in mapping]
    if missing:
        raise ValueError(
            "Image presence file is not aligned with embedding file; missing ids example: "
            + ", ".join(missing[:10])
        )
    return np.array([mapping[rid] for rid in base_ids.astype(str)], dtype=bool)


def main() -> int:
    args = parse_args()
    embedding_file = Path(args.embedding_file)
    data = load_embedding_file(embedding_file)
    X_train = data["X_train"].astype(np.float32)
    y_train = data["y_train"].astype(float)
    X_test = data["X_test"].astype(np.float32)
    y_test = data["y_test"].astype(float)
    train_ids = data["train_ids"].astype(str)
    test_ids = data["test_ids"].astype(str)
    train_texts = data.get("train_texts", np.array([""] * len(train_ids))).astype(str)
    test_texts = data.get("test_texts", np.array([""] * len(test_ids))).astype(str)
    dropped_missing_image_train = 0
    subsampled_missing_image_train = 0

    if args.image_presence_embedding_file:
        presence_data = load_embedding_file(Path(args.image_presence_embedding_file))
        presence_train_non_null = non_null_mask(presence_data["X_train"].astype(np.float32), args.null_vector_atol)
        train_has_image = _aligned_presence_mask(train_ids, presence_data["train_ids"], presence_train_non_null)
        missing_train = ~train_has_image
        n_missing = int(missing_train.sum())
        n_present = int(train_has_image.sum())
        print(
            f"Image presence from {args.image_presence_embedding_file}: "
            f"present={n_present}, missing={n_missing}",
            file=sys.stderr,
        )
        if args.missing_image_train_action == "drop":
            keep_mask = train_has_image
            dropped_missing_image_train = int((~keep_mask).sum())
        elif args.missing_image_train_action == "subsample":
            ratio = float(args.missing_image_train_subsample_ratio)
            if ratio < 0 or ratio > 1:
                raise ValueError("--missing-image-train-subsample-ratio must be in [0, 1].")
            rng = np.random.default_rng(args.random_state)
            keep_missing = rng.random(len(train_ids)) < ratio
            keep_mask = train_has_image | (missing_train & keep_missing)
            dropped_missing_image_train = int((~keep_mask & missing_train).sum())
            subsampled_missing_image_train = int((keep_mask & missing_train).sum())
        else:
            keep_mask = np.ones(len(train_ids), dtype=bool)

        if args.missing_image_train_action in {"drop", "subsample"}:
            X_train = X_train[keep_mask]
            y_train = y_train[keep_mask]
            train_ids = train_ids[keep_mask]
            train_texts = train_texts[keep_mask]
            print(
                f"Applied missing-image action={args.missing_image_train_action}: "
                f"dropped={dropped_missing_image_train}, remaining_train={len(y_train)}",
                file=sys.stderr,
            )

    if args.drop_null_vectors:
        train_keep = non_null_mask(X_train, args.null_vector_atol)
        test_keep = non_null_mask(X_test, args.null_vector_atol)
        dropped_train = int((~train_keep).sum())
        dropped_test = int((~test_keep).sum())
        print(
            f"Dropping null vectors with atol={args.null_vector_atol}: "
            f"train {dropped_train}/{len(train_keep)}, test {dropped_test}/{len(test_keep)}",
            file=sys.stderr,
        )
        X_train = X_train[train_keep]
        y_train = y_train[train_keep]
        train_ids = train_ids[train_keep]
        train_texts = train_texts[train_keep]
        X_test = X_test[test_keep]
        y_test = y_test[test_keep]
        test_ids = test_ids[test_keep]
        test_texts = test_texts[test_keep]
        if len(y_train) == 0 or len(y_test) == 0:
            raise RuntimeError("No samples left after dropping null vectors.")

    param_grid = {
        "n_estimators": args.n_estimators,
        "learning_rate": args.learning_rate,
        "max_depth": args.max_depth,
        "colsample_bytree": args.colsample_bytree,
        "subsample": args.subsample,
        "reg_lambda": args.reg_lambda,
        "reg_alpha": args.reg_alpha,
    }
    xgb_grid = GridSearchCV(
        XGBRegressor(tree_method="hist", device=args.device, random_state=args.random_state),
        param_grid=param_grid,
        cv=KFold(
            n_splits=args.cv,
            shuffle=not args.no_cv_shuffle,
            random_state=args.random_state if not args.no_cv_shuffle else None,
        ),
        n_jobs=args.n_jobs,
        verbose=3,
        scoring="neg_root_mean_squared_error",
    )
    model = TransformedTargetRegressor(
        regressor=make_pipeline(StandardScaler(), xgb_grid),
        func=np.log1p,
        inverse_func=np.expm1,
    )

    print(f"Training XGBoost on {embedding_file}", file=sys.stderr)
    print(f"Train shape: {X_train.shape} | Test shape: {X_test.shape}", file=sys.stderr)
    model.fit(X_train, y_train)
    fitted_grid = model.regressor_[-1]

    y_train_pred = model.predict(X_train)
    y_test_pred = model.predict(X_test)
    train_metrics = metrics(y_train, y_train_pred)
    test_metrics = metrics(y_test, y_test_pred)
    print(f"Train metrics: {train_metrics}", file=sys.stderr)
    print(f"Test metrics: {test_metrics}", file=sys.stderr)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    model_path = Path(args.save_model) if args.save_model else SAVED_MODELS_DIR / f"xgb_{embedding_file.stem}_{stamp}.joblib"
    report_path = Path(args.output_report) if args.output_report else REPORTS_DIR / f"xgb_{embedding_file.stem}_{stamp}.json"
    predictions_path = Path(args.predictions_csv) if args.predictions_csv else REPORTS_DIR / f"xgb_{embedding_file.stem}_{stamp}_predictions.csv"
    train_predictions_path = (
        Path(args.train_predictions_csv)
        if args.train_predictions_csv
        else REPORTS_DIR / f"xgb_{embedding_file.stem}_{stamp}_train_predictions.csv"
    )

    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_path)
    write_predictions(predictions_path, test_ids, y_test, y_test_pred, test_texts)
    if args.train_predictions_csv or args.save_train_predictions:
        write_predictions(train_predictions_path, train_ids, y_train, y_train_pred, train_texts)

    report = {
        "saved_at": datetime.now().isoformat(),
        "embedding_file": str(embedding_file),
        "embedding_metadata": metadata_from(data),
        "n_samples_train": int(len(y_train)),
        "n_samples_test": int(len(y_test)),
        "n_features": int(X_train.shape[1]),
        "drop_null_vectors": bool(args.drop_null_vectors),
        "null_vector_atol": float(args.null_vector_atol),
        "image_presence_embedding_file": str(args.image_presence_embedding_file) if args.image_presence_embedding_file else None,
        "missing_image_train_action": args.missing_image_train_action,
        "missing_image_train_subsample_ratio": float(args.missing_image_train_subsample_ratio),
        "dropped_missing_image_train": int(dropped_missing_image_train),
        "kept_missing_image_train_after_subsample": int(subsampled_missing_image_train),
        "train_metrics": train_metrics,
        "test_metrics": test_metrics,
        "best_params": {key: value for key, value in fitted_grid.best_params_.items()},
        "model_path": str(model_path),
        "predictions_csv": str(predictions_path),
    }
    if args.train_predictions_csv or args.save_train_predictions:
        report["train_predictions_csv"] = str(train_predictions_path)
    if args.drop_null_vectors:
        report["dropped_null_vectors"] = {
            "train": int(len(data["y_train"]) - len(y_train)),
            "test": int(len(data["y_test"]) - len(y_test)),
        }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("w") as handle:
        json.dump(report, handle, indent=2)
    print(f"Saved model to {model_path}", file=sys.stderr)
    print(f"Saved report to {report_path}", file=sys.stderr)
    print(f"Saved predictions to {predictions_path}", file=sys.stderr)
    if args.train_predictions_csv or args.save_train_predictions:
        print(f"Saved train predictions to {train_predictions_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
