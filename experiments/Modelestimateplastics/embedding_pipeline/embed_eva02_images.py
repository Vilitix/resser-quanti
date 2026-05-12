#!/usr/bin/env python3
"""Generate EVA02 image-only embeddings for packaging photos via open_clip."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
import open_clip

from common import (
    DEFAULT_IMAGE_ROOT,
    DEFAULT_WEIGHTS_IMAGE_ROOT,
    MONGO_URI,
    embedding_path,
    image_paths_for_frame,
    load_embedding_dataset,
    save_embedding_file,
)

DEFAULT_MODEL = "EVA02-L-14"
DEFAULT_PRETRAINED = "merged2b_s4b_b131k"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate EVA02 image embeddings.")
    parser.add_argument("--mongo-uri", default=MONGO_URI)
    parser.add_argument("--image-root", default=str(DEFAULT_WEIGHTS_IMAGE_ROOT))
    parser.add_argument("--max-docs", type=int, default=None)
    parser.add_argument("--model-name", default=DEFAULT_MODEL)
    parser.add_argument("--pretrained", default=DEFAULT_PRETRAINED)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--output", default=None)
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def load_model(model_name: str, pretrained: str) -> tuple[Any, Any, str, int]:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    model, _, processor = open_clip.create_model_and_transforms(model_name, pretrained=pretrained)
    model = model.to(device=device, dtype=dtype)
    model.eval()
    dim = int(getattr(model.visual, "output_dim", 768))
    return model, processor, device, dim


def load_image(path: str) -> Image.Image | None:
    if not path:
        return None
    try:
        image = Image.open(path)
        if image.mode != "RGB":
            image = image.convert("RGB")
        return image
    except Exception as exc:
        print(f"Warning: failed to load image {path}: {exc}", file=sys.stderr)
        return None


def image_features(model: Any, pixel_values: torch.Tensor) -> torch.Tensor:
    if hasattr(model, "encode_image"):
        return model.encode_image(pixel_values)
    raise TypeError("Model does not expose encode_image")


def embed_images(model: Any, processor: Any, device: str, dim: int, paths: list[str], batch_size: int) -> np.ndarray:
    model_dtype = next(model.parameters()).dtype
    vectors: list[np.ndarray] = []
    batch_size = max(1, batch_size)
    next_report = 50
    for start in range(0, len(paths), batch_size):
        end = min(start + batch_size, len(paths))
        images = [load_image(path) for path in paths[start:end]]
        valid_positions = [idx for idx, image in enumerate(images) if image is not None]
        batch_vectors = np.zeros((len(images), dim), dtype=np.float32)

        if valid_positions:
            valid_images = [images[idx] for idx in valid_positions]
            pixel_values = torch.stack([processor(image) for image in valid_images]).to(device=device, dtype=model_dtype)
            with torch.inference_mode():
                features = image_features(model, pixel_values)
                features = F.normalize(features, p=2, dim=1)
            features_np = features.to(torch.float32).cpu().numpy().astype(np.float32)
            for local_idx, vector in zip(valid_positions, features_np):
                batch_vectors[local_idx] = vector

        vectors.append(batch_vectors)
        if end >= next_report or end == len(paths):
            print(f"Embedded EVA02 images {end}/{len(paths)}", file=sys.stderr)
            while next_report <= end:
                next_report += 50
    return np.vstack(vectors).astype(np.float32)


def main() -> int:
    args = parse_args()
    output = Path(args.output) if args.output else embedding_path("eva02_image", f"{args.model_name}-{args.pretrained}")
    if output.exists() and not args.force:
        print(f"Embeddings already exist: {output}", file=sys.stderr)
        return 0

    dataset = load_embedding_dataset(
        mongo_uri=args.mongo_uri,
        image_root=args.image_root,
        max_docs=args.max_docs,
    )
    model, processor, device, dim = load_model(args.model_name, args.pretrained)
    try:
        train_paths = image_paths_for_frame(dataset.df_train, dataset.image_root, fallback_roots=[DEFAULT_IMAGE_ROOT])
        test_paths = image_paths_for_frame(dataset.df_test, DEFAULT_IMAGE_ROOT, fallback_roots=[dataset.image_root])
    except TypeError:
        train_paths = image_paths_for_frame(dataset.df_train, dataset.image_root)
        test_paths = image_paths_for_frame(dataset.df_test, DEFAULT_IMAGE_ROOT)
    X_train = embed_images(model, processor, device, dim, train_paths, args.batch_size)
    X_test = embed_images(model, processor, device, dim, test_paths, args.batch_size)
    save_embedding_file(
        output,
        X_train,
        X_test,
        dataset,
        {
            "kind": "image",
            "encoder": "eva02_clip",
            "model_name": args.model_name,
            "pretrained": args.pretrained,
            "uses_text": False,
            "uses_images": True,
            "missing_train_images": int(sum(not path for path in train_paths)),
            "missing_test_images": int(sum(not path for path in test_paths)),
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
