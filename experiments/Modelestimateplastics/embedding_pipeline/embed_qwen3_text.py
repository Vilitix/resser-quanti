#!/usr/bin/env python3
"""Generate Qwen3 text embeddings for the plastic-weight dataset."""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer

from common import MONGO_URI, embedding_path, load_embedding_dataset, save_embedding_file

DEFAULT_MODEL = "Qwen/Qwen3-Embedding-4B"
EMBEDDING_TASK = "Estimate plastic packaging weight from product metadata"


@dataclass
class Backend:
    model: Any
    tokenizer: Any
    max_length: int


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate Qwen3 metadata text embeddings.")
    parser.add_argument("--mongo-uri", default=MONGO_URI)
    parser.add_argument("--max-docs", type=int, default=None)
    parser.add_argument("--model-path", default=DEFAULT_MODEL)
    parser.add_argument("--n-ctx", type=int, default=8192)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--output", default=None)
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def load_backend(model_path: str, max_length: int) -> Backend:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model_kwargs: dict[str, Any] = {
        "torch_dtype": torch.float16 if device == "cuda" else torch.float32,
        "low_cpu_mem_usage": True,
        "trust_remote_code": True,
    }
    if device == "cuda":
        model_kwargs["device_map"] = "auto"

    model = AutoModel.from_pretrained(model_path, **model_kwargs)
    tokenizer = AutoTokenizer.from_pretrained(model_path, padding_side="left", trust_remote_code=True)
    if device == "cpu":
        model.to(device)
    model.eval()
    return Backend(model=model, tokenizer=tokenizer, max_length=max_length)


def last_token_pool(last_hidden_states: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
    left_padding = attention_mask[:, -1].sum() == attention_mask.shape[0]
    if left_padding:
        return last_hidden_states[:, -1]
    sequence_lengths = attention_mask.sum(dim=1) - 1
    batch_size = last_hidden_states.shape[0]
    return last_hidden_states[torch.arange(batch_size, device=last_hidden_states.device), sequence_lengths]


def embedding_input(text: str) -> str:
    return f"Instruct: {EMBEDDING_TASK}\nQuery: {text}"


def embed_batch(backend: Backend, texts: list[str]) -> np.ndarray:
    inputs = backend.tokenizer(
        [embedding_input(text) for text in texts],
        padding=True,
        truncation=True,
        max_length=backend.max_length,
        return_tensors="pt",
    ).to(backend.model.device)
    with torch.inference_mode():
        outputs = backend.model(**inputs)
        embeddings = last_token_pool(outputs.last_hidden_state, inputs["attention_mask"])
        embeddings = F.normalize(embeddings, p=2, dim=1)
    return embeddings.to(torch.float32).cpu().numpy().astype(np.float32)


def embed_texts(backend: Backend, texts: list[str], batch_size: int) -> np.ndarray:
    batch_size = max(1, batch_size)
    chunks: list[np.ndarray] = []
    next_report = 50
    for start in range(0, len(texts), batch_size):
        end = min(start + batch_size, len(texts))
        chunks.append(embed_batch(backend, texts[start:end]))
        if end >= next_report or end == len(texts):
            print(f"Embedded text rows {end}/{len(texts)}", file=sys.stderr)
            while next_report <= end:
                next_report += 50
    return np.vstack(chunks).astype(np.float32)


def main() -> int:
    args = parse_args()
    output = Path(args.output) if args.output else embedding_path("qwen3_text", args.model_path)
    if output.exists() and not args.force:
        print(f"Embeddings already exist: {output}", file=sys.stderr)
        return 0

    dataset = load_embedding_dataset(mongo_uri=args.mongo_uri, max_docs=args.max_docs)
    backend = load_backend(args.model_path, args.n_ctx)
    X_train = embed_texts(backend, dataset.df_train["text_input"].astype(str).tolist(), args.batch_size)
    X_test = embed_texts(backend, dataset.df_test["text_input"].astype(str).tolist(), args.batch_size)
    save_embedding_file(
        output,
        X_train,
        X_test,
        dataset,
        {
            "kind": "text",
            "encoder": "qwen3_text",
            "model_path": args.model_path,
            "uses_text": True,
            "uses_images": False,
            "max_length": args.n_ctx,
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
