#!/usr/bin/env python3
"""
Download OCR (LightOn), receipt LLM (Ministral GGUF), and Qwen3 **full** text-embedding weights
(`Qwen/Qwen3-Embedding-4B`, ~8 GiB on disk in bf16/safetensors) into a layout that matches the
Docker bind-mount at ``/models``.

For a **small** GGUF-only bundle (~2.5 GiB) instead, use
``backend/src/docker_scripts/download_qwen_embedding_gguf.py`` (see ``models/README.md``).

Usage (from repository root):

    pip install "huggingface_hub>=0.20"
    python scripts/download_models.py

Optional:

    python scripts/download_models.py --root /data/resser-models
    python scripts/download_models.py --only lighton ministral
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

LIGHTON_REPO = "lightonai/LightOnOCR-2-1B"
MINISTRAL_REPO = "unsloth/Ministral-3-8B-Instruct-2512-GGUF"
MINISTRAL_FILE = "Ministral-3-8B-Instruct-2512-Q4_K_M.gguf"
# Full embedding checkpoint (~8 GiB); same as ``embed_qwen3_text.py`` preset 4b / API ``plastic_qwen_embed``.
QWEN_FULL_REPO = "Qwen/Qwen3-Embedding-4B"


def _need_hf() -> tuple[object, object]:
    try:
        from huggingface_hub import hf_hub_download, snapshot_download
    except ImportError as e:
        print("Install huggingface_hub: pip install 'huggingface_hub>=0.20'", file=sys.stderr)
        raise e
    return hf_hub_download, snapshot_download


def download_lighton(root: Path, snapshot_download) -> Path:
    dest = root / "LightOnOCR-2-1B"
    dest.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {LIGHTON_REPO} -> {dest} ...", flush=True)
    snapshot_download(
        repo_id=LIGHTON_REPO,
        local_dir=str(dest),
    )
    return dest


def download_ministral(root: Path, hf_hub_download) -> Path:
    dest_dir = root / "Ministral"
    dest_dir.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {MINISTRAL_REPO} / {MINISTRAL_FILE} -> {dest_dir} ...", flush=True)
    hf_hub_download(
        repo_id=MINISTRAL_REPO,
        filename=MINISTRAL_FILE,
        local_dir=str(dest_dir),
    )
    out = dest_dir / MINISTRAL_FILE
    if not out.is_file():
        raise FileNotFoundError(f"Expected GGUF at {out}")
    return out


def download_qwen(root: Path, snapshot_download) -> Path:
    """Full Qwen3-Embedding-4B weights (~8 GiB), not the GGUF quant repo."""
    dest = root / "Qwen3-Embedding-4B"
    dest.mkdir(parents=True, exist_ok=True)
    print(
        f"Downloading {QWEN_FULL_REPO} (full checkpoint, ~8 GiB) -> {dest} ...",
        flush=True,
    )
    snapshot_download(
        repo_id=QWEN_FULL_REPO,
        local_dir=str(dest),
    )
    return dest


def main() -> int:
    ap = argparse.ArgumentParser(description="Download RESSER Quanti ML weights for Docker /models mount.")
    ap.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT / "models",
        help="Output directory (default: <repo>/models)",
    )
    ap.add_argument(
        "--only",
        nargs="*",
        choices=("lighton", "ministral", "qwen"),
        help="Subset of models to fetch (default: all)",
    )
    args = ap.parse_args()
    root: Path = args.root.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)

    only = set(args.only) if args.only else {"lighton", "ministral", "qwen"}
    hf_hub_download, snapshot_download = _need_hf()

    if "lighton" in only:
        download_lighton(root, snapshot_download)
    if "ministral" in only:
        download_ministral(root, hf_hub_download)
    if "qwen" in only:
        download_qwen(root, snapshot_download)

    print("\nDone. Point Docker at this directory, e.g. volume ./models:/models", flush=True)
    print("Environment (see docker-compose.yml):", flush=True)
    print("  OCR_MODEL_PATH=/models/LightOnOCR-2-1B", flush=True)
    print(f"  LLM_MODEL_PATH=/models/Ministral/{MINISTRAL_FILE}", flush=True)
    print("  QWEN_EMBEDDING_MODEL_PATH=/models/Qwen3-Embedding-4B", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
