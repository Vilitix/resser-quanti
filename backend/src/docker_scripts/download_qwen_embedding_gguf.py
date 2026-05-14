#!/usr/bin/env python3
"""Optional: Qwen/Qwen3-Embedding-4B-GGUF — one GGUF quant + configs (~2.5 GiB), not the full ~8 GiB checkpoint.

For the **full** embedding model (same as ``scripts/download_models.py`` and Docker defaults), use::

    snapshot_download(repo_id='Qwen/Qwen3-Embedding-4B', local_dir='...')

Override ``QWEN_GGUF_DOWNLOAD_DIR`` (default ``/models/Qwen3-Embedding-4B-GGUF``) for a custom output path.
"""
from __future__ import annotations

import os

from huggingface_hub import snapshot_download

REPO = "Qwen/Qwen3-Embedding-4B-GGUF"
DEST = os.environ.get("QWEN_GGUF_DOWNLOAD_DIR", "/models/Qwen3-Embedding-4B-GGUF")
# ~2.5 GiB per model card; override with e.g. Qwen3-Embedding-4B-Q8_0.gguf
GGUF_FILE = os.environ.get("QWEN_GGUF_FILENAME", "Qwen3-Embedding-4B-Q4_K_M.gguf")

os.makedirs(DEST, exist_ok=True)
allow_patterns = [
    "*.json",
    "*.md",
    "*.jinja",
    "*.txt",
    "*.model",
    GGUF_FILE,
]
snapshot_download(
    repo_id=REPO,
    local_dir=DEST,
    allow_patterns=allow_patterns,
)
print(f"Downloaded {REPO} ({GGUF_FILE} + configs) -> {DEST}", flush=True)
