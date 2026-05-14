#!/usr/bin/env python3
"""Generate Qwen3 text embeddings for the plastic-weight dataset.

Same layout for all variants: ``Backend`` dataclass, ``load_backend``, ``embed_batch``,
``embed_texts``, ``main`` → ``save_embedding_file``.

Presets (``--preset``):

- ``4b`` — **full** ``Qwen/Qwen3-Embedding-4B`` (bf16 / safetensors), not the small GGUF-only tree. Resolution:
  ``QWEN_EMBEDDING_MODEL_PATH`` if set; else HF hub ``.../hub/models--Qwen--Qwen3-Embedding-4B/snapshots/<rev>``;
  else ``<repo>/models/Qwen3-Embedding-4B``; else Hugging Face ``Qwen/Qwen3-Embedding-4B``.
  For **GGUF-only** dirs (e.g. ``.../Qwen3-Embedding-4B-GGUF`` from ``docker_scripts/download_qwen_embedding_gguf.py``), set the env var or
  ``--model-path`` — the script picks ``gguf`` load style when the path has ``*.gguf`` and no ``config.json``.
- ``8b-nvfp4`` — ``alexliap/Qwen3-Embedding-8B-NVFP4``. Same compressed-tensors first-forward GPU
  decompress issue as FP8; use CPU / large VRAM / vLLM. With ``--run-on auto``, small GPUs use CPU.
- ``8b-fp8`` — ``alexliap/Qwen3-Embedding-8B-FP8-DYNAMIC``. Same ``compressed_tensors`` **first-forward
  GPU decompress** as NVFP4; **16GB VRAM is usually not enough for CUDA**. With ``--run-on auto`` (default),
  the script **switches to CPU** when GPU size is below ``QWEN_EMBED_AUTO_CPU_VRAM_THRESHOLD_GB`` (default 22).
  Use ``--run-on cuda`` to force GPU (may OOM).

**CUDA OOM on 4B (bf16):** separate process, lower ``--n-ctx``, ``--max-memory-gpu``, ``--use-sdpa``,
``PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True``. See README.
"""

from __future__ import annotations

import argparse
import gc
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer

from common import MONGO_URI, embedding_path, load_embedding_dataset, save_embedding_file

EMBEDDING_TASK = "Estimate plastic packaging weight from product metadata"

_REPO_ROOT = Path(__file__).resolve().parents[3]
_LOCAL_QWEN4B_FULL = _REPO_ROOT / "models" / "Qwen3-Embedding-4B"
_HF_QWEN4B = "Qwen/Qwen3-Embedding-4B"


def _hf_hub_root() -> Path:
    hf = os.environ.get("HF_HOME", "").strip()
    if hf:
        return Path(hf).expanduser() / "hub"
    return Path.home() / ".cache" / "huggingface" / "hub"


def _resolve_hf_hub_cache_to_snapshot(cache_root: Path) -> Path | None:
    """If ``cache_root`` is a HF hub dir (``models--Org--Name``), return ``snapshots/<rev>`` when valid."""
    refs_main = cache_root / "refs" / "main"
    if not refs_main.is_file():
        return None
    try:
        rev = refs_main.read_text(encoding="ascii", errors="replace").strip()
    except OSError:
        return None
    if not rev:
        return None
    snap = cache_root / "snapshots" / rev
    if (snap / "config.json").is_file():
        return snap
    return None


def _canonical_pretrained_path(path: str) -> str:
    """Turn hub cache root into ``snapshots/<rev>`` when applicable."""
    if not path or not path.strip():
        return path
    p0 = path.strip()
    if "/" in p0 and not os.path.isabs(p0) and not p0.startswith((".", "~")) and p0.count("/") == 1:
        if "\\" not in p0 and not Path(p0).expanduser().is_dir():
            return p0
    p = Path(p0).expanduser()
    if not p.is_dir():
        return str(p)
    snap = _resolve_hf_hub_cache_to_snapshot(p.resolve())
    return str(snap) if snap is not None else str(p.resolve())


def default_4b_model_path() -> str:
    """Prefer env, then HF hub full-4B cache, then ``models/Qwen3-Embedding-4B``, then HF id."""
    env = os.environ.get("QWEN_EMBEDDING_MODEL_PATH", "").strip()
    if env:
        return _canonical_pretrained_path(env)
    hub = _hf_hub_root() / "models--Qwen--Qwen3-Embedding-4B"
    if hub.is_dir():
        snap = _resolve_hf_hub_cache_to_snapshot(hub)
        if snap is not None:
            return str(snap)
    if _LOCAL_QWEN4B_FULL.is_dir():
        return _canonical_pretrained_path(str(_LOCAL_QWEN4B_FULL))
    return _HF_QWEN4B


def _four_b_load_style(model_path: str) -> str:
    """GGUF bundle vs full weights (bf16)."""
    low = model_path.lower()
    if "gguf" in low:
        return "gguf"
    p = Path(model_path).expanduser()
    if not p.is_dir():
        return "bf16"
    root = _resolve_hf_hub_cache_to_snapshot(p.resolve()) or p.resolve()
    if (root / "config.json").is_file():
        return "bf16"
    if any(root.glob("*.gguf")):
        return "gguf"
    return "bf16"


# Hugging Face + compressed_tensors: first CUDA forward decompresses quantized weights on GPU.
COMPRESSED_8B_PRESETS = frozenset({"8b-nvfp4", "8b-fp8"})

PRESETS: dict[str, dict[str, Any]] = {
    "4b": {
        "model": _HF_QWEN4B,
        "n_ctx": 8192,
        "load_style": "bf16",
    },
    "8b-nvfp4": {
        "model": "alexliap/Qwen3-Embedding-8B-NVFP4",
        "n_ctx": 2048,
        "load_style": "auto_quantized",
    },
    "8b-fp8": {
        "model": "alexliap/Qwen3-Embedding-8B-FP8-DYNAMIC",
        "n_ctx": 2048,
        "load_style": "auto_quantized",
    },
}


@dataclass
class Backend:
    model: Any
    tokenizer: Any
    max_length: int


def _max_memory_map(gpu_cap: str | None) -> dict[str, str] | None:
    if not gpu_cap or not str(gpu_cap).strip():
        return None
    cap = str(gpu_cap).strip()
    return {0: cap, "cpu": "256GiB"}


def _auto_cpu_vram_threshold_bytes() -> int | None:
    """Below this total VRAM, ``--run-on auto`` uses CPU for compressed 8B presets. None = disabled."""
    raw = os.environ.get("QWEN_EMBED_AUTO_CPU_VRAM_THRESHOLD_GB", "22").strip().lower()
    if raw in ("", "0", "off", "false", "none"):
        return None
    try:
        gb = float(raw)
    except ValueError:
        return int(22 * 1024**3)
    if gb <= 0:
        return None
    return int(gb * 1024**3)


def _resolve_effective_device(run_on: str, preset: str) -> tuple[str, str | None]:
    """Return (device, auto_reason_or_none)."""
    if run_on == "cpu":
        return "cpu", None
    if run_on == "cuda":
        if not torch.cuda.is_available():
            print("ERROR: --run-on cuda but CUDA is not available.", file=sys.stderr)
            raise SystemExit(2)
        return "cuda", None

    if not torch.cuda.is_available():
        return "cpu", None

    thr = _auto_cpu_vram_threshold_bytes()
    if preset in COMPRESSED_8B_PRESETS and thr is not None:
        total = torch.cuda.get_device_properties(0).total_memory
        if total < thr:
            gib, thg = total / (1024**3), thr / (1024**3)
            print(
                f"\nNote: preset '{preset}' uses compressed_tensors; the first CUDA forward decompresses "
                f"weights on GPU and often needs **more than ~{thg:.0f} GiB** VRAM for 8B. "
                f"This GPU reports ~{gib:.1f} GiB — **using CPU** for embedding (slower; needs system RAM).\n"
                f"    Override: `--run-on cuda` to force GPU (likely OOM on 16 GB), or set "
                f"QWEN_EMBED_AUTO_CPU_VRAM_THRESHOLD_GB=0 to disable this auto rule.\n",
                file=sys.stderr,
            )
            return "cpu", "compressed_8b_auto_cpu_low_vram"
    return "cuda", None


def _warn_if_forced_cuda_compressed_low_vram(args: argparse.Namespace, device: str) -> None:
    if args.run_on != "cuda" or device != "cuda" or args.preset not in COMPRESSED_8B_PRESETS:
        return
    thr = _auto_cpu_vram_threshold_bytes()
    if thr is None:
        return
    total = torch.cuda.get_device_properties(0).total_memory
    if total >= thr:
        return
    print(
        f"\n*** WARNING: --run-on cuda with preset '{args.preset}' on a ~{total / (1024**3):.1f} GiB GPU — "
        "first-forward decompress usually OOMs. Prefer default `--run-on auto` (uses CPU here) or a larger GPU.\n",
        file=sys.stderr,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate Qwen3 metadata text embeddings (4B fp16 or 8B quantized presets)."
    )
    parser.add_argument(
        "--preset",
        choices=list(PRESETS.keys()),
        default="4b",
        help="4b: fp16 CUDA. 8b-fp8 / 8b-nvfp4: compressed 8B; auto uses CPU if VRAM < threshold GB (see env).",
    )
    parser.add_argument(
        "--run-on",
        choices=("auto", "cuda", "cpu"),
        default="auto",
        help='auto: CUDA for 4B; for 8b-fp8/8b-nvfp4 uses CPU if GPU VRAM < QWEN_EMBED_AUTO_CPU_VRAM_THRESHOLD_GB.',
    )
    parser.add_argument("--mongo-uri", default=MONGO_URI)
    parser.add_argument("--max-docs", type=int, default=None)
    parser.add_argument(
        "--model-path",
        default=None,
        help="HF repo id or local dir (4b: default uses hub cache models--Qwen--Qwen3-Embedding-4B or QWEN_EMBEDDING_MODEL_PATH).",
    )
    parser.add_argument(
        "--n-ctx",
        type=int,
        default=None,
        help="Max tokens per sequence (defaults follow --preset). Lower aggressively on OOM.",
    )
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--output", default=None)
    parser.add_argument("--force", action="store_true")
    parser.add_argument(
        "--max-memory-gpu",
        default=None,
        metavar="CAP",
        help='CUDA only: cap GPU memory for 4B bf16 (compressed 8B first-forward decompress ignores this).',
    )
    parser.add_argument(
        "--use-sdpa",
        action="store_true",
        help="CUDA: use scaled_dot_product_attention when supported (often lower VRAM than eager).",
    )
    parser.add_argument(
        "--empty-cuda-cache-before-load",
        action="store_true",
        help="CUDA: call torch.cuda.empty_cache() before loading the model.",
    )
    return parser.parse_args()


def resolved_model_and_ctx(args: argparse.Namespace) -> tuple[str, int, str]:
    p = PRESETS[args.preset]
    if args.model_path is not None:
        model_path = args.model_path
        if args.preset == "4b":
            model_path = _canonical_pretrained_path(model_path)
        load_style = _four_b_load_style(model_path) if args.preset == "4b" else str(p["load_style"])
    elif args.preset == "4b":
        model_path = default_4b_model_path()
        load_style = _four_b_load_style(model_path)
    else:
        model_path = str(p["model"])
        load_style = str(p["load_style"])
    n_ctx = args.n_ctx if args.n_ctx is not None else int(p["n_ctx"])
    return model_path, n_ctx, load_style


def load_backend(
    model_path: str,
    max_length: int,
    *,
    load_style: str,
    device: str,
    max_memory_gpu: str | None = None,
    use_sdpa: bool = False,
    empty_cuda_cache_before_load: bool = False,
) -> Backend:
    if device == "cuda" and empty_cuda_cache_before_load:
        gc.collect()
        torch.cuda.empty_cache()

    model_kwargs: dict[str, Any] = {
        "low_cpu_mem_usage": True,
        "trust_remote_code": True,
    }
    if load_style == "bf16":
        if device == "cuda":
            model_kwargs["dtype"] = torch.float16
            model_kwargs["device_map"] = "auto"
        else:
            model_kwargs["dtype"] = torch.bfloat16 if torch.cpu.is_bf16_supported() else torch.float32
    elif load_style == "gguf":
        if device == "cuda":
            model_kwargs["dtype"] = "auto"
            model_kwargs["device_map"] = "auto"
        else:
            model_kwargs["dtype"] = torch.float32
            model_kwargs["device_map"] = {"": "cpu"}
    elif load_style == "auto_quantized":
        if device == "cuda":
            model_kwargs["dtype"] = "auto"
            model_kwargs["device_map"] = "auto"
        else:
            # CPU: avoid "auto" dtype quirks; keep weights on CPU for decompress.
            model_kwargs["dtype"] = torch.float32
            model_kwargs["device_map"] = {"": "cpu"}
    else:
        raise ValueError(f"Unknown load_style: {load_style}")

    mm = _max_memory_map(max_memory_gpu)
    if device == "cuda" and mm is not None:
        model_kwargs["max_memory"] = mm

    if device == "cuda" and use_sdpa and load_style not in ("gguf",):
        model_kwargs["attn_implementation"] = "sdpa"

    print(f"Loading {model_path} (style={load_style}, device={device})...", file=sys.stderr)
    try:
        model = AutoModel.from_pretrained(model_path, **model_kwargs)
    except (TypeError, ValueError) as e:
        if "attn_implementation" in model_kwargs:
            print(f"Retrying without attn_implementation (was: {e})", file=sys.stderr)
            del model_kwargs["attn_implementation"]
            model = AutoModel.from_pretrained(model_path, **model_kwargs)
        else:
            raise

    tokenizer = AutoTokenizer.from_pretrained(
        model_path, padding_side="left", trust_remote_code=True
    )
    if device == "cpu" and load_style == "bf16":
        model.to("cpu")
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


def _model_on_cuda(model: Any) -> bool:
    try:
        return next(model.parameters()).is_cuda
    except StopIteration:
        return False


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
        out = embeddings.to(torch.float32).cpu().numpy().astype(np.float32)
    del outputs, inputs, embeddings
    if _model_on_cuda(backend.model):
        torch.cuda.empty_cache()
    return out


def embed_texts(backend: Backend, texts: list[str], batch_size: int) -> np.ndarray:
    batch_size = max(1, batch_size)
    chunks: list[np.ndarray] = []
    next_report = 50
    cuda_m = _model_on_cuda(backend.model)
    for start in range(0, len(texts), batch_size):
        end = min(start + batch_size, len(texts))
        chunks.append(embed_batch(backend, texts[start:end]))
        if cuda_m and end % 25 == 0:
            gc.collect()
            torch.cuda.empty_cache()
        if end >= next_report or end == len(texts):
            print(f"Embedded text rows {end}/{len(texts)}", file=sys.stderr)
            while next_report <= end:
                next_report += 50
    return np.vstack(chunks).astype(np.float32)


def main() -> int:
    args = parse_args()
    model_path, n_ctx, load_style = resolved_model_and_ctx(args)
    device, auto_cpu_reason = _resolve_effective_device(args.run_on, args.preset)
    _warn_if_forced_cuda_compressed_low_vram(args, device)

    output = Path(args.output) if args.output else embedding_path("qwen3_text", model_path)
    if output.exists() and not args.force:
        print(f"Embeddings already exist: {output}", file=sys.stderr)
        return 0

    dataset = load_embedding_dataset(mongo_uri=args.mongo_uri, max_docs=args.max_docs)
    backend = load_backend(
        model_path,
        n_ctx,
        load_style=load_style,
        device=device,
        max_memory_gpu=args.max_memory_gpu,
        use_sdpa=args.use_sdpa,
        empty_cuda_cache_before_load=args.empty_cuda_cache_before_load,
    )
    X_train = embed_texts(backend, dataset.df_train["text_input"].astype(str).tolist(), args.batch_size)
    X_test = embed_texts(backend, dataset.df_test["text_input"].astype(str).tolist(), args.batch_size)
    meta: dict[str, Any] = {
        "kind": "text",
        "encoder": "qwen3_text",
        "preset": args.preset,
        "load_style": load_style,
        "model_path": model_path,
        "run_on": args.run_on,
        "resolved_device": device,
        "auto_cpu_reason": auto_cpu_reason,
        "uses_text": True,
        "uses_images": False,
        "max_length": n_ctx,
        "max_memory_gpu": args.max_memory_gpu,
        "use_sdpa": bool(args.use_sdpa),
    }
    save_embedding_file(output, X_train, X_test, dataset, meta)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
