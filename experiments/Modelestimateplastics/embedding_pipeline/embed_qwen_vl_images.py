#!/usr/bin/env python3
"""Generate Qwen3-VL image embeddings for packaging photos.

By default this is image-only so it complements the stronger Qwen3 text encoder.
Use --include-text only when you explicitly want Qwen-VL text+image embeddings.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sentence_transformers import SentenceTransformer

from common import (
    DEFAULT_IMAGE_ROOT,
    DEFAULT_WEIGHTS_IMAGE_ROOT,
    MONGO_URI,
    embedding_path,
    image_paths_for_frame,
    load_embedding_dataset,
    save_embedding_file,
)

DEFAULT_MODEL = "Qwen/Qwen3-VL-Embedding-2B"
DEFAULT_PROMPT = "Represent the packaging image for estimating plastic packaging material, shape, size, rigidity, and weight."


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate Qwen3-VL image embeddings.")
    parser.add_argument("--mongo-uri", default=MONGO_URI)
    parser.add_argument("--image-root", default=str(DEFAULT_WEIGHTS_IMAGE_ROOT))
    parser.add_argument("--max-docs", type=int, default=None)
    parser.add_argument("--model-path", default=DEFAULT_MODEL)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--prompt", default=DEFAULT_PROMPT)
    parser.add_argument("--include-text", action="store_true", help="Embed image plus metadata text instead of image only")
    parser.add_argument("--output", default=None)
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def build_inputs(paths: list[str], texts: list[str], include_text: bool) -> list[dict[str, str] | None]:
    inputs: list[dict[str, str] | None] = []
    for path, text in zip(paths, texts):
        if not path:
            inputs.append(None)
        elif include_text:
            inputs.append({"image": path, "text": text})
        else:
            inputs.append({"image": path})
    return inputs


def embed_inputs(
    model: SentenceTransformer,
    inputs: list[dict[str, str] | None],
    prompt: str,
    batch_size: int,
    embedding_dim: int,
) -> np.ndarray:
    vectors: list[np.ndarray] = []
    batch_size = max(1, batch_size)
    next_report = 50
    for start in range(0, len(inputs), batch_size):
        end = min(start + batch_size, len(inputs))
        batch_inputs = inputs[start:end]
        valid_positions = [idx for idx, item in enumerate(batch_inputs) if item is not None]
        batch_vectors = np.zeros((len(batch_inputs), embedding_dim), dtype=np.float32)
        if valid_positions:
            valid_inputs = [batch_inputs[idx] for idx in valid_positions]
            embeddings = model.encode(valid_inputs, prompt=prompt, normalize_embeddings=True)
            embeddings = np.asarray(embeddings, dtype=np.float32)
            for local_idx, vector in zip(valid_positions, embeddings):
                batch_vectors[local_idx] = vector
        vectors.append(batch_vectors)
        if end >= next_report or end == len(inputs):
            print(f"Embedded Qwen-VL rows {end}/{len(inputs)}", file=sys.stderr)
            while next_report <= end:
                next_report += 50
    return np.vstack(vectors).astype(np.float32)


def main() -> int:
    args = parse_args()
    name = "qwen_vl_text_image" if args.include_text else "qwen_vl_image"
    output = Path(args.output) if args.output else embedding_path(name, args.model_path)
    if output.exists() and not args.force:
        print(f"Embeddings already exist: {output}", file=sys.stderr)
        return 0

    dataset = load_embedding_dataset(
        mongo_uri=args.mongo_uri,
        image_root=args.image_root,
        max_docs=args.max_docs,
    )
    model = SentenceTransformer(args.model_path)
    if hasattr(model, "get_embedding_dimension"):
        embedding_dim = int(model.get_embedding_dimension() or 2048)
    else:
        embedding_dim = int(model.get_sentence_embedding_dimension() or 2048)

    try:
        train_paths = image_paths_for_frame(dataset.df_train, dataset.image_root, fallback_roots=[DEFAULT_IMAGE_ROOT])
        test_paths = image_paths_for_frame(dataset.df_test, DEFAULT_IMAGE_ROOT, fallback_roots=[dataset.image_root])
    except TypeError:
        # Backward compatibility if common.image_paths_for_frame has no fallback_roots parameter.
        train_paths = image_paths_for_frame(dataset.df_train, dataset.image_root)
        test_paths = image_paths_for_frame(dataset.df_test, DEFAULT_IMAGE_ROOT)
    train_found = len(train_paths) - int(sum(not path for path in train_paths))
    if train_found < len(train_paths) // 2:
        print(
            f"Warning: low train image coverage ({train_found}/{len(train_paths)}). "
            "Image embeddings may underperform due to many missing image files.",
            file=sys.stderr,
        )
    test_found = len(test_paths) - int(sum(not path for path in test_paths))
    if test_found < len(test_paths) // 2:
        print(
            f"Warning: low test image coverage ({test_found}/{len(test_paths)}).",
            file=sys.stderr,
        )
    train_inputs = build_inputs(train_paths, dataset.df_train["text_input"].astype(str).tolist(), args.include_text)
    test_inputs = build_inputs(test_paths, dataset.df_test["text_input"].astype(str).tolist(), args.include_text)
    X_train = embed_inputs(model, train_inputs, args.prompt, args.batch_size, embedding_dim)
    X_test = embed_inputs(model, test_inputs, args.prompt, args.batch_size, embedding_dim)

    save_embedding_file(
        output,
        X_train,
        X_test,
        dataset,
        {
            "kind": "multimodal" if args.include_text else "image",
            "encoder": "qwen3_vl",
            "model_path": args.model_path,
            "uses_text": bool(args.include_text),
            "uses_images": True,
            "prompt": args.prompt,
            "missing_train_images": int(sum(not path for path in train_paths)),
            "missing_test_images": int(sum(not path for path in test_paths)),
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
