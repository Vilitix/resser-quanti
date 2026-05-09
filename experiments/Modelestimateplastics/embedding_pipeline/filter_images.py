#!/usr/bin/env python3
"""Automatic filtering helpers for noisy image/label rows with HTML review."""

from __future__ import annotations

import argparse
import html
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from PIL import Image, ImageFile, UnidentifiedImageError
from sklearn.ensemble import RandomForestRegressor

from common import DEFAULT_WEIGHTS_IMAGE_ROOT, REPORTS_DIR, load_embedding_dataset, resolve_image_path

ImageFile.LOAD_TRUNCATED_IMAGES = True
SCRIPT_DIR = Path(__file__).resolve().parent
DROPPED_IMAGES_DIR = SCRIPT_DIR / "dropped_images"
DEFAULT_REPORT_CSV = REPORTS_DIR / "filter_images_candidates.csv"
DEFAULT_REPORT_HTML = REPORTS_DIR / "filter_images_review.html"
DEFAULT_DROP_IDS = REPORTS_DIR / "filter_images_confirm_ids.txt"
DEFAULT_DROPPED_MANIFEST = REPORTS_DIR / "filter_images_dropped_manifest.csv"


@dataclass
class FilterConfig:
    min_weight_g: float = 0.01
    max_weight_g: float = 5000.0
    outlier_mad_threshold: float = 5.0
    entropy_threshold: float = 3.0
    residual_drop_fraction: float = 0.10
    random_seed: int = 42


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Filter noisy rows and review candidate drops.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan = subparsers.add_parser("scan", help="Run automatic filters and generate HTML review.")
    scan.add_argument("--mongo-uri", default=None, help="Mongo URI override.")
    scan.add_argument("--image-root", default=str(DEFAULT_WEIGHTS_IMAGE_ROOT), help="Directory containing images.")
    scan.add_argument("--max-docs", type=int, default=None, help="Optional cap on loaded docs.")
    scan.add_argument("--split", choices=["train", "test"], default="train", help="Dataset split to scan.")
    scan.add_argument("--csv-output", default=str(DEFAULT_REPORT_CSV), help="Output CSV with filter reasons.")
    scan.add_argument("--html-output", default=str(DEFAULT_REPORT_HTML), help="Output HTML review file.")
    scan.add_argument("--min-weight-g", type=float, default=0.01)
    scan.add_argument("--max-weight-g", type=float, default=5000.0)
    scan.add_argument("--outlier-mad-threshold", type=float, default=5.0)
    scan.add_argument("--entropy-threshold", type=float, default=3.0)
    scan.add_argument("--residual-drop-fraction", type=float, default=0.10)
    scan.add_argument(
        "--residuals-csv",
        default=None,
        help="Optional XGBoost predictions CSV with row_id and abs_error to drive top residuals.",
    )

    confirm = subparsers.add_parser("confirm", help="Copy confirmed dropped images to dropped_images folder.")
    confirm.add_argument("--csv-input", default=str(DEFAULT_REPORT_CSV), help="CSV produced by scan command.")
    confirm.add_argument(
        "--ids-file",
        default=str(DEFAULT_DROP_IDS),
        help="Text file containing one row_id per line to drop.",
    )
    confirm.add_argument(
        "--drop-all-suggested",
        action="store_true",
        help="Drop all rows where suggested_drop == 1 without reading ids file.",
    )
    confirm.add_argument(
        "--dropped-dir",
        default=str(DROPPED_IMAGES_DIR),
        help="Directory where dropped images are copied.",
    )
    confirm.add_argument(
        "--manifest-output",
        default=str(DEFAULT_DROPPED_MANIFEST),
        help="CSV manifest of actually copied drops.",
    )
    return parser.parse_args()


def weight_sanity_filter(df: pd.DataFrame, min_weight_g: float, max_weight_g: float) -> pd.Series:
    y = pd.to_numeric(df["plastic_weight_g"], errors="coerce")
    return y.notna() & (y >= min_weight_g) & (y <= max_weight_g)


def outliers_detection(df: pd.DataFrame, threshold: float) -> pd.Series:
    y = pd.to_numeric(df["plastic_weight_g"], errors="coerce").values.astype(float)
    median = np.nanmedian(y)
    mad = np.nanmedian(np.abs(y - median))
    scaled = np.abs(y - median) / (1.4826 * mad + 1e-9)
    return pd.Series(scaled <= threshold, index=df.index)


def image_entropy(path: Path) -> float:
    with Image.open(path) as image:
        gray = image.convert("L")
        histogram = np.asarray(gray.histogram(), dtype=np.float64)
        total = histogram.sum()
        if total <= 0:
            return 0.0
        probs = histogram / total
        probs = probs[probs > 0]
        return float(-(probs * np.log2(probs)).sum())


def unreadable_or_low_entropy_filter(df: pd.DataFrame, entropy_threshold: float) -> tuple[pd.Series, list[float], list[str]]:
    keep_mask: list[bool] = []
    entropies: list[float] = []
    reasons: list[str] = []

    for _, row in df.iterrows():
        image_path = row.get("resolved_image_path", "")
        if not image_path:
            # Missing image is not considered a drop criterion here.
            keep_mask.append(True)
            entropies.append(0.0)
            reasons.append("")
            continue

        path = Path(str(image_path))
        if not path.exists():
            # Missing image is not considered a drop criterion here.
            keep_mask.append(True)
            entropies.append(0.0)
            reasons.append("")
            continue

        try:
            ent = image_entropy(path)
        except (OSError, ValueError, UnidentifiedImageError):
            keep_mask.append(False)
            entropies.append(0.0)
            reasons.append("unreadable_image")
            continue

        if ent < entropy_threshold:
            keep_mask.append(False)
            entropies.append(ent)
            reasons.append("low_entropy")
        else:
            keep_mask.append(True)
            entropies.append(ent)
            reasons.append("")

    return pd.Series(keep_mask, index=df.index), entropies, reasons


def _make_residual_features(df: pd.DataFrame) -> np.ndarray:
    numeric_cols = []
    for col in df.columns:
        if col in {"plastic_weight_g"}:
            continue
        if pd.api.types.is_numeric_dtype(df[col]):
            numeric_cols.append(col)
    if not numeric_cols:
        return np.zeros((len(df), 1), dtype=np.float32)
    X = df[numeric_cols].replace([np.inf, -np.inf], np.nan).fillna(0.0).values.astype(np.float32)
    return X


def drop_top_ten_residual(df: pd.DataFrame, fraction: float, random_seed: int) -> tuple[pd.Series, np.ndarray]:
    y = pd.to_numeric(df["plastic_weight_g"], errors="coerce").fillna(0.0).values.astype(np.float32)
    if len(df) < 30:
        return pd.Series([True] * len(df), index=df.index), np.zeros(len(df), dtype=np.float32)

    X = _make_residual_features(df)
    model = RandomForestRegressor(
        n_estimators=300,
        max_depth=None,
        min_samples_leaf=2,
        n_jobs=-1,
        random_state=random_seed,
    )
    model.fit(X, y)
    pred = model.predict(X)
    residuals = np.abs(y - pred)

    drop_n = max(1, int(round(len(df) * fraction)))
    order = np.argsort(residuals)[::-1]
    drop_idx = set(order[:drop_n].tolist())
    keep = np.array([i not in drop_idx for i in range(len(df))], dtype=bool)
    return pd.Series(keep, index=df.index), residuals


def drop_top_ten_residual_from_csv(df: pd.DataFrame, residuals_csv: Path, fraction: float) -> tuple[pd.Series, np.ndarray]:
    pred_df = pd.read_csv(residuals_csv)
    if "row_id" not in pred_df.columns:
        raise ValueError(f"{residuals_csv} must contain a row_id column.")
    if "abs_error" in pred_df.columns:
        pred_df["residual_abs"] = pd.to_numeric(pred_df["abs_error"], errors="coerce")
    elif {"y_true", "y_pred"}.issubset(pred_df.columns):
        pred_df["residual_abs"] = np.abs(
            pd.to_numeric(pred_df["y_pred"], errors="coerce") - pd.to_numeric(pred_df["y_true"], errors="coerce")
        )
    else:
        raise ValueError(f"{residuals_csv} must contain abs_error or both y_true/y_pred.")

    pred_df["row_id"] = pred_df["row_id"].astype(str)
    residual_map = pred_df.dropna(subset=["residual_abs"]).set_index("row_id")["residual_abs"].to_dict()
    residuals = np.array([float(residual_map.get(str(rid), 0.0)) for rid in df["row_id"].astype(str)], dtype=np.float32)

    matched = int((residuals > 0).sum())
    if matched == 0:
        raise ValueError(f"No row_id from {residuals_csv} matched current dataset split.")

    drop_n = max(1, int(round(len(df) * fraction)))
    order = np.argsort(residuals)[::-1]
    drop_idx = set(order[:drop_n].tolist())
    keep = np.array([i not in drop_idx for i in range(len(df))], dtype=bool)
    return pd.Series(keep, index=df.index), residuals


def _resolve_paths(df: pd.DataFrame, image_root: Path) -> pd.DataFrame:
    frame = df.copy()
    resolved = []
    for _, row in frame.iterrows():
        path = resolve_image_path(image_root, row)
        resolved.append(str(path) if path else "")
    frame["resolved_image_path"] = resolved
    return frame


def _collect_reasons(row: pd.Series) -> str:
    # Exclude no-image rows from drop candidacy in this image-focused workflow.
    if not str(row.get("resolved_image_path", "")).strip():
        return ""
    reasons = []
    if not bool(row["keep_weight_sanity"]):
        reasons.append("weight_sanity")
    if not bool(row["keep_outlier"]):
        reasons.append("outlier")
    if not bool(row["keep_image_readable_entropy"]):
        reasons.append(str(row["image_issue_reason"] or "image_quality"))
    if not bool(row["keep_residual"]):
        reasons.append("top_residual")
    return ",".join(reasons)


def _build_review_html(df: pd.DataFrame, html_output: Path) -> None:
    rows = []
    for _, row in df[df["suggested_drop"] == 1].sort_values("residual_abs", ascending=False).iterrows():
        rid = html.escape(str(row["row_id"]))
        weight = float(row["plastic_weight_g"])
        entropy = float(row["entropy"])
        residual = float(row["residual_abs"])
        reason = html.escape(str(row["drop_reasons"]))
        image_path = str(row["resolved_image_path"])
        image_tag = (
            f'<img src="file://{html.escape(image_path)}" alt="{rid}" loading="lazy"/>'
            if image_path
            else '<div class="missing">no image</div>'
        )
        rows.append(
            "<article class='card'>"
            f"<h3>{rid}</h3>"
            f"{image_tag}"
            f"<p><strong>weight_g:</strong> {weight:.3f}</p>"
            f"<p><strong>entropy:</strong> {entropy:.3f}</p>"
            f"<p><strong>residual:</strong> {residual:.3f}</p>"
            f"<p><strong>reasons:</strong> {reason}</p>"
            f"<p><strong>image_path:</strong> {html.escape(image_path)}</p>"
            "</article>"
        )

    body = "\n".join(rows) if rows else "<p>No suggested drops.</p>"
    content = f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>Filter Images Review</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 24px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 16px; }}
    .card {{ border: 1px solid #ddd; border-radius: 8px; padding: 12px; }}
    img {{ width: 100%; max-height: 250px; object-fit: contain; background: #f7f7f7; }}
    .missing {{ height: 180px; display: flex; align-items: center; justify-content: center; background: #f7f7f7; color: #666; }}
    p {{ margin: 4px 0; word-break: break-word; }}
  </style>
</head>
<body>
  <h1>Suggested drops for manual confirmation</h1>
  <p>Review rows below, then put approved row_id values into the ids file (one per line) and run confirm.</p>
  <section class="grid">
    {body}
  </section>
</body>
</html>
"""
    html_output.parent.mkdir(parents=True, exist_ok=True)
    html_output.write_text(content, encoding="utf-8")


def run_scan(args: argparse.Namespace) -> int:
    cfg = FilterConfig(
        min_weight_g=args.min_weight_g,
        max_weight_g=args.max_weight_g,
        outlier_mad_threshold=args.outlier_mad_threshold,
        entropy_threshold=args.entropy_threshold,
        residual_drop_fraction=args.residual_drop_fraction,
    )
    dataset = load_embedding_dataset(
        mongo_uri=args.mongo_uri,
        image_root=args.image_root,
        max_docs=args.max_docs,
    )
    base_df = dataset.df_train if args.split == "train" else dataset.df_test
    df = _resolve_paths(base_df.copy(), dataset.image_root)

    df["keep_weight_sanity"] = weight_sanity_filter(df, cfg.min_weight_g, cfg.max_weight_g)
    df["keep_outlier"] = outliers_detection(df, cfg.outlier_mad_threshold)
    image_keep, entropies, image_reason = unreadable_or_low_entropy_filter(df, cfg.entropy_threshold)
    df["keep_image_readable_entropy"] = image_keep
    df["entropy"] = entropies
    df["image_issue_reason"] = image_reason

    if args.residuals_csv:
        residual_csv_path = Path(args.residuals_csv)
        residual_keep, residual_abs = drop_top_ten_residual_from_csv(df, residual_csv_path, cfg.residual_drop_fraction)
        print(f"Residual source: {residual_csv_path}", file=sys.stderr)
    else:
        residual_keep, residual_abs = drop_top_ten_residual(df, cfg.residual_drop_fraction, cfg.random_seed)
        print("Residual source: internal_random_forest_proxy", file=sys.stderr)
    df["keep_residual"] = residual_keep
    df["residual_abs"] = residual_abs

    df["drop_reasons"] = df.apply(_collect_reasons, axis=1)
    df["suggested_drop"] = (df["drop_reasons"] != "").astype(int)
    df["sample_weight"] = np.where(df["suggested_drop"] == 1, 0.25, 1.0)

    csv_output = Path(args.csv_output)
    csv_output.parent.mkdir(parents=True, exist_ok=True)
    keep_cols = [
        "row_id",
        "plastic_weight_g",
        "resolved_image_path",
        "entropy",
        "residual_abs",
        "keep_weight_sanity",
        "keep_outlier",
        "keep_image_readable_entropy",
        "keep_residual",
        "drop_reasons",
        "suggested_drop",
        "sample_weight",
    ]
    df[keep_cols].to_csv(csv_output, index=False)

    html_output = Path(args.html_output)
    _build_review_html(df[keep_cols], html_output)

    suggested = int(df["suggested_drop"].sum())
    print(f"Wrote candidate CSV: {csv_output}", file=sys.stderr)
    print(f"Wrote HTML review: {html_output}", file=sys.stderr)
    print(f"Scan split: {args.split}", file=sys.stderr)
    print(f"Suggested drops: {suggested}/{len(df)}", file=sys.stderr)
    print(
        f"Next: create ids file (default {DEFAULT_DROP_IDS}) with one approved row_id per line, then run confirm.",
        file=sys.stderr,
    )
    return 0


def _load_confirm_ids(ids_file: Path) -> set[str]:
    if not ids_file.exists():
        return set()
    lines = ids_file.read_text(encoding="utf-8").splitlines()
    return {line.strip() for line in lines if line.strip() and not line.strip().startswith("#")}


def run_confirm(args: argparse.Namespace) -> int:
    csv_input = Path(args.csv_input)
    if not csv_input.exists():
        raise FileNotFoundError(f"CSV input not found: {csv_input}")
    df = pd.read_csv(csv_input)
    df["row_id"] = df["row_id"].astype(str)

    if args.drop_all_suggested:
        selected = set(df[df["suggested_drop"] == 1]["row_id"].astype(str).tolist())
    else:
        selected = _load_confirm_ids(Path(args.ids_file))
    if not selected:
        print("No row_id selected for dropping. Nothing to do.", file=sys.stderr)
        return 0

    dropped_dir = Path(args.dropped_dir)
    dropped_dir.mkdir(parents=True, exist_ok=True)

    rows = df[df["row_id"].isin(selected)].copy()
    copied = 0
    manifests: list[dict[str, Any]] = []
    for _, row in rows.iterrows():
        src = Path(str(row["resolved_image_path"])) if isinstance(row["resolved_image_path"], str) else Path("")
        if not src.exists():
            manifests.append(
                {"row_id": row["row_id"], "status": "missing_source", "source": str(src), "destination": ""}
            )
            continue
        dst = dropped_dir / f"{row['row_id']}{src.suffix.lower()}"
        try:
            shutil.copy2(src, dst)
            copied += 1
            manifests.append({"row_id": row["row_id"], "status": "copied", "source": str(src), "destination": str(dst)})
        except OSError as exc:
            manifests.append(
                {"row_id": row["row_id"], "status": f"copy_error:{exc}", "source": str(src), "destination": str(dst)}
            )

    manifest_output = Path(args.manifest_output)
    manifest_output.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(manifests).to_csv(manifest_output, index=False)
    print(f"Copied {copied} dropped images into {dropped_dir}", file=sys.stderr)
    print(f"Wrote drop manifest: {manifest_output}", file=sys.stderr)
    return 0


def main() -> int:
    args = parse_args()
    if args.command == "scan":
        return run_scan(args)
    if args.command == "confirm":
        return run_confirm(args)
    raise ValueError(f"Unknown command: {args.command}")


if __name__ == "__main__":
    raise SystemExit(main())
