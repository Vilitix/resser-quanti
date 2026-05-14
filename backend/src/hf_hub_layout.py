"""Resolve Hugging Face *hub* cache directories (``models--org--name``) to ``snapshots/<rev>``."""
from __future__ import annotations

import os


def resolve_hf_hub_cache_dir(model_path: str) -> str | None:
    """
    If ``model_path`` is a directory with ``refs/main`` and ``snapshots/<rev>/config.json``,
    return the snapshot directory. Otherwise return ``None`` (caller keeps ``model_path``).
    """
    if not model_path or not os.path.isdir(model_path):
        return None
    base = os.path.abspath(model_path)
    refs_main = os.path.join(base, "refs", "main")
    if not os.path.isfile(refs_main):
        return None
    try:
        with open(refs_main, encoding="ascii", errors="replace") as f:
            rev = f.read().strip()
    except OSError:
        return None
    if not rev:
        return None
    snap = os.path.join(base, "snapshots", rev)
    if os.path.isfile(os.path.join(snap, "config.json")):
        return snap
    return None
