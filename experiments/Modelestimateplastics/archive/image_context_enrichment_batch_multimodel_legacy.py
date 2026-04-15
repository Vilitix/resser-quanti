#!/usr/bin/env python3
"""image_context_enrichment_batch.py

Run local vision models on a small image batch and save descriptive outputs.

Goal:
Produce richer image context (package type, visible text, size hints, material cues)
that can later be fused with OFF database fields for plastic-mass estimation.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import time
from io import BytesIO
from pathlib import Path
from typing import Any, Callable

from llama_cpp import Llama
from llama_cpp.llama_chat_format import (
    Llava16ChatHandler,
    MiniCPMv26ChatHandler,
    Qwen25VLChatHandler,
)

from clean2_llama_cpp import Gemma4VisionChatHandler

try:
    from PIL import Image

    HAS_PIL = True
except ImportError:
    HAS_PIL = False


DEFAULT_IMAGE_DIR = Path("/home/arthur/Desktop/resser-quanti/cleandataset/data/final_dataset")
DEFAULT_OUTPUT = Path("/home/arthur/Desktop/resser-quanti/experiments/Modelestimateplastics/image_context_enrichment_outputs.jsonl")

PROMPT = (
    "Describe this product image with concrete details useful for packaging estimation. "
    "Answer in 6 short lines labeled exactly: "
    "object, package_parts, visible_material_hints, visible_size_or_quantity_text, "
    "plastic_likelihood_by_part, notes_for_weight_estimation. "
    "If uncertain, say unknown instead of inventing details."
)

FALLBACK_PART_KEYWORDS = [
    "tray",
    "clamshell",
    "film",
    "wrap",
    "bag",
    "pouch",
    "bottle",
    "jar",
    "cup",
    "lid",
    "box",
    "carton",
    "can",
    "sleeve",
    "container",
]


def _encode_image(image_path: Path, max_dimension: int = 1024) -> str:
    if not HAS_PIL:
        raw = image_path.read_bytes()
        return base64.b64encode(raw).decode("utf-8")

    with Image.open(image_path) as img:
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        if max(img.size) > max_dimension:
            ratio = max_dimension / max(img.size)
            img = img.resize((int(img.width * ratio), int(img.height * ratio)), Image.Resampling.LANCZOS)

        buf = BytesIO()
        img.save(buf, format="JPEG", quality=85)
        return base64.b64encode(buf.getvalue()).decode("utf-8")


def _model_presets() -> dict[str, dict[str, Any]]:
    return {
        "gemma4_e4b_it": {
            "model_path": os.environ.get(
                "GEMMA4_E4B_MODEL_PATH",
                "/home/arthur/models/llama-cpp/gemma-4-e4b-it/gemma-4-e4b-it-Q4_K_M.gguf",
            ),
            "mmproj_path": os.environ.get(
                "GEMMA4_E4B_MMPROJ_PATH",
                "/home/arthur/models/llama-cpp/gemma-4-e4b-it/mmproj-gemma-4-e4b-it-bf16.gguf",
            ),
            "handler_factory": lambda mm: Gemma4VisionChatHandler(clip_model_path=mm, verbose=False),
            "stop": ["<turn|>", "<|channel|>", "```"],
        },
        "qwen2p5_vl_7b": {
            "model_path": os.environ.get(
                "QWEN25_MODEL_PATH",
                "/home/arthur/models/llama-cpp/qwen2.5-vl/Qwen2.5-VL-7B-Instruct-Q3_K_L.gguf",
            ),
            "mmproj_path": os.environ.get(
                "QWEN25_MMPROJ_PATH",
                "/home/arthur/.cache/models/qwen2.5-vl/mmproj.bin",
            ),
            "handler_factory": lambda mm: Qwen25VLChatHandler(clip_model_path=mm, verbose=False),
            "stop": ["<|im_end|>", "```"],
        },
        "qwen3p5_9b": {
            "model_path": os.environ.get(
                "QWEN35_9B_MODEL_PATH",
                "/home/arthur/models/llama-cpp/qwen3.5-9b-test/Qwen3.5-9B-Q4_K_M.gguf",
            ),
            "mmproj_path": os.environ.get(
                "QWEN35_9B_MMPROJ_PATH",
                "/home/arthur/models/llama-cpp/qwen3.5-9b-test/mmproj-Qwen3.5-9B-BF16.gguf",
            ),
            "handler_factory": lambda mm: Qwen25VLChatHandler(clip_model_path=mm, verbose=False),
            "stop": ["<|im_end|>", "```"],
        },
        "internvl2_5_4b": {
            "model_path": os.environ.get(
                "INTERNVL25_4B_MODEL_PATH",
                "/home/arthur/models/llama-cpp/internvl2_5-4b/InternVL2_5-4B-Q4_K_M.gguf",
            ),
            "mmproj_path": os.environ.get(
                "INTERNVL25_4B_MMPROJ_PATH",
                "/home/arthur/models/llama-cpp/internvl2_5-4b/mmproj-InternVL2_5-4B-f16.gguf",
            ),
            # InternVL repos are often Llava-compatible in llama.cpp wrappers.
            "handler_factory": lambda mm: Llava16ChatHandler(clip_model_path=mm, verbose=False),
        },
        "minicpm_v2_5": {
            "model_path": os.environ.get(
                "MINICPM_V25_MODEL_PATH",
                "/home/arthur/models/llama-cpp/minicpm-v2_5/ggml-model-Q3_K_M.gguf",
            ),
            "mmproj_path": os.environ.get(
                "MINICPM_V25_MMPROJ_PATH",
                "/home/arthur/models/llama-cpp/minicpm-v2_5/mmproj-model-f16.gguf",
            ),
            "handler_factory": lambda mm: MiniCPMv26ChatHandler(clip_model_path=mm, verbose=False),
        },
    }


def _build_model(model_path: str, mmproj_path: str, handler_factory: Callable[[str], Any], n_ctx: int) -> Llama:
    if not Path(model_path).exists():
        raise FileNotFoundError(f"Model file not found: {model_path}")
    if not Path(mmproj_path).exists():
        raise FileNotFoundError(f"mmproj file not found: {mmproj_path}")

    return Llama(
        model_path=model_path,
        chat_handler=handler_factory(mmproj_path),
        n_ctx=n_ctx,
        n_gpu_layers=-1,
        flash_attn=True,
        n_batch=512,
        verbose=False,
    )


def _clean_output(text: str) -> str:
    # Remove chat-format control tokens and markdown wrappers that some models emit.
    cleaned = text.replace("<|channel>thought", "").replace("<channel|>", "")
    cleaned = cleaned.replace("<|turn>", "").replace("<turn|>", "")
    cleaned = re.sub(r"```(?:json)?", "", cleaned, flags=re.I)
    cleaned = re.sub(r"constraint checklist.*", "", cleaned, flags=re.I | re.S)

    lines: list[str] = []
    for line in cleaned.splitlines():
        compact = line.strip()
        if not compact:
            continue
        compact = compact.replace("**", "")
        compact = re.sub(r"^[\-\*\d\.)\s]+", "", compact)
        lines.append(compact)

    return "\n".join(lines).strip()


def _normalize_enrichment_output(text: str) -> str:
    expected_labels = [
        "object",
        "package_parts",
        "visible_material_hints",
        "visible_size_or_quantity_text",
        "plastic_likelihood_by_part",
        "notes_for_weight_estimation",
    ]
    aliases = {
        "object": "object",
        "package parts": "package_parts",
        "package_parts": "package_parts",
        "visible material hints": "visible_material_hints",
        "visible_material_hints": "visible_material_hints",
        "visible size or quantity text": "visible_size_or_quantity_text",
        "visible_size_or_quantity_text": "visible_size_or_quantity_text",
        "plastic likelihood by part": "plastic_likelihood_by_part",
        "plastic_likelihood_by_part": "plastic_likelihood_by_part",
        "notes for weight estimation": "notes_for_weight_estimation",
        "notes_for_weight_estimation": "notes_for_weight_estimation",
    }

    values = {label: "unknown" for label in expected_labels}

    def _is_placeholder(value: str) -> bool:
        return value.strip().lower() in {"yes", "yes.", "no", "no.", "unknown", "unknown."}

    def _extract_with_patterns(source_text: str, patterns: list[str]) -> str | None:
        for pattern in patterns:
            match = re.search(pattern, source_text, flags=re.I)
            if not match:
                continue
            candidate = match.group(1).strip(" .;")
            if candidate and not _is_placeholder(candidate):
                return candidate
        return None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or ":" not in line:
            continue

        key_raw, value_raw = line.split(":", 1)
        normalized_key = re.sub(r"[^a-z_ ]", "", key_raw.lower()).strip()
        normalized_key = re.sub(r"\s+", " ", normalized_key)
        canonical_key = aliases.get(normalized_key)
        if canonical_key is None:
            continue

        value = value_raw.strip() or "unknown"
        if _is_placeholder(value):
            continue
        values[canonical_key] = value

    # Recovery pass for prose answers that do not follow exact labels.
    if values["object"] == "unknown":
        recovered = _extract_with_patterns(
            text,
            [
                r"(?:determine|identify)\s+the\s+object\s*:\s*([^\n]+)",
                r"object\s*:\s*([^\n]+)",
            ],
        )
        if recovered:
            values["object"] = recovered

    if values["package_parts"] == "unknown":
        recovered = _extract_with_patterns(
            text,
            [
                r"(?:identify|determine)\s+package\s+parts\s*:\s*([^\n]+)",
                r"package\s+parts\s*:\s*([^\n]+)",
                r"package_parts\s*:\s*([^\n]+)",
            ],
        )
        if recovered:
            values["package_parts"] = recovered

    if values["visible_material_hints"] == "unknown":
        recovered = _extract_with_patterns(
            text,
            [
                r"(?:identify|check)\s+material\s+hints\s*:\s*([^\n]+)",
                r"visible\s+material\s+hints\s*:\s*([^\n]+)",
                r"visible_material_hints\s*:\s*([^\n]+)",
            ],
        )
        if recovered:
            values["visible_material_hints"] = recovered

    if values["visible_size_or_quantity_text"] == "unknown":
        recovered = _extract_with_patterns(
            text,
            [
                r"(?:identify|check)\s+text\s*:\s*([^\n]+)",
                r"(?:identify|check)\s+size\s*/?\s*quantity\s+text\s*:\s*([^\n]+)",
                r"visible\s+size\s+or\s+quantity\s+text\s*:\s*([^\n]+)",
                r"visible_size_or_quantity_text\s*:\s*([^\n]+)",
            ],
        )
        if recovered:
            values["visible_size_or_quantity_text"] = recovered

    if values["plastic_likelihood_by_part"] == "unknown":
        recovered = _extract_with_patterns(
            text,
            [
                r"plastic\s+likelihood\s*(?:by\s+part)?\s*:\s*([^\n]+)",
                r"plastic_likelihood_by_part\s*:\s*([^\n]+)",
            ],
        )
        if recovered:
            values["plastic_likelihood_by_part"] = recovered

    if values["notes_for_weight_estimation"] == "unknown":
        recovered = _extract_with_patterns(
            text,
            [
                r"estimate\s+weight\s+notes\s*:\s*([^\n]+)",
                r"weight\s+estimation\s+notes\s*:\s*([^\n]+)",
                r"notes\s+for\s+weight\s+estimation\s*:\s*([^\n]+)",
                r"notes_for_weight_estimation\s*:\s*([^\n]+)",
            ],
        )
        if recovered:
            values["notes_for_weight_estimation"] = recovered

    # Heuristic fallback for models that answer in prose or miss one label.
    lowered_text = text.lower()
    if values["package_parts"] == "unknown":
        found_parts = [kw for kw in FALLBACK_PART_KEYWORDS if re.search(rf"\b{re.escape(kw)}\b", lowered_text)]
        if found_parts:
            values["package_parts"] = ", ".join(dict.fromkeys(found_parts))

    if values["plastic_likelihood_by_part"] == "unknown":
        lower_parts = values["package_parts"].lower()
        if values["package_parts"] != "unknown" and any(
            token in lower_parts for token in ["tray", "clamshell", "film", "wrap", "bag", "pouch", "bottle", "cup", "lid", "container"]
        ):
            values["plastic_likelihood_by_part"] = "Likely plastic for listed parts"

    return "\n".join(f"{label}: {values[label]}" for label in expected_labels)


def run_image_enrichment_batch(
    image_dir: Path,
    model_keys: list[str],
    limit: int,
    output_path: Path,
    n_ctx: int = 2048,
    max_tokens: int = 140,
    temp: float = 0.1,
) -> list[dict[str, Any]]:
    presets = _model_presets()
    images = sorted(
        [p for p in image_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
    )[:limit]

    if not images:
        raise RuntimeError(f"No images found in {image_dir}")

    results: list[dict[str, Any]] = []

    for model_key in model_keys:
        if model_key not in presets:
            print(f"[skip] Unknown model preset: {model_key}")
            continue

        preset = presets[model_key]
        model_path = os.path.expanduser(preset["model_path"])
        mmproj_path = os.path.expanduser(preset["mmproj_path"])
        stop = preset.get("stop")

        print(f"\n=== Loading {model_key} ===")
        try:
            llm = _build_model(
                model_path=model_path,
                mmproj_path=mmproj_path,
                handler_factory=preset["handler_factory"],
                n_ctx=n_ctx,
            )
            model_error = None
        except Exception as exc:
            llm = None
            model_error = str(exc)
            print(f"[error] {model_key}: {model_error}")

        for idx, image_path in enumerate(images, start=1):
            if llm is None:
                results.append(
                    {
                        "model_key": model_key,
                        "image": image_path.name,
                        "status": "model_unavailable",
                        "error": model_error,
                    }
                )
                continue

            image_b64 = _encode_image(image_path)
            image_url = f"data:image/jpeg;base64,{image_b64}"
            messages = [
                {"role": "system", "content": "You are a precise packaging-analysis vision assistant."},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": PROMPT},
                        {"type": "image_url", "image_url": {"url": image_url}},
                    ],
                },
            ]

            t0 = time.perf_counter()
            try:
                response = llm.create_chat_completion(
                    messages=messages,
                    temperature=temp,
                    max_tokens=max_tokens,
                    stop=stop,
                    stream=False,
                )
                elapsed = time.perf_counter() - t0
                raw_text = response["choices"][0]["message"]["content"]
                text = _clean_output(raw_text)
                text = _normalize_enrichment_output(text)
                usage = response.get("usage", {})
                results.append(
                    {
                        "model_key": model_key,
                        "image": image_path.name,
                        "status": "ok",
                        "output": text,
                        "raw_output": raw_text,
                        "prompt_tokens": usage.get("prompt_tokens", 0),
                        "completion_tokens": usage.get("completion_tokens", 0),
                        "elapsed_seconds": round(elapsed, 4),
                    }
                )
                print(f"[{model_key}] {idx}/{len(images)} {image_path.name} ok ({elapsed:.2f}s)")
            except Exception as exc:
                elapsed = time.perf_counter() - t0
                results.append(
                    {
                        "model_key": model_key,
                        "image": image_path.name,
                        "status": "error",
                        "error": str(exc),
                        "elapsed_seconds": round(elapsed, 4),
                    }
                )
                print(f"[{model_key}] {idx}/{len(images)} {image_path.name} error: {exc}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        for row in results:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    return results


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Batch image-context enrichment across local VLM presets.")
    parser.add_argument("--image-dir", default=str(DEFAULT_IMAGE_DIR), help="Directory containing product images.")
    parser.add_argument(
        "--models",
        default="gemma4_e4b_it,qwen2p5_vl_7b,qwen3p5_9b",
        help="Comma-separated model keys to run.",
    )
    parser.add_argument("--limit", type=int, default=10, help="Number of images to process.")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Output JSONL path.")
    parser.add_argument("--n-ctx", type=int, default=2048, help="Context length.")
    parser.add_argument("--max-tokens", type=int, default=220, help="Maximum generation tokens.")
    parser.add_argument("--temp", type=float, default=0.1, help="Sampling temperature.")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    model_keys = [m.strip() for m in args.models.split(",") if m.strip()]

    results = run_image_enrichment_batch(
        image_dir=Path(args.image_dir),
        model_keys=model_keys,
        limit=args.limit,
        output_path=Path(args.output),
        n_ctx=args.n_ctx,
        max_tokens=args.max_tokens,
        temp=args.temp,
    )

    ok = sum(1 for r in results if r.get("status") == "ok")
    err = sum(1 for r in results if r.get("status") == "error")
    missing = sum(1 for r in results if r.get("status") == "model_unavailable")
    print("\nDone")
    print(f"output: {args.output}")
    print(f"ok={ok}, errors={err}, model_unavailable={missing}, total={len(results)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
