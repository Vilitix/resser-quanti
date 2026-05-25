"""
GPU residency policy for the receipt pipeline (16 GiB class cards).

When ``GPU_WARM_IDLE_OCR_LLM=1`` (default on CUDA):

- **Idle:** Ministral LLM + LightOn OCR loaded (~7 GiB; LLM warmed first).
- **OCR:** OCR inference, then **unload OCR only** (LLM stays loaded).
- **After extraction:** **Release LLM**, then start **async Qwen preload** during fuzzy/DB (CPU-bound).
- **Plastic:** Wait for Qwen, predict (no concurrent LLM).
- **Pipeline end:** Release Qwen, warm LLM + OCR again.

Qwen preload does **not** run during LLM inference (that exceeded 16 GiB VRAM).

Set ``GPU_WARM_IDLE_OCR_LLM=0`` for the legacy release-at-OCR-start behaviour.
"""

from __future__ import annotations

import os
import time

from pipeline_timing import step

_warm_idle = os.getenv("GPU_WARM_IDLE_OCR_LLM", "1").strip().lower() in (
    "1",
    "true",
    "yes",
)


def warm_idle_enabled() -> bool:
    try:
        import torch

        return _warm_idle and torch.cuda.is_available()
    except ImportError:
        return False


def warm_idle_gpu_models() -> None:
    """Load LLM then OCR for idle (no Qwen). Failures are logged per model."""
    if not warm_idle_enabled():
        return
    import ocr
    import pipelinellm

    with step("GPU idle warm-up (total)"):
        with step("idle warm LLM"):
            try:
                pipelinellm.get_llm()
            except Exception as e:
                print(f"Warning: idle LLM warm-up failed: {e}", flush=True)
        with step("idle warm OCR"):
            try:
                ocr.warm_ocr_model()
            except Exception as e:
                print(f"Warning: idle OCR warm-up failed: {e}", flush=True)
    print("GPU idle warm-up finished (see per-model timings above).", flush=True)


def prepare_for_ocr() -> None:
    """Before OCR on a new receipt (warm-idle mode)."""
    if not warm_idle_enabled():
        if _cuda_available():
            with step("legacy prepare_for_ocr (release Qwen/LLM)"):
                try:
                    import plastic_qwen_embed

                    plastic_qwen_embed.release_embedding_backend()
                except Exception:
                    pass
                try:
                    import pipelinellm

                    pipelinellm.release_llm()
                except Exception:
                    pass
                _empty_cuda_cache()
        return

    with step("prepare_for_ocr (release Qwen only)"):
        try:
            import plastic_qwen_embed

            plastic_qwen_embed.cancel_preload()
            plastic_qwen_embed.release_embedding_backend()
        except Exception:
            pass


def on_ocr_finished() -> None:
    """After OCR: unload OCR only. Qwen preload starts after LLM extraction."""
    import ocr

    with step("unload OCR after receipt"):
        ocr.maybe_unload_ocr_after_receipt()


def on_extraction_finished() -> None:
    """After LLM extract: free LLM VRAM, preload Qwen during fuzzy/DB steps."""
    if not warm_idle_enabled():
        return
    import pipelinellm
    import plastic_qwen_embed

    with step("post-extract release LLM + schedule Qwen preload"):
        pipelinellm.release_llm()
        _empty_cuda_cache()
        time.sleep(0.3)
        plastic_qwen_embed.schedule_preload_embedding()


def prepare_for_plastic() -> None:
    """Before plastic: ensure Qwen is ready (LLM already released after extract)."""
    if warm_idle_enabled():
        import plastic_qwen_embed

        with step("prepare_for_plastic (wait Qwen)"):
            plastic_qwen_embed.wait_embedding_ready()
    else:
        import pipelinellm

        with step("prepare_for_plastic (release LLM + load Qwen)"):
            pipelinellm.release_llm()
            import plastic_qwen_embed

            plastic_qwen_embed.wait_embedding_ready()
    _empty_cuda_cache()


def restore_idle_after_pipeline() -> None:
    """After any receipt: drop Qwen, warm LLM + OCR (best effort)."""
    if not warm_idle_enabled():
        return
    with step("restore idle GPU after pipeline"):
        try:
            import plastic_qwen_embed

            plastic_qwen_embed.cancel_preload()
            plastic_qwen_embed.release_embedding_backend()
        except Exception:
            pass
        try:
            import pipelinellm

            pipelinellm.release_llm()
        except Exception:
            pass
        _empty_cuda_cache()
        time.sleep(0.5)
        _empty_cuda_cache()
        try:
            warm_idle_gpu_models()
        except Exception as e:
            print(f"Warning: restore idle GPU models failed: {e}", flush=True)


def _cuda_available() -> bool:
    try:
        import torch

        return torch.cuda.is_available()
    except ImportError:
        return False


def _empty_cuda_cache() -> None:
    try:
        import gc

        import torch

        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass
