"""
Qwen3-Embedding-4B (HF ``Qwen/Qwen3-Embedding-4B`` by default; GGUF repo dirs still supported) + XGBoost for plastic (GPU).

Validated manually on GPU Docker; CPU / non-CUDA hosts use the Mongo + TF-IDF path
in graph_pipeline instead (this module is not loaded for that branch).

VRAM tuning: ``QWEN_EMBEDDING_MAX_LENGTH`` (default 4096),
``QWEN_EMBEDDING_DTYPE`` (empty: ``float16`` on CUDA for full weights, ``auto`` for GGUF repos),
``QWEN_ATTN_IMPLEMENTATION=sdpa`` (empty to disable), ``QWEN_EMPTY_CUDA_CACHE_BEFORE_LOAD=1``,
``QWEN_PLASTIC_EMBED_BATCH_SIZE`` (default 8), ``QWEN_RELEASE_EMBEDDING_AFTER_PLASTIC`` (default 0),
``QWEN_EMBEDDING_DEVICE_MAP`` (``auto`` vs ``cuda`` for full GPU; use with OCR unloaded — see
``OCR_UNLOAD_GPU_AFTER_OCR`` in Docker GPU compose).

**Why the API felt slower than ``embed_qwen3_text.py``:** if ``QWEN_RELEASE_EMBEDDING_AFTER_PLASTIC=1``,
the graph drops the embedder after each plastic step, so **each receipt** can pay a **full
``from_pretrained``** again. The offline script loads **once** then embeds thousands of lines.
Default is ``0`` (keep weights resident; next receipt's OCR frees VRAM before LightOn runs).
Also avoid ``empty_cache`` after every line (was forcing GPU sync per item).
"""

from __future__ import annotations

import gc
import os
import threading
import time
from pathlib import Path
from typing import Any, List, Optional

import joblib
import numpy as np
import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer

from hf_hub_layout import resolve_hf_hub_cache_dir
from receipt_item import ReceiptItem

EMBEDDING_TASK = "Estimate plastic packaging weight from product metadata"

_backend_lock = threading.Lock()
_backend: Optional[tuple[Any, Any, int]] = None  # (model, tokenizer, max_length)

_qwen_model_path = os.getenv("QWEN_EMBEDDING_MODEL_PATH", "Qwen/Qwen3-Embedding-4B")
# 8192 peaks VRAM on 16GB GPUs; 4096 is a safer default (raise if you need long receipts).
_qwen_max_length = int(os.getenv("QWEN_EMBEDDING_MAX_LENGTH", "4096"))
_qwen_max_memory_gpu = os.getenv("QWEN_EMBEDDING_MAX_MEMORY_GPU", "").strip()
_qwen_attn = os.getenv("QWEN_ATTN_IMPLEMENTATION", "sdpa").strip()
_qwen_embedding_device_map = os.getenv("QWEN_EMBEDDING_DEVICE_MAP", "auto").strip().lower()
_empty_cuda_before_load = os.getenv("QWEN_EMPTY_CUDA_CACHE_BEFORE_LOAD", "1").strip().lower() in (
    "1",
    "true",
    "yes",
)

_default_joblib = (
    Path(__file__).resolve().parent.parent.parent
    / "experiments"
    / "Modelestimateplastics"
    / "saved_models"
    / "qwen_textonly_xgboost.joblib"
)
_qwen_joblib_path = os.getenv("QWEN_TEXTONLY_XGBOOST_PATH", str(_default_joblib))
_release_after_plastic = os.getenv("QWEN_RELEASE_EMBEDDING_AFTER_PLASTIC", "0").strip().lower() in (
    "1",
    "true",
    "yes",
)
_regressor_lock = threading.Lock()
_regressor: Optional[Any] = None
_embed_batch_size = max(1, int(os.getenv("QWEN_PLASTIC_EMBED_BATCH_SIZE", "8")))
_preload_lock = threading.Lock()
_preload_thread: Optional[threading.Thread] = None


def _default_categories(chain: Optional[str], plastic_info: Optional[dict]) -> str:
    parts: list[str] = []
    if chain and str(chain).strip() and str(chain).lower() not in {"unknown", "inconnu"}:
        parts.append(f"chain:{str(chain).strip()}")
    if plastic_info and isinstance(plastic_info, dict):
        cat = plastic_info.get("categories")
        if cat and str(cat).strip():
            parts.append(str(cat).strip())
    return " | ".join(parts) if parts else ""


def build_embed_text(item: ReceiptItem, chain: Optional[str]) -> str:
    """Align with training text spirit (name | categories | brand)."""
    name = (item.db_name or "").strip()
    if not name and item.plastic_info and isinstance(item.plastic_info, dict):
        name = (item.plastic_info.get("product_name") or "").strip()
    if not name:
        name = (item.normalized_name or item.raw_line or "").strip()
    if not name:
        name = "unknown product packaging"

    brand = item.brand
    if isinstance(brand, list):
        brand = ", ".join(str(b) for b in brand)
    brand = (str(brand).strip() if brand else "") or "inconnu"

    categories = _default_categories(chain, item.plastic_info if isinstance(item.plastic_info, dict) else None)

    chunks: list[str] = [f"name: {name}", f"brand: {brand}"]
    if categories:
        chunks.append(f"categories: {categories}")
    return " | ".join(chunks)


def embedding_input(text: str) -> str:
    return f"Instruct: {EMBEDDING_TASK}\nQuery: {text}"


def last_token_pool(last_hidden_states: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
    left_padding = attention_mask[:, -1].sum() == attention_mask.shape[0]
    if left_padding:
        return last_hidden_states[:, -1]
    sequence_lengths = attention_mask.sum(dim=1) - 1
    batch_size = last_hidden_states.shape[0]
    return last_hidden_states[
        torch.arange(batch_size, device=last_hidden_states.device),
        sequence_lengths,
    ]


def _max_memory_map(gpu_cap: str) -> dict[str, str] | None:
    if not gpu_cap:
        return None
    return {0: gpu_cap, "cpu": "256GiB"}


def _load_backend_locked() -> tuple[Any, Any, int]:
    global _backend
    if _backend is not None:
        return _backend
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cuda" and _empty_cuda_before_load:
        gc.collect()
        torch.cuda.empty_cache()

    load_path = _qwen_model_path
    if os.path.isdir(load_path):
        resolved = resolve_hf_hub_cache_dir(load_path)
        if resolved:
            load_path = resolved

    _gguf_path = "gguf" in load_path.lower()
    _dtype_env = os.getenv("QWEN_EMBEDDING_DTYPE", "").strip().lower()
    if _dtype_env == "auto" or (_gguf_path and _dtype_env not in ("float16", "float32", "bfloat16")):
        dt: Any = "auto"
    elif device == "cuda":
        dt = torch.bfloat16 if _dtype_env == "bfloat16" else torch.float16
    else:
        dt = torch.float32
    model_kwargs: dict[str, Any] = {
        "dtype": dt,
        "low_cpu_mem_usage": True,
        "trust_remote_code": True,
    }
    if device == "cuda":
        if _qwen_embedding_device_map in ("cuda", "gpu", "cuda:0", "gpu0", "single", "full"):
            model_kwargs["device_map"] = {"": 0}
        else:
            model_kwargs["device_map"] = "auto"
            mm = _max_memory_map(_qwen_max_memory_gpu)
            if mm is not None:
                model_kwargs["max_memory"] = mm
        if _qwen_attn and not _gguf_path:
            model_kwargs["attn_implementation"] = _qwen_attn

    print(f"Loading Qwen embedding model: {load_path} on {device} (device_map strategy={_qwen_embedding_device_map if device == 'cuda' else 'n/a'})...", flush=True)
    t0 = time.perf_counter()
    try:
        model = AutoModel.from_pretrained(load_path, **model_kwargs)
    except (TypeError, ValueError) as e:
        if "attn_implementation" in model_kwargs:
            print(f"Retrying without attn_implementation ({e})", flush=True)
            del model_kwargs["attn_implementation"]
            model = AutoModel.from_pretrained(load_path, **model_kwargs)
        else:
            raise
    tokenizer = AutoTokenizer.from_pretrained(
        load_path, padding_side="left", trust_remote_code=True
    )
    if device == "cpu":
        model.to(device)
    model.eval()
    cuda_bytes = sum(
        p.numel() * p.element_size() for p in model.parameters() if p.device.type == "cuda"
    )
    cpu_bytes = sum(
        p.numel() * p.element_size() for p in model.parameters() if p.device.type == "cpu"
    )
    dm = getattr(model, "hf_device_map", None)
    if isinstance(dm, dict) and dm:
        uniq = sorted({str(v) for v in dm.values()})
        print(
            f"Qwen embedding weights: ~{cuda_bytes / (1024**3):.2f} GiB on CUDA, "
            f"~{cpu_bytes / (1024**3):.2f} GiB on CPU; hf_device_map devices={uniq}",
            flush=True,
        )
    else:
        print(
            f"Qwen embedding model.device={getattr(model, 'device', '?')} "
            f"(weights on CUDA ~{cuda_bytes / (1024**3):.2f} GiB)",
            flush=True,
        )
    _backend = (model, tokenizer, _qwen_max_length)
    print(f"Qwen embedding model ready in {time.perf_counter() - t0:.1f}s.", flush=True)
    return _backend


def get_embedding_backend() -> tuple[Any, Any, int]:
    with _backend_lock:
        return _load_backend_locked()


def schedule_preload_embedding() -> None:
    """Background load while LLM extraction runs (``GPU_WARM_IDLE_OCR_LLM`` policy)."""
    global _preload_thread

    def _run() -> None:
        try:
            get_embedding_backend()
            print("Qwen embedding background preload finished.", flush=True)
        except Exception as e:
            print(f"Warning: Qwen embedding background preload failed: {e}", flush=True)

    with _backend_lock:
        if _backend is not None:
            return
    with _preload_lock:
        if _preload_thread is not None and _preload_thread.is_alive():
            return
        _preload_thread = threading.Thread(
            target=_run, name="qwen-embed-preload", daemon=True
        )
        _preload_thread.start()
        print("Qwen embedding background preload started.", flush=True)


def wait_embedding_ready(timeout: float = 900.0) -> None:
    """Block until background preload completes, or load synchronously."""
    global _preload_thread
    with _preload_lock:
        t = _preload_thread
    if t is not None and t.is_alive():
        print("Waiting for Qwen embedding preload...", flush=True)
        t.join(timeout=timeout)
        if t.is_alive():
            raise TimeoutError(
                f"Qwen embedding preload did not finish within {timeout}s"
            )
    with _preload_lock:
        _preload_thread = None
    get_embedding_backend()


def cancel_preload() -> None:
    """Best-effort: clear preload thread handle (daemon thread may still finish)."""
    global _preload_thread
    with _preload_lock:
        _preload_thread = None


def release_embedding_backend() -> None:
    global _backend
    with _backend_lock:
        old = _backend
        _backend = None
    if old is not None:
        model, tokenizer, _ = old
        try:
            del model
        except Exception:
            pass
        try:
            del tokenizer
        except Exception:
            pass
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    print("Qwen embedding backend released.", flush=True)


def release_embedding_if_configured_after_plastic() -> None:
    """Call from graph ``finally`` only when ``QWEN_RELEASE_EMBEDDING_AFTER_PLASTIC`` is true."""
    if _release_after_plastic:
        release_embedding_backend()


def embed_batch(model: Any, tokenizer: Any, max_length: int, texts: list[str]) -> np.ndarray:
    inputs = tokenizer(
        [embedding_input(t) for t in texts],
        padding=True,
        truncation=True,
        max_length=max_length,
        return_tensors="pt",
    ).to(model.device)
    with torch.inference_mode():
        outputs = model(**inputs)
        embeddings = last_token_pool(outputs.last_hidden_state, inputs["attention_mask"])
        embeddings = F.normalize(embeddings, p=2, dim=1)
        out = embeddings.to(torch.float32).cpu().numpy().astype(np.float32)
    del outputs, inputs, embeddings
    return out


def _get_regressor() -> Any:
    global _regressor
    with _regressor_lock:
        if _regressor is None:
            path = Path(_qwen_joblib_path)
            if not path.is_file():
                raise FileNotFoundError(f"Qwen+XGB joblib not found: {path}")
            print(f"Loading plastic regressor: {path}", flush=True)
            _regressor = joblib.load(path)
        return _regressor


def predict_plastic_weights_qwen(
    items: List[ReceiptItem],
    chain: Optional[str],
    *,
    batch_size: int | None = None,
) -> None:
    """
    Fills estimated_plastic_weight for items that pass the has_plastic gate.
    Mutates items in place.
    """
    reg = _get_regressor()
    model, tokenizer, max_length = get_embedding_backend()

    indices: list[int] = []
    texts: list[str] = []
    for i, item in enumerate(items):
        if getattr(item, "is_bulk", False) or not item.barcode:
            continue
        pinfo = item.plastic_info
        if not pinfo or not isinstance(pinfo, dict) or pinfo.get("error"):
            continue
        if not pinfo.get("has_plastic"):
            continue
        indices.append(i)
        texts.append(build_embed_text(item, chain))

    if not texts:
        return

    bs = max(1, batch_size if batch_size is not None else _embed_batch_size)
    chunks: list[np.ndarray] = []
    t_embed0 = time.perf_counter()
    for start in range(0, len(texts), bs):
        end = min(start + bs, len(texts))
        chunks.append(embed_batch(model, tokenizer, max_length, texts[start:end]))
        if end % 64 == 0 and torch.cuda.is_available():
            gc.collect()
            torch.cuda.empty_cache()
    print(
        f"Qwen plastic: embedded {len(texts)} lines in {time.perf_counter() - t_embed0:.2f}s.",
        flush=True,
    )
    X = np.vstack(chunks).astype(np.float32)
    preds = reg.predict(X)
    for idx, w in zip(indices, preds):
        val = float(w)
        if val > 0:
            items[idx].estimated_plastic_weight = val
