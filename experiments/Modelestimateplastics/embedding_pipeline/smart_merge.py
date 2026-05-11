#!/usr/bin/env python3
"""Blend text, image, and merged model predictions with several strategies.

Includes:
1. Convex blend / global-τ gated blend (baseline).
2. Stacked Ridge (and optional XGBoost / LightGBM) on prediction columns.
3. OOF stacking: optional out-of-fold train prediction CSVs to fit meta-learners without in-sample leakage.
4. Delta head: regress (y − pred_text) on frozen image embeddings (+ optional PCA), final = pred_text + Δ.
5. Learned gate: predict sample-wise weight w(x)≈[0,1], ŷ = w·pred_text + (1−w)·pred_image.
6. Confidence features for meta / gate when --image-embedding-npz is set: ‖x‖, binary presence, mean kNN
   distance to train image embeddings (high = unfamiliar / unreliable).

Train CSVs (or OOF CSVs when `--text-train-oof` + matching image/merged OOF paths) fit meta-learners.
Use `--skip-advanced` for blend + gated + stacked ridge + residual only.

New flags:
- `--text-train-oof` / `--image-train-oof` / `--merged-train-oof` — OOF predictions (same row_ids as `--*-train`).
- `--meta-stack-xgb` / `--meta-stack-lgbm` — tree meta on preds + |text−image| + confidence features.
- `--delta-pca-dim N` + optional `--delta-meta-gbdt` — residual on text using image embeddings.
- `--ridge-alpha-gate` — Ridge for sample-wise w(x) in w·text + (1−w)·image.
- `--knn-confidence-k` — k for mean kNN distance feature (needs `--image-embedding-npz`).

OOF strongly recommended for stacking / residual / tree meta to limit leakage."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.neighbors import NearestNeighbors

from common import REPORTS_DIR, load_embedding_file

_HAS_XGB = False
_HAS_LGB = False
try:
    from xgboost import XGBRegressor

    _HAS_XGB = True
except ImportError:
    XGBRegressor = None  # type: ignore[misc, assignment]
try:
    import lightgbm as lgb

    _HAS_LGB = True
except ImportError:
    lgb = None  # type: ignore[misc, assignment]


def _rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(mean_squared_error(y_true, y_pred)))


def metrics_dict(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "rmse": _rmse(y_true, y_pred),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "r2": float(r2_score(y_true, y_pred)),
    }


def load_predictions_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"row_id": str})
    if "row_id" not in df.columns or "y_true" not in df.columns or "y_pred" not in df.columns:
        raise ValueError(f"{path} must have row_id, y_true, y_pred")
    df = df[["row_id", "y_true", "y_pred"]].copy()
    df["y_true"] = pd.to_numeric(df["y_true"], errors="coerce")
    df["y_pred"] = pd.to_numeric(df["y_pred"], errors="coerce")
    df = df.dropna(subset=["y_true", "y_pred"])
    return df.reset_index(drop=True)


def inner_join_predictions(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Join on row_id; y_true taken from first frame, must match others."""
    names = list(frames.keys())
    if not names:
        raise ValueError("No prediction frames")
    base_name = names[0]
    merged = frames[base_name][["row_id", "y_true", "y_pred"]].rename(columns={"y_pred": f"pred_{base_name}"})
    for name in names[1:]:
        other = frames[name][["row_id", "y_true", "y_pred"]].rename(
            columns={"y_true": "y_true_other", "y_pred": f"pred_{name}"}
        )
        merged = merged.merge(other[["row_id", "y_true_other", f"pred_{name}"]], on="row_id", how="inner")
        if not np.allclose(merged["y_true"].values, merged["y_true_other"].values, rtol=0, atol=1e-3):
            bad = np.abs(merged["y_true"].values - merged["y_true_other"].values) > 1e-3
            examples = merged.loc[bad, "row_id"].head(5).tolist()
            raise ValueError(f"y_true mismatch vs {name} on row_ids sample {examples}")
        merged = merged.drop(columns=["y_true_other"])
    return merged.reset_index(drop=True)


def quality_from_image_npz(
    npz_path: Path,
    train_ids: np.ndarray,
    test_ids: np.ndarray,
    atol: float,
) -> tuple[np.ndarray, np.ndarray]:
    """1.0 if image vector non-null, else 0.0 — train and test order aligned to given id lists."""
    data = load_embedding_file(npz_path)
    id_to_idx_train = {str(r): i for i, r in enumerate(data["train_ids"].astype(str))}
    id_to_idx_test = {str(r): i for i, r in enumerate(data["test_ids"].astype(str))}

    def scores(ids: np.ndarray, X: np.ndarray, lookup: dict[str, int]) -> np.ndarray:
        out = np.zeros(len(ids), dtype=np.float64)
        Xf = X.astype(np.float32)
        for i, rid in enumerate(ids.astype(str)):
            j = lookup.get(rid)
            if j is None:
                continue
            row = Xf[j]
            out[i] = 1.0 if np.any(np.abs(row) > atol) else 0.0
        return out

    train_q = scores(train_ids, data["X_train"], id_to_idx_train)
    test_q = scores(test_ids, data["X_test"], id_to_idx_test)
    return train_q, test_q


def align_embedding_rows(
    npz_path: Path,
    row_ids: np.ndarray,
    split: Literal["train", "test"],
    atol: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Rows of X aligned to row_ids; second return is mask (non-degenerate embedding)."""
    data = load_embedding_file(npz_path)
    Xt = data["X_train"].astype(np.float32) if split == "train" else data["X_test"].astype(np.float32)
    ids_arr = data["train_ids"] if split == "train" else data["test_ids"]
    lookup = {str(r): i for i, r in enumerate(ids_arr.astype(str))}
    out = np.zeros((len(row_ids), Xt.shape[1]), dtype=np.float32)
    mask = np.zeros(len(row_ids), dtype=bool)
    for i, rid in enumerate(row_ids.astype(str)):
        j = lookup.get(rid)
        if j is None:
            continue
        row = Xt[j]
        if np.any(np.abs(row) > atol):
            out[i] = row
            mask[i] = True
    return out, mask.astype(np.float64)


def confidence_features_from_image_emb(
    X: np.ndarray,
    has_emb: np.ndarray,
    X_train_ref: np.ndarray,
    has_train_ref: np.ndarray,
    knn_k: int,
) -> np.ndarray:
    """Columns: has_emb, log1p(||x||_2), mean kNN cosine distance to TRAIN nonempty rows (fallback large)."""
    n = len(X)
    norms = np.linalg.norm(X.astype(np.float64), axis=1)
    log_norm = np.log1p(norms)
    feats = np.column_stack([has_emb.astype(np.float64), log_norm])

    ref_idx = np.where(has_train_ref > 0.5)[0]
    fill = np.full(n, 10.0, dtype=np.float64)
    if len(ref_idx) < max(2, knn_k):
        return np.column_stack([feats, fill])

    X_ok = X_train_ref[ref_idx].astype(np.float64)
    X_ok = X_ok / (np.linalg.norm(X_ok, axis=1, keepdims=True) + 1e-9)
    nn = NearestNeighbors(n_neighbors=min(knn_k, len(ref_idx)), metric="cosine")
    nn.fit(X_ok)

    q = X.astype(np.float64)
    qn = np.linalg.norm(q, axis=1, keepdims=True) + 1e-9
    q_unit = q / qn
    dist, _ = nn.kneighbors(q_unit)
    mean_d = dist.mean(axis=1)
    mean_d = np.where(has_emb > 0.5, mean_d, fill)
    return np.column_stack([feats, mean_d])


def _pred_matrix(df: pd.DataFrame, cols: list[str]) -> np.ndarray:
    return np.column_stack([df[c].values.astype(np.float64) for c in cols])


def meta_feature_block(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    pred_cols: list[str],
    conf_tr: np.ndarray | None,
    conf_te: np.ndarray | None,
) -> tuple[np.ndarray, np.ndarray]:
    X_tr = _pred_matrix(train_df, pred_cols)
    X_te = _pred_matrix(test_df, pred_cols)
    if "pred_text" in pred_cols and "pred_image" in pred_cols:
        d = np.abs(train_df["pred_text"] - train_df["pred_image"]).values.astype(np.float64)
        d_te = np.abs(test_df["pred_text"] - test_df["pred_image"]).values.astype(np.float64)
        X_tr = np.column_stack([X_tr, d])
        X_te = np.column_stack([X_te, d_te])
    if conf_tr is not None and conf_te is not None:
        X_tr = np.column_stack([X_tr, conf_tr])
        X_te = np.column_stack([X_te, conf_te])
    return X_tr, X_te


def strategy_meta_gbdt(
    name: str,
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_test: np.ndarray,
    y_test: np.ndarray,
    backend: Literal["xgb", "lgbm"],
    random_state: int,
) -> tuple[dict[str, Any], np.ndarray]:
    if backend == "xgb":
        if not _HAS_XGB:
            raise RuntimeError("xgboost not installed")
        model = XGBRegressor(
            n_estimators=120,
            max_depth=3,
            learning_rate=0.06,
            subsample=0.85,
            colsample_bytree=0.9,
            reg_lambda=2.0,
            random_state=random_state,
            n_jobs=-1,
        )
        model.fit(X_train, y_train)
    else:
        if not _HAS_LGB:
            raise RuntimeError("lightgbm not installed")
        model = lgb.LGBMRegressor(
            n_estimators=200,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.85,
            colsample_bytree=0.85,
            reg_lambda=2.0,
            random_state=random_state,
            n_jobs=-1,
            verbosity=-1,
        )
        model.fit(X_train, y_train)
    p_tr = model.predict(X_train)
    p_te = model.predict(X_test)
    meta: dict[str, Any] = {
        "strategy": name,
        "backend": backend,
        "train_metrics": metrics_dict(y_train, p_tr),
        "test_metrics": metrics_dict(y_test, p_te),
    }
    return meta, p_te


def strategy_delta_image_embedding(
    y_train: np.ndarray,
    y_test: np.ndarray,
    pt_tr: np.ndarray,
    pt_te: np.ndarray,
    X_img_tr: np.ndarray,
    X_img_te: np.ndarray,
    ridge_alpha: float,
    delta_pca: int | None,
    random_state: int,
    use_gbdt: bool,
    gbdt_backend: Literal["xgb", "lgbm"],
) -> tuple[dict[str, Any], np.ndarray]:
    """ŷ = pred_text + f(image_emb); f fit on residual r = y - pred_text."""
    resid = y_train - pt_tr
    Xtr = X_img_tr.astype(np.float64)
    Xte = X_img_te.astype(np.float64)

    use_pca = delta_pca is not None and delta_pca > 0 and Xtr.shape[1] > delta_pca
    if use_pca:
        pca = PCA(n_components=min(delta_pca, Xtr.shape[0], Xtr.shape[1]), random_state=random_state)
        good = np.any(np.abs(Xtr) > 1e-12, axis=1)
        if int(good.sum()) < 10:
            good = np.ones(len(Xtr), dtype=bool)
        pca.fit(Xtr[good])
        Xtr = pca.transform(Xtr)
        Xte = pca.transform(Xte)

    name = "delta_image_embedding_ridge"
    if use_gbdt and gbdt_backend == "xgb" and _HAS_XGB:
        m: Any = XGBRegressor(
            n_estimators=80,
            max_depth=4,
            learning_rate=0.08,
            subsample=0.9,
            colsample_bytree=0.8,
            reg_lambda=1.5,
            random_state=random_state,
            n_jobs=-1,
        )
        m.fit(Xtr, resid)
        name = "delta_image_embedding_xgb"
    elif use_gbdt and gbdt_backend == "lgbm" and _HAS_LGB:
        m = lgb.LGBMRegressor(
            n_estimators=120,
            max_depth=5,
            learning_rate=0.06,
            subsample=0.9,
            colsample_bytree=0.8,
            reg_lambda=1.5,
            random_state=random_state,
            n_jobs=-1,
            verbosity=-1,
        )
        m.fit(Xtr, resid)
        name = "delta_image_embedding_lgbm"
    else:
        m = Ridge(alpha=ridge_alpha)
        m.fit(Xtr, resid)

    corr_tr = m.predict(Xtr).astype(np.float64)
    corr_te = m.predict(Xte).astype(np.float64)
    final_tr = pt_tr + corr_tr
    final_te = pt_te + corr_te
    out = {
        "strategy": name,
        "delta_pca": delta_pca,
        "ridge_alpha": ridge_alpha,
        "train_metrics": metrics_dict(y_train, final_tr),
        "test_metrics": metrics_dict(y_test, final_te),
        "mean_abs_residual_train_before": float(np.mean(np.abs(resid))),
    }
    return out, final_te


def ideal_blend_weight(y: np.ndarray, pt: np.ndarray, pi: np.ndarray) -> np.ndarray:
    """Higher w ⇒ trust text more. Soft label from absolute errors."""
    et = np.abs(y - pt)
    ei = np.abs(y - pi)
    return et / (et + ei + 1e-6)


def strategy_learned_gate(
    pt_tr: np.ndarray,
    pi_tr: np.ndarray,
    pt_te: np.ndarray,
    pi_te: np.ndarray,
    y_train: np.ndarray,
    y_test: np.ndarray,
    extras_tr: np.ndarray | None,
    extras_te: np.ndarray | None,
    ridge_alpha_gate: float,
) -> tuple[dict[str, Any], np.ndarray]:
    w_star = ideal_blend_weight(y_train, pt_tr, pi_tr).clip(0.0, 1.0)
    X_tr = np.column_stack([pt_tr, pi_tr, np.abs(pt_tr - pi_tr)])
    X_te = np.column_stack([pt_te, pi_te, np.abs(pt_te - pi_te)])
    if extras_tr is not None and extras_te is not None:
        X_tr = np.column_stack([X_tr, extras_tr])
        X_te = np.column_stack([X_te, extras_te])
    gw = Ridge(alpha=ridge_alpha_gate)
    gw.fit(X_tr, w_star)
    w_tr = gw.predict(X_tr).clip(0.0, 1.0)
    w_te = gw.predict(X_te).clip(0.0, 1.0)
    pred_tr = w_tr * pt_tr + (1.0 - w_tr) * pi_tr
    pred_te = w_te * pt_te + (1.0 - w_te) * pi_te
    meta = {
        "strategy": "learned_gate_text_image",
        "ridge_alpha": ridge_alpha_gate,
        "train_mean_w": float(w_tr.mean()),
        "test_mean_w": float(w_te.mean()),
        "train_metrics": metrics_dict(y_train, pred_tr),
        "test_metrics": metrics_dict(y_test, pred_te),
    }
    return meta, pred_te


def blend_search(
    y_train: np.ndarray,
    pt: np.ndarray,
    ps: np.ndarray,
    y_test: np.ndarray,
    pt_te: np.ndarray,
    ps_te: np.ndarray,
    name: str,
    n_grid: int = 101,
) -> dict[str, Any]:
    alphas = np.linspace(0.0, 1.0, n_grid)
    best: dict[str, Any] | None = None
    for a in alphas:
        pred = a * pt + (1.0 - a) * ps
        m = metrics_dict(y_train, pred)
        if best is None or m["mae"] < best["train_metrics"]["mae"]:
            best = {
                "strategy": "blend",
                "variant": name,
                "alpha": float(a),
                "train_metrics": m,
                "test_metrics": metrics_dict(y_test, a * pt_te + (1.0 - a) * ps_te),
            }
    assert best is not None
    return best


def gated_search(
    y_train: np.ndarray,
    pt: np.ndarray,
    ps: np.ndarray,
    qual: np.ndarray,
    y_test: np.ndarray,
    pt_te: np.ndarray,
    ps_te: np.ndarray,
    qual_te: np.ndarray,
    name: str,
    thresholds: np.ndarray | None,
    alpha_grid: int,
) -> dict[str, Any]:
    alphas = np.linspace(0.0, 1.0, alpha_grid)
    if thresholds is None:
        thresholds = np.unique(np.concatenate([[0.0], qual, [1.0]]))
    best: dict[str, Any] | None = None
    for tau in thresholds:
        for a in alphas:
            mask = qual >= tau
            pred = np.where(mask, a * pt + (1.0 - a) * ps, pt)
            m = metrics_dict(y_train, pred)
            if best is None or m["mae"] < best["train_metrics"]["mae"]:
                mask_te = qual_te >= tau
                pred_te = np.where(mask_te, a * pt_te + (1.0 - a) * ps_te, pt_te)
                best = {
                    "strategy": "gated_blend",
                    "variant": name,
                    "quality_threshold": float(tau),
                    "alpha": float(a),
                    "train_frac_using_image": float(mask.mean()),
                    "train_metrics": m,
                    "test_metrics": metrics_dict(y_test, pred_te),
                }
    assert best is not None
    return best


def strategy_stacked(
    meta_fit_df: pd.DataFrame,
    test_df: pd.DataFrame,
    pred_cols: list[str],
    y_test: np.ndarray,
    ridge_alpha: float,
    sample_weight: np.ndarray | None,
    strategy_name: str = "stacked_ridge_meta_fit",
    meta_fit_label: str = "",
) -> tuple[dict[str, Any], np.ndarray]:
    y_fit = meta_fit_df["y_true"].values.astype(np.float64)
    X_tr = np.column_stack([meta_fit_df[c].values.astype(np.float64) for c in pred_cols])
    X_te = np.column_stack([test_df[c].values.astype(np.float64) for c in pred_cols])
    model = Ridge(alpha=ridge_alpha, fit_intercept=True)
    model.fit(X_tr, y_fit, sample_weight=sample_weight)
    pred_tr = model.predict(X_tr)
    pred_te = model.predict(X_te)
    coefs = {f"coef_{pred_cols[i]}": float(model.coef_[i]) for i in range(len(pred_cols))}
    meta = {
        "strategy": strategy_name,
        "meta_fit": meta_fit_label,
        "pred_features": pred_cols,
        "ridge_alpha": ridge_alpha,
        **coefs,
        "intercept": float(model.intercept_),
        "train_metrics": metrics_dict(y_fit, pred_tr),
        "test_metrics": metrics_dict(y_test, pred_te),
    }
    return meta, pred_te


def strategy_residual(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    base_col: str,
    delta_cols: list[str],
    y_train: np.ndarray,
    y_test: np.ndarray,
    ridge_alpha: float,
) -> tuple[dict[str, Any], np.ndarray]:
    """y_hat = pred_base + Ridge(delta_features). Delta features are (pred_k - pred_base)."""
    base_tr = train_df[base_col].values.astype(np.float64)
    base_te = test_df[base_col].values.astype(np.float64)
    D_tr = np.column_stack([train_df[c].values.astype(np.float64) - base_tr for c in delta_cols])
    D_te = np.column_stack([test_df[c].values.astype(np.float64) - base_te for c in delta_cols])
    resid = y_train - base_tr
    if not delta_cols or D_tr.size == 0:
        return (
            {
                "strategy": "residual_on_text",
                "base": base_col,
                "delta_from": delta_cols,
                "ridge_alpha": ridge_alpha,
                "train_metrics": metrics_dict(y_train, base_tr),
                "test_metrics": metrics_dict(y_test, base_te),
            },
            base_te,
        )

    model = Ridge(alpha=ridge_alpha, fit_intercept=True)
    model.fit(D_tr, resid)
    corr_tr = model.predict(D_tr)
    corr_te = model.predict(D_te)
    final_tr = base_tr + corr_tr
    final_te = base_te + corr_te
    coef_dict = {f"coef_delta_{c}": float(w) for c, w in zip(delta_cols, model.coef_)}
    return (
        {
            "strategy": "residual_on_text",
            "base": base_col,
            "delta_from": delta_cols,
            "ridge_alpha": ridge_alpha,
            **coef_dict,
            "intercept_delta": float(model.intercept_),
            "train_metrics": metrics_dict(y_train, final_tr),
            "test_metrics": metrics_dict(y_test, final_te),
        },
        final_te,
    )


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Smart merge strategies for text/image predictions.")
    p.add_argument("--text-train", required=True, type=Path)
    p.add_argument("--text-test", required=True, type=Path)
    p.add_argument("--image-train", type=Path, default=None)
    p.add_argument("--image-test", type=Path, default=None)
    p.add_argument("--merged-train", type=Path, default=None)
    p.add_argument("--merged-test", type=Path, default=None)
    p.add_argument(
        "--text-train-oof",
        type=Path,
        default=None,
        help="Out-of-fold text predictions CSV for meta-learners (same columns as train).",
    )
    p.add_argument("--image-train-oof", type=Path, default=None, help="OOF image preds; required if --text-train-oof and image head used.")
    p.add_argument("--merged-train-oof", type=Path, default=None, help="OOF merged preds if merged head used.")
    p.add_argument(
        "--image-embedding-npz",
        type=Path,
        default=None,
        help="Image-only embeddings: presence mask, Δ-head, confidence (kNN) features.",
    )
    p.add_argument("--null-atol", type=float, default=1e-12)
    p.add_argument("--ridge-alpha", type=float, default=1.0)
    p.add_argument("--ridge-alpha-gate", type=float, default=1.0, help="Ridge alpha for learned w(x) gate.")
    p.add_argument("--blend-grid", type=int, default=101)
    p.add_argument("--gate-alpha-grid", type=int, default=51)
    p.add_argument("--knn-confidence-k", type=int, default=8, help="k for mean cosine kNN distance to train image embeddings.")
    p.add_argument(
        "--delta-pca-dim",
        type=int,
        default=0,
        help="If >0, PCA-project image embeddings before Δ model (recommended for dim>64).",
    )
    p.add_argument(
        "--delta-meta-gbdt",
        action="store_true",
        help="Fit XGBoost or LightGBM on image embeddings for Δ (needs --delta-meta-backend).",
    )
    p.add_argument("--delta-meta-backend", choices=["xgb", "lgbm"], default="xgb")
    p.add_argument("--meta-stack-xgb", action="store_true", help="Train small XGB meta on preds + extras.")
    p.add_argument("--meta-stack-lgbm", action="store_true", help="Train small LightGBM meta on preds + extras.")
    p.add_argument("--skip-advanced", action="store_true", help="Skip OOF/stack-GDBT/gate-on-conf/embedding-Δ extras.")
    p.add_argument("--random-state", type=int, default=42)
    p.add_argument("--report-json", type=Path, default=None)
    p.add_argument(
        "--output-predictions-csv",
        type=Path,
        default=None,
        help="Optional: write best strategy test predictions row_id,y_true,y_pred,...",
    )
    return p.parse_args()


def resolve_meta_fit_frame(
    args: argparse.Namespace,
    frames_tr: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, str]:
    """Frame used to FIT meta-learners (OOF if provided, else in-sample train preds)."""
    if args.text_train_oof is None:
        return inner_join_predictions(frames_tr), "insample_train_predictions"

    ft: dict[str, pd.DataFrame] = {"text": load_predictions_csv(Path(args.text_train_oof))}
    if frames_tr.get("image") is not None:
        if args.image_train_oof is None:
            raise ValueError("When using --text-train-oof with an image model, pass --image-train-oof.")
        ft["image"] = load_predictions_csv(Path(args.image_train_oof))
    if frames_tr.get("merged") is not None:
        if args.merged_train_oof is None:
            raise ValueError("When using --text-train-oof with a merged model, pass --merged-train-oof.")
        ft["merged"] = load_predictions_csv(Path(args.merged_train_oof))
    merged_oof = inner_join_predictions(ft)
    base = inner_join_predictions(frames_tr)
    ids_b = set(base["row_id"].astype(str))
    ids_o = set(merged_oof["row_id"].astype(str))
    if ids_b != ids_o:
        raise ValueError(
            f"OOF row_id set differs from train predictions (counts {len(ids_b)} vs {len(ids_o)}). "
            "Regenerate OOF CSVs on the same training rows."
        )
    cols = ["row_id", "y_true"] + [c for c in merged_oof.columns if c.startswith("pred_")]
    ordered = base[["row_id"]].merge(merged_oof[cols], on="row_id", how="inner")
    if len(ordered) != len(base):
        raise ValueError("OOF merge dropped rows versus train predictions.")
    return ordered, "out_of_fold_train_predictions"


def main() -> int:
    args = parse_args()
    text_tr = load_predictions_csv(args.text_train)
    text_te = load_predictions_csv(args.text_test)
    frames_tr: dict[str, pd.DataFrame] = {"text": text_tr}
    frames_te: dict[str, pd.DataFrame] = {"text": text_te}

    if args.image_train and args.image_test:
        frames_tr["image"] = load_predictions_csv(args.image_train)
        frames_te["image"] = load_predictions_csv(args.image_test)
    if args.merged_train and args.merged_test:
        frames_tr["merged"] = load_predictions_csv(args.merged_train)
        frames_te["merged"] = load_predictions_csv(args.merged_test)

    train_inner = inner_join_predictions(frames_tr)
    test_inner = inner_join_predictions(frames_te)
    cols_tr = ["row_id", "y_true"] + [c for c in train_inner.columns if c.startswith("pred_")]
    cols_te = ["row_id", "y_true"] + [c for c in test_inner.columns if c.startswith("pred_")]
    train_df = train_inner[cols_tr].copy()
    test_df = test_inner[cols_te].copy()

    pred_cols = [c for c in train_df.columns if c.startswith("pred_")]
    y_train = train_df["y_true"].values.astype(np.float64)
    y_test = test_df["y_true"].values.astype(np.float64)
    meta_fit_df, meta_fit_label = resolve_meta_fit_frame(args, frames_tr)

    results: dict[str, Any] = {
        "n_train": len(train_df),
        "n_test": len(test_df),
        "pred_sources": pred_cols,
        "meta_fit_source": meta_fit_label,
        "baselines": {},
    }

    # Baselines: single model on test
    for c in pred_cols:
        name = c.replace("pred_", "")
        results["baselines"][name] = metrics_dict(y_test, test_df[c].values.astype(np.float64))

    best_overall_name = None
    best_overall_mae = float("inf")
    best_test_pred = None

    pt_tr = train_df["pred_text"].values.astype(np.float64)
    pt_te = test_df["pred_text"].values.astype(np.float64)

    qual_tr = np.ones(len(train_df), dtype=np.float64)
    qual_te = np.ones(len(test_df), dtype=np.float64)
    if args.image_embedding_npz:
        train_ids = train_df["row_id"].values
        test_ids = test_df["row_id"].values
        qual_tr, qual_te = quality_from_image_npz(
            Path(args.image_embedding_npz),
            train_ids,
            test_ids,
            args.null_atol,
        )

    strategies_out: list[dict[str, Any]] = []
    conf_tr_fit: np.ndarray | None = None
    conf_te_arr: np.ndarray | None = None
    npz_emb = Path(args.image_embedding_npz) if args.image_embedding_npz else None
    X_img_cached_tr: np.ndarray | None = None
    X_img_cached_te: np.ndarray | None = None
    if npz_emb and npz_emb.exists():
        X_img_tr_align, mt_tr = align_embedding_rows(npz_emb, train_df["row_id"].values, "train", args.null_atol)
        X_img_te_align, mt_te = align_embedding_rows(npz_emb, test_df["row_id"].values, "test", args.null_atol)
        X_img_cached_tr, X_img_cached_te = X_img_tr_align, X_img_te_align
        mref = mt_tr.astype(np.float64)
        conf_tr_fit = confidence_features_from_image_emb(
            X_img_tr_align, mref, X_img_tr_align, mref, args.knn_confidence_k
        )
        conf_te_arr = confidence_features_from_image_emb(
            X_img_te_align, mt_te.astype(np.float64), X_img_tr_align, mref, args.knn_confidence_k
        )

    y_meta_fit = meta_fit_df["y_true"].values.astype(np.float64)

    # --- blend text + image
    if "pred_image" in train_df.columns:
        pi_tr = train_df["pred_image"].values.astype(np.float64)
        pi_te = test_df["pred_image"].values.astype(np.float64)
        b = blend_search(y_train, pt_tr, pi_tr, y_test, pt_te, pi_te, "text_image", args.blend_grid)
        strategies_out.append(b)
        if b["test_metrics"]["mae"] < best_overall_mae:
            best_overall_mae = b["test_metrics"]["mae"]
            best_overall_name = "blend_text_image"
            a = b["alpha"]
            best_test_pred = a * pt_te + (1.0 - a) * pi_te

        g = gated_search(
            y_train, pt_tr, pi_tr, qual_tr, y_test, pt_te, pi_te, qual_te, "text_image", None, args.gate_alpha_grid
        )
        strategies_out.append(g)
        if g["test_metrics"]["mae"] < best_overall_mae:
            best_overall_mae = g["test_metrics"]["mae"]
            best_overall_name = "gated_text_image"
            tau, a = g["quality_threshold"], g["alpha"]
            mask = qual_te >= tau
            best_test_pred = np.where(mask, a * pt_te + (1.0 - a) * pi_te, pt_te)

    # --- blend text + merged
    if "pred_merged" in train_df.columns:
        pm_tr = train_df["pred_merged"].values.astype(np.float64)
        pm_te = test_df["pred_merged"].values.astype(np.float64)
        b = blend_search(y_train, pt_tr, pm_tr, y_test, pt_te, pm_te, "text_merged", args.blend_grid)
        strategies_out.append(b)
        if b["test_metrics"]["mae"] < best_overall_mae:
            best_overall_mae = b["test_metrics"]["mae"]
            best_overall_name = "blend_text_merged"
            a = b["alpha"]
            best_test_pred = a * pt_te + (1.0 - a) * pm_te

        g = gated_search(
            y_train,
            pt_tr,
            pm_tr,
            qual_tr,
            y_test,
            pt_te,
            pm_te,
            qual_te,
            "text_merged",
            None,
            args.gate_alpha_grid,
        )
        strategies_out.append(g)
        if g["test_metrics"]["mae"] < best_overall_mae:
            best_overall_mae = g["test_metrics"]["mae"]
            best_overall_name = "gated_text_merged"
            tau, a = g["quality_threshold"], g["alpha"]
            mask = qual_te >= tau
            best_test_pred = np.where(mask, a * pt_te + (1.0 - a) * pm_te, pt_te)

    # --- stacked Ridge (fit on meta_fit_df: OOF or in-sample preds)
    if len(pred_cols) >= 2:
        st, stacked_te = strategy_stacked(
            meta_fit_df,
            test_df,
            pred_cols,
            y_test,
            args.ridge_alpha,
            sample_weight=None,
            strategy_name="stacked_ridge_meta_fit",
            meta_fit_label=meta_fit_label,
        )
        strategies_out.append(st)
        if st["test_metrics"]["mae"] < best_overall_mae:
            best_overall_mae = st["test_metrics"]["mae"]
            best_overall_name = str(st["strategy"])
            best_test_pred = stacked_te

        weights = qual_tr.astype(np.float64)
        weights = np.clip(weights + 1e-3, 0.05, 1.0)
        st_q, pq = strategy_stacked(
            meta_fit_df,
            test_df,
            pred_cols,
            y_test,
            args.ridge_alpha,
            weights,
            strategy_name="stacked_ridge_quality_weight_meta_fit",
            meta_fit_label=meta_fit_label,
        )
        strategies_out.append(st_q)
        if st_q["test_metrics"]["mae"] < best_overall_mae:
            best_overall_mae = st_q["test_metrics"]["mae"]
            best_overall_name = str(st_q["strategy"])
            best_test_pred = pq

    # --- residual on (pred − pred_text) deltas; fit targets use meta_fit_df
    if "pred_image" in pred_cols:
        delta_cols = [c for c in pred_cols if c != "pred_text"]
        rs, pred_res_te = strategy_residual(
            meta_fit_df,
            test_df,
            "pred_text",
            delta_cols,
            y_meta_fit,
            y_test,
            args.ridge_alpha,
        )
        strategies_out.append(rs)
        if rs["test_metrics"]["mae"] < best_overall_mae:
            best_overall_mae = rs["test_metrics"]["mae"]
            best_overall_name = str(rs["strategy"])
            best_test_pred = pred_res_te

    # --- advanced: nonlinear meta (preds + confidence when npz provided)
    if (
        not args.skip_advanced
        and len(pred_cols) >= 2
        and (args.meta_stack_xgb or args.meta_stack_lgbm)
    ):
        X_tr_meta, X_te_meta = meta_feature_block(meta_fit_df, test_df, pred_cols, conf_tr_fit, conf_te_arr)
        y_fit_vec = meta_fit_df["y_true"].values.astype(np.float64)

        if args.meta_stack_xgb:
            try:
                mxgb, px = strategy_meta_gbdt(
                    "meta_stack_xgb",
                    X_tr_meta,
                    y_fit_vec,
                    X_te_meta,
                    y_test,
                    "xgb",
                    args.random_state,
                )
                mxgb["meta_fit"] = meta_fit_label
                strategies_out.append(mxgb)
                if mxgb["test_metrics"]["mae"] < best_overall_mae:
                    best_overall_mae = mxgb["test_metrics"]["mae"]
                    best_overall_name = mxgb["strategy"]
                    best_test_pred = px
            except RuntimeError as e:
                print(f"Skip meta XGB: {e}", file=sys.stderr)

        if args.meta_stack_lgbm:
            try:
                ml, pl = strategy_meta_gbdt(
                    "meta_stack_lgbm",
                    X_tr_meta,
                    y_fit_vec,
                    X_te_meta,
                    y_test,
                    "lgbm",
                    args.random_state,
                )
                ml["meta_fit"] = meta_fit_label
                strategies_out.append(ml)
                if ml["test_metrics"]["mae"] < best_overall_mae:
                    best_overall_mae = ml["test_metrics"]["mae"]
                    best_overall_name = ml["strategy"]
                    best_test_pred = pl
            except RuntimeError as e:
                print(f"Skip meta LightGBM: {e}", file=sys.stderr)

    if (
        not args.skip_advanced
        and X_img_cached_tr is not None
        and X_img_cached_te is not None
        and "pred_image" in pred_cols
    ):
        X_img_tr_d, X_img_te_d = X_img_cached_tr, X_img_cached_te
        pt_m_tr = meta_fit_df["pred_text"].values.astype(np.float64)
        delta_pca_dim = args.delta_pca_dim if args.delta_pca_dim > 0 else None
        ddelta, pte_d = strategy_delta_image_embedding(
            y_meta_fit,
            y_test,
            pt_m_tr,
            pt_te,
            X_img_tr_d,
            X_img_te_d,
            args.ridge_alpha,
            delta_pca_dim,
            args.random_state,
            args.delta_meta_gbdt,
            args.delta_meta_backend,
        )
        ddelta["meta_fit"] = meta_fit_label
        strategies_out.append(ddelta)
        if ddelta["test_metrics"]["mae"] < best_overall_mae:
            best_overall_mae = ddelta["test_metrics"]["mae"]
            best_overall_name = str(ddelta["strategy"])
            best_test_pred = pte_d

    if not args.skip_advanced and "pred_image" in train_df.columns:
        lg, plg = strategy_learned_gate(
            meta_fit_df["pred_text"].values.astype(np.float64),
            meta_fit_df["pred_image"].values.astype(np.float64),
            pt_te,
            test_df["pred_image"].values.astype(np.float64),
            y_meta_fit,
            y_test,
            conf_tr_fit,
            conf_te_arr,
            args.ridge_alpha_gate,
        )
        lg["meta_fit"] = meta_fit_label
        strategies_out.append(lg)
        if lg["test_metrics"]["mae"] < best_overall_mae:
            best_overall_mae = lg["test_metrics"]["mae"]
            best_overall_name = str(lg["strategy"])
            best_test_pred = plg

    results["strategies"] = strategies_out
    if best_test_pred is None:
        best_overall_name = "text_only_baseline"
        best_test_pred = pt_te.copy()
        best_overall_mae = metrics_dict(y_test, best_test_pred)["mae"]

    results["best_by_test_mae"] = {
        "name": best_overall_name,
        "mae": best_overall_mae,
        "metrics": metrics_dict(y_test, best_test_pred) if best_test_pred is not None else None,
    }

    stamp = datetime.now(timezone.utc).isoformat()
    results["computed_at"] = stamp

    out_path = args.report_json
    if out_path is None:
        out_path = REPORTS_DIR / f"smart_merge_{stamp.replace(':', '-')}.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as fh:
        json.dump(results, fh, indent=2)
    print(f"Saved report: {out_path}", file=sys.stderr)

    print("\n=== Baselines (test) ===")
    for k, v in results["baselines"].items():
        print(f"  {k}: MAE={v['mae']:.4f} RMSE={v['rmse']:.4f} R2={v['r2']:.4f}")
    print("\n=== Strategies (test MAE / best hyperparams summary) ===")
    for s in strategies_out:
        name = f"{s.get('strategy')} {s.get('variant', '')}".strip()
        te = s["test_metrics"]
        extra = ""
        if "alpha" in s:
            extra += f" alpha={s['alpha']:.4f}"
        if "quality_threshold" in s:
            extra += f" tau={s['quality_threshold']}"
        if s.get("meta_fit"):
            extra += f" fit={s['meta_fit']}"
        print(f"  {name}: MAE={te['mae']:.4f} RMSE={te['rmse']:.4f}{extra}")

    bo = results["best_by_test_mae"]
    print(f"\nBest on test by MAE: {bo['name']} MAE={bo['metrics']['mae']:.4f}" if bo["metrics"] else "\nNo strategy beat baselines.")

    if args.output_predictions_csv is not None and best_test_pred is not None:
        out_csv = Path(args.output_predictions_csv)
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(
            {
                "row_id": test_df["row_id"].values,
                "y_true": y_test,
                "y_pred": best_test_pred.astype(np.float64),
                "strategy": best_overall_name or "",
            }
        ).to_csv(out_csv, index=False)
        print(f"Wrote blended predictions: {out_csv}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
