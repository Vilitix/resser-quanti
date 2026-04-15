#!/usr/bin/env python3
"""Gemma-only batch enrichment CLI.

The legacy multi-model workflow is archived at:
`archive/image_context_enrichment_batch_multimodel_legacy.py`
"""

from __future__ import annotations

import argparse
from pathlib import Path

from gemma_image_enrichment import (
    DEFAULT_GEMMA_MMPROJ,
    DEFAULT_GEMMA_MODEL,
    run_gemma_enrichment_batch,
)


DEFAULT_IMAGE_DIR = Path("/home/arthur/Desktop/resser-quanti/cleandataset/data/final_dataset")
DEFAULT_OUTPUT = Path("/home/arthur/Desktop/resser-quanti/experiments/Modelestimateplastics/image_context_enrichment_outputs.jsonl")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Batch image-context enrichment with Gemma 4.")
    parser.add_argument("--image-dir", default=str(DEFAULT_IMAGE_DIR), help="Directory containing product images.")
    parser.add_argument("--limit", type=int, default=10, help="Number of images to process.")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Output JSONL path.")
    parser.add_argument("--n-ctx", type=int, default=2048, help="Context length.")
    parser.add_argument("--max-tokens", type=int, default=220, help="Maximum generation tokens.")
    parser.add_argument("--temp", type=float, default=0.1, help="Sampling temperature.")
    parser.add_argument("--model-path", default=DEFAULT_GEMMA_MODEL, help="Gemma GGUF model path.")
    parser.add_argument("--mmproj-path", default=DEFAULT_GEMMA_MMPROJ, help="Gemma mmproj path.")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    results = run_gemma_enrichment_batch(
        image_dir=Path(args.image_dir),
        limit=args.limit,
        output_path=Path(args.output),
        model_path=args.model_path,
        mmproj_path=args.mmproj_path,
        n_ctx=args.n_ctx,
        max_tokens=args.max_tokens,
        temp=args.temp,
    )

    ok = sum(1 for r in results if r.get("status") == "ok")
    err = sum(1 for r in results if r.get("status") == "error")
    print("\nDone")
    print(f"output: {args.output}")
    print(f"ok={ok}, errors={err}, total={len(results)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
