#!/usr/bin/env python3
"""Merge multiple saved embedding files into one concatenated feature file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from common import EMBEDDINGS_DIR, load_embedding_file


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Concatenate aligned embedding .npz files.")
    parser.add_argument("inputs", nargs="+", help="Input embedding .npz files")
    parser.add_argument("--output", required=True, help="Output merged .npz file")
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


def assert_same(base: dict[str, Any], other: dict[str, Any], input_path: str) -> None:
    for key in ("train_ids", "test_ids"):
        if not np.array_equal(base[key].astype(str), other[key].astype(str)):
            raise ValueError(f"{input_path} is not row-aligned for {key}")
    for key in ("y_train", "y_test"):
        if not np.allclose(base[key].astype(float), other[key].astype(float)):
            raise ValueError(f"{input_path} has different target values for {key}")


def main() -> int:
    args = parse_args()
    inputs = [Path(path) for path in args.inputs]
    output = Path(args.output)
    if not output.is_absolute():
        output = EMBEDDINGS_DIR / output

    loaded = [load_embedding_file(path) for path in inputs]
    base = loaded[0]
    for path, data in zip(inputs[1:], loaded[1:]):
        assert_same(base, data, str(path))

    X_train = np.hstack([data["X_train"].astype(np.float32) for data in loaded]).astype(np.float32)
    X_test = np.hstack([data["X_test"].astype(np.float32) for data in loaded]).astype(np.float32)
    metadata = {
        "kind": "merged",
        "input_files": [str(path) for path in inputs],
        "input_metadata": [metadata_from(data) for data in loaded],
        "train_shape": list(X_train.shape),
        "test_shape": list(X_test.shape),
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output,
        X_train=X_train,
        y_train=base["y_train"],
        train_ids=base["train_ids"],
        train_texts=base["train_texts"],
        X_test=X_test,
        y_test=base["y_test"],
        test_ids=base["test_ids"],
        test_texts=base["test_texts"],
        metadata=json.dumps(metadata, indent=2, sort_keys=True),
    )
    print(f"Merged {len(inputs)} files into {output}", file=sys.stderr)
    print(f"Train shape: {X_train.shape} | Test shape: {X_test.shape}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
