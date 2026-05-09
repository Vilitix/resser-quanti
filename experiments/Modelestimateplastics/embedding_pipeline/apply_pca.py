#!/usr/bin/env python3
"""Apply PCA to a saved embedding file for fast experimentation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.decomposition import PCA

from common import EMBEDDINGS_DIR, load_embedding_file


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Apply PCA to embedding .npz files.")
    parser.add_argument("input_file", help="Input embedding .npz file")
    parser.add_argument("--output", required=True, help="Output .npz file path (absolute or under embeddings/)")
    parser.add_argument("--n-components", type=int, default=128, help="PCA components to keep")
    parser.add_argument("--whiten", action="store_true", help="Enable PCA whitening")
    parser.add_argument(
        "--svd-solver",
        default="auto",
        choices=["auto", "full", "covariance_eigh", "arpack", "randomized"],
        help="PCA SVD solver",
    )
    parser.add_argument(
        "--target",
        default="all",
        choices=["all", "left", "right"],
        help="Which block to PCA: all features, left block, or right block",
    )
    parser.add_argument(
        "--split-dim",
        type=int,
        default=None,
        help="Required when target is left/right. Split index between blocks.",
    )
    return parser.parse_args()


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


def resolve_output(path_str: str) -> Path:
    out = Path(path_str)
    if out.is_absolute():
        return out
    return EMBEDDINGS_DIR / out


def run_pca(train: np.ndarray, test: np.ndarray, args: argparse.Namespace) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    if args.n_components <= 0:
        raise ValueError("--n-components must be > 0")

    if args.target == "all":
        pca = PCA(n_components=args.n_components, whiten=args.whiten, svd_solver=args.svd_solver, random_state=42)
        train_out = pca.fit_transform(train)
        test_out = pca.transform(test)
        meta = {
            "target": "all",
            "split_dim": None,
            "explained_variance_ratio_sum": float(np.sum(pca.explained_variance_ratio_)),
        }
        return train_out.astype(np.float32), test_out.astype(np.float32), meta

    if args.split_dim is None:
        raise ValueError("--split-dim is required when --target is left/right")
    split = int(args.split_dim)
    if split <= 0 or split >= train.shape[1]:
        raise ValueError(f"--split-dim must be in [1, {train.shape[1]-1}]")

    if args.target == "left":
        train_part, train_keep = train[:, :split], train[:, split:]
        test_part, test_keep = test[:, :split], test[:, split:]
    else:
        train_part, train_keep = train[:, split:], train[:, :split]
        test_part, test_keep = test[:, split:], test[:, :split]

    pca = PCA(n_components=args.n_components, whiten=args.whiten, svd_solver=args.svd_solver, random_state=42)
    train_part_pca = pca.fit_transform(train_part)
    test_part_pca = pca.transform(test_part)

    if args.target == "left":
        train_out = np.hstack([train_part_pca, train_keep])
        test_out = np.hstack([test_part_pca, test_keep])
    else:
        train_out = np.hstack([train_keep, train_part_pca])
        test_out = np.hstack([test_keep, test_part_pca])

    meta = {
        "target": args.target,
        "split_dim": split,
        "explained_variance_ratio_sum": float(np.sum(pca.explained_variance_ratio_)),
    }
    return train_out.astype(np.float32), test_out.astype(np.float32), meta


def main() -> int:
    args = parse_args()
    input_file = Path(args.input_file)
    output_file = resolve_output(args.output)

    data = load_embedding_file(input_file)
    X_train = data["X_train"].astype(np.float32)
    X_test = data["X_test"].astype(np.float32)
    X_train_pca, X_test_pca, pca_meta = run_pca(X_train, X_test, args)

    previous_meta = metadata_from(data)
    metadata = {
        "kind": "pca_transformed",
        "source_file": str(input_file),
        "source_metadata": previous_meta,
        "pca": {
            "n_components": args.n_components,
            "whiten": bool(args.whiten),
            "svd_solver": args.svd_solver,
            **pca_meta,
        },
        "train_shape": list(X_train_pca.shape),
        "test_shape": list(X_test_pca.shape),
    }

    output_file.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output_file,
        X_train=X_train_pca,
        y_train=data["y_train"],
        train_ids=data["train_ids"],
        train_texts=data["train_texts"],
        X_test=X_test_pca,
        y_test=data["y_test"],
        test_ids=data["test_ids"],
        test_texts=data["test_texts"],
        metadata=json.dumps(metadata, indent=2, sort_keys=True),
    )
    print(f"Saved PCA embeddings to {output_file}", file=sys.stderr)
    print(f"Train shape: {X_train_pca.shape} | Test shape: {X_test_pca.shape}", file=sys.stderr)
    print(f"Explained variance sum: {metadata['pca']['explained_variance_ratio_sum']:.4f}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
