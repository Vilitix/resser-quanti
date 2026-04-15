#!/usr/bin/env python3
"""clean2_llama_cpp.py

Reusable llama.cpp experiment for packaging extraction.

What it does
------------
* Runs a multimodal llama.cpp model on one image or a folder of images.
* Normalizes the output into a fixed JSON schema for downstream use.
* Exposes a `clean2()` function and two preset model configs.

Default presets
---------------
* `qwen2p5_vl_7b`: working baseline for your 16GB GPU.
* `qwen3p5_9b`: second llama.cpp candidate; requires local files you download.
* `gemma4_e4b_it`: third Gemma 4 vision preset for your 16GB GPU.

Example
-------
    python experiments/Modelestimateplastics/clean2_llama_cpp.py \
        --model qwen2p5_vl_7b \
        --image /home/arthur/Desktop/resser-quanti/cleandataset/data/final_dataset/76408335.jpg
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from io import BytesIO
from typing import Any, Callable

try:
    from PIL import Image

    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import llama_cpp
    from llama_cpp import Llama
    from llama_cpp.llama_chat_format import Qwen25VLChatHandler

    HAS_LLAMA_CPP = True
except ImportError:
    HAS_LLAMA_CPP = False
    Llama = object  # type: ignore[assignment]
    Qwen25VLChatHandler = object  # type: ignore[assignment]


DEFAULT_IMAGE = "/home/arthur/Desktop/resser-quanti/cleandataset/data/final_dataset/76408335.jpg"
DEFAULT_GEMMA4_MODEL = os.environ.get(
    "GEMMA4_E4B_MODEL_PATH",
    "/home/arthur/models/llama-cpp/gemma-4-e4b-it/gemma-4-e4b-it-Q4_K_M.gguf",
)
DEFAULT_GEMMA4_MMPROJ = os.environ.get(
    "GEMMA4_E4B_MMPROJ_PATH",
    "/home/arthur/models/llama-cpp/gemma-4-e4b-it/mmproj-gemma-4-e4b-it-bf16.gguf",
)
DEFAULT_Q25_MODEL = os.environ.get(
    "QWEN25_MODEL_PATH",
    "/home/arthur/models/llama-cpp/qwen2.5-vl/Qwen2.5-VL-7B-Instruct-Q3_K_L.gguf",
)
DEFAULT_Q25_MMPROJ = os.environ.get(
    "QWEN25_MMPROJ_PATH",
    "/home/arthur/.cache/models/qwen2.5-vl/mmproj.bin",
)
DEFAULT_Q35_MODEL = os.environ.get(
    "QWEN35_9B_MODEL_PATH",
    "/home/arthur/models/llama-cpp/qwen3.5-9b-test/Qwen3.5-9B-Q4_K_M.gguf",
)
DEFAULT_Q35_MMPROJ = os.environ.get(
    "QWEN35_9B_MMPROJ_PATH",
    "/home/arthur/models/llama-cpp/qwen3.5-9b-test/mmproj-Qwen3.5-9B-BF16.gguf",
)

MIN_GEMMA4_LLAMA_CPP_VERSION = "0.3.20"

PROMPT = (
    "Return ONLY valid JSON. Use this schema: "
    '{"plastics":[{"package_type":"cup|tray|lid|bag|box|bottle|jar|can|pouch|tube|pack|container","plastic_type":"PET|PP|PE|HDPE|LDPE|PVC|PS|PLA|OTHER|UNKNOWN","weight_grams":"exact visible weight of this plastic item or UNKNOWN","confidence":"low|medium|high"}]} '
    "If there is more than one plastic item, include one object per item, for example a cup and a lid as separate objects. "
    "Only include items that are clearly plastic. If no plastic is visible, return {} exactly. "
    "Do not include non-plastic items. Do not add markdown, explanations, or thinking."
)


@dataclass(frozen=True)
class ModelPreset:
    key: str
    model_path: str
    mmproj_path: str
    label: str
    handler_factory: Callable[[str], Any]
    min_llama_cpp_version: str | None = None


class Gemma4VisionChatHandler(Qwen25VLChatHandler):
    DEFAULT_SYSTEM_MESSAGE = "You are a precise vision assistant."

    CHAT_FORMAT = (
        "{% for message in messages %}"
        "{% if message.role == 'system' %}"
        "<|turn>system\n"
        "{{ message.content | trim }}"
        "\n<turn|>\n"
        "{% endif %}"
        "{% if message.role == 'user' %}"
        "<|turn>user\n"
        "{% if message.content is string %}"
        "{{ message.content | trim }}"
        "{% endif %}"
        "{% if message.content is iterable %}"
        "{% for content in message.content %}"
        "{% if content.type == 'image_url' %}"
        "{% if content.image_url is string %}"
        "{{ content.image_url }}\n"
        "{% endif %}"
        "{% if content.image_url is mapping %}"
        "{{ content.image_url.url }}\n"
        "{% endif %}"
        "{% endif %}"
        "{% if content.type == 'text' %}"
        "{{ content.text | trim }}"
        "{% endif %}"
        "{% endfor %}"
        "{% endif %}"
        "<turn|>\n"
        "{% endif %}"
        "{% if message.role == 'assistant' %}"
        "<|turn>model\n"
        "{{ message.content }}"
        "<turn|>\n"
        "{% endif %}"
        "{% endfor %}"
        "{% if add_generation_prompt %}"
        "<|turn>model\n"
        "<|channel>thought\n<channel|>"
        "{% endif %}"
    )


MODEL_PRESETS: dict[str, ModelPreset] = {
    "gemma4_e4b_it": ModelPreset(
        key="gemma4_e4b_it",
        model_path=DEFAULT_GEMMA4_MODEL,
        mmproj_path=DEFAULT_GEMMA4_MMPROJ,
        label="Gemma 4 E4B-it (GGUF + mmproj)",
        handler_factory=lambda mmproj: Gemma4VisionChatHandler(clip_model_path=mmproj, verbose=False),
        min_llama_cpp_version=MIN_GEMMA4_LLAMA_CPP_VERSION,
    ),
    "qwen2p5_vl_7b": ModelPreset(
        key="qwen2p5_vl_7b",
        model_path=DEFAULT_Q25_MODEL,
        mmproj_path=DEFAULT_Q25_MMPROJ,
        label="Qwen2.5-VL-7B (GGUF + mmproj)",
        handler_factory=lambda mmproj: Qwen25VLChatHandler(clip_model_path=mmproj, verbose=False),
    ),
    "qwen3p5_9b": ModelPreset(
        key="qwen3p5_9b",
        model_path=DEFAULT_Q35_MODEL,
        mmproj_path=DEFAULT_Q35_MMPROJ,
        label="Qwen3.5-9B (GGUF + mmproj)",
        handler_factory=lambda mmproj: Qwen25VLChatHandler(clip_model_path=mmproj, verbose=False),
    ),
}


def _expand(path: str) -> str:
    return os.path.expanduser(path)


def _ensure_exists(path: str, kind: str) -> None:
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"{kind} not found: {path}. Set the matching env var or pass a different preset."
        )


def _encode_image(image_path: str, max_dimension: int = 1024) -> str:
    if not HAS_PIL:
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode("utf-8")

    with Image.open(image_path) as img:
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        if max(img.size) > max_dimension:
            ratio = max_dimension / max(img.size)
            new_size = (int(img.width * ratio), int(img.height * ratio))
            img = img.resize(new_size, Image.Resampling.LANCZOS)

        buffered = BytesIO()
        img.save(buffered, format="JPEG", quality=85)
        return base64.b64encode(buffered.getvalue()).decode("utf-8")


def _extract_json_payload(text: str) -> Any | None:
    match = re.search(r"\{.*\}|\[.*\]", text, re.S)
    if not match:
        return None

    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def _package_hint(item_text: str) -> str:
    lower = item_text.lower()
    for candidate in ["cup", "tray", "lid", "bag", "box", "bottle", "jar", "can", "pouch", "tube", "pack", "container"]:
        if candidate in lower:
            return candidate
    return "unknown"


def _plastic_hint(item_text: str) -> str:
    lower = item_text.lower()
    hints = [
        ("pet", "PET"),
        ("polyethylene", "PE"),
        ("polypropylene", "PP"),
        ("hdpe", "HDPE"),
        ("ldpe", "LDPE"),
        ("pvc", "PVC"),
        ("polystyrene", "PS"),
        ("pla", "PLA"),
        ("pp ", "PP"),
        ("pe ", "PE"),
    ]
    for needle, label in hints:
        if needle in lower:
            return label
    if "plastic" in lower:
        return "OTHER"
    return "UNKNOWN"


def _weight_hint(item_text: str) -> str:
    match = re.search(r"(\d+[\.,]?\d*\s?(?:g|kg|ml|l|cl))", item_text, re.I)
    return match.group(1) if match else "UNKNOWN"


def _confidence_hint(item_text: str) -> str:
    lower = item_text.lower()
    if any(token in lower for token in ["exact", "clearly", "obvious", "visible"]):
        return "high"
    if any(token in lower for token in ["likely", "probably", "appears", "seems"]):
        return "medium"
    return "low"


def _normalize_response(text: str) -> dict[str, Any]:
    """Convert a free-form answer into the target JSON schema."""
    raw = text.strip()
    lowered = raw.lower()

    # If the model already says there is no plastic, return the empty JSON object.
    if any(token in lowered for token in ["no plastic", "without plastic", "nothing plastic", "no visible plastic"]):
        return {}

    # Split the answer into rough item chunks so one response can yield multiple objects.
    chunks = [chunk.strip() for chunk in re.split(r"\n+|\r+|;|\|", raw) if chunk.strip()]
    if len(chunks) == 1:
        chunks = [chunk.strip() for chunk in re.split(r"(?i)\b(?:and|then|also)\b", raw) if chunk.strip()]

    items: list[dict[str, Any]] = []
    for chunk in chunks:
        package_type = _package_hint(chunk)
        plastic_type = _plastic_hint(chunk)
        weight_text = _weight_hint(chunk)

        if package_type == "unknown" and plastic_type == "UNKNOWN" and weight_text == "UNKNOWN":
            continue

        confidence = _confidence_hint(chunk)
        if weight_text != "UNKNOWN":
            confidence = "high"
        elif plastic_type != "UNKNOWN" and package_type != "unknown":
            confidence = max(confidence, "medium", key=["low", "medium", "high"].index)

        items.append(
            {
                "package_type": package_type,
                "plastic_type": plastic_type,
                "weight_grams": weight_text,
                "confidence": confidence,
            }
        )

    if not items:
        return {}

    return {"plastics": items}


def _normalize_item(item: dict[str, Any]) -> dict[str, Any] | None:
    if not isinstance(item, dict):
        return None

    package_type = str(item.get("package_type", item.get("package", "unknown"))).strip().lower() or "unknown"
    if package_type not in {"cup", "tray", "lid", "bag", "box", "bottle", "jar", "can", "pouch", "tube", "pack", "container", "unknown"}:
        package_type = _package_hint(package_type)

    plastic_type = str(item.get("plastic_type", item.get("plastic_material", "UNKNOWN"))).strip().upper() or "UNKNOWN"
    if plastic_type not in {"PET", "PP", "PE", "HDPE", "LDPE", "PVC", "PS", "PLA", "OTHER", "UNKNOWN"}:
        plastic_type = _plastic_hint(plastic_type)

    weight_value = str(item.get("weight_grams", item.get("weight_or_volume_text", "UNKNOWN"))).strip()
    if not weight_value:
        weight_value = "UNKNOWN"

    confidence = str(item.get("confidence", "low")).strip().lower()
    if confidence not in {"low", "medium", "high"}:
        confidence = "low"

    if package_type == "unknown" and plastic_type == "UNKNOWN" and weight_value == "UNKNOWN":
        return None

    return {
        "package_type": package_type,
        "plastic_type": plastic_type,
        "weight_grams": weight_value,
        "confidence": confidence,
    }


def _version_tuple(version_text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", version_text)[:3])


def build_llama_model(
    model_path: str,
    mmproj_path: str,
    handler_factory: Callable[[str], Any],
    n_ctx: int = 2048,
    min_llama_cpp_version: str | None = None,
) -> Llama:
    if not HAS_LLAMA_CPP:
        raise ImportError("llama-cpp-python is not installed in this environment.")

    _ensure_exists(model_path, "Model file")
    _ensure_exists(mmproj_path, "mmproj file")

    if min_llama_cpp_version is not None:
        current_version = getattr(llama_cpp, "__version__", "0.0.0")
        if _version_tuple(current_version) < _version_tuple(min_llama_cpp_version):
            raise RuntimeError(
                "This Gemma 4 preset needs llama-cpp-python "
                f"{min_llama_cpp_version}+ with CUDA 12.8 support. "
                f"Current version: {current_version}. "
                "Use the new Gemma 4 env or upgrade qwen35 to the cu128 wheel."
            )

    chat_handler = handler_factory(mmproj_path)
    return Llama(
        model_path=model_path,
        chat_handler=chat_handler,
        n_ctx=n_ctx,
        n_gpu_layers=-1,
        flash_attn=True,
        n_batch=512,
        verbose=False,
    )


def clean2(image_path: str, model_key: str = "qwen2p5_vl_7b", n_ctx: int = 2048, max_tokens: int = 96, temp: float = 0.1) -> dict[str, Any]:
    """Run the clean2 experiment on a single image and return normalized JSON."""
    if model_key not in MODEL_PRESETS:
        raise KeyError(f"Unknown model preset: {model_key}. Available: {', '.join(MODEL_PRESETS)}")

    preset = MODEL_PRESETS[model_key]
    model_path = _expand(preset.model_path)
    mmproj_path = _expand(preset.mmproj_path)
    image_path = _expand(image_path)

    llm = build_llama_model(
        model_path=model_path,
        mmproj_path=mmproj_path,
        handler_factory=preset.handler_factory,
        n_ctx=n_ctx,
        min_llama_cpp_version=preset.min_llama_cpp_version,
    )

    image_b64 = _encode_image(image_path)
    image_url = f"data:image/jpeg;base64,{image_b64}"
    messages = [
        {
            "role": "system",
            "content": "You are a precise vision assistant. Return only the requested JSON fields.",
        },
        {
            "role": "user",
            "content": [
                {"type": "text", "text": PROMPT},
                {"type": "image_url", "image_url": {"url": image_url}},
            ],
        },
    ]

    start_time = time.time()
    response = llm.create_chat_completion(
        messages=messages,
        temperature=temp,
        max_tokens=max_tokens,
        stream=False,
    )
    elapsed = time.time() - start_time

    raw_text = response["choices"][0]["message"]["content"]
    parsed = _extract_json_payload(raw_text)

    if isinstance(parsed, dict) and not parsed:
        normalized: dict[str, Any] = {}
    elif isinstance(parsed, dict) and "plastics" in parsed:
        normalized = {
            "plastics": [
                cleaned
                for cleaned in (
                    _normalize_item(item)
                    for item in parsed.get("plastics", [])
                    if isinstance(item, dict)
                )
                if cleaned is not None
            ]
        }
        if not normalized["plastics"]:
            normalized = {}
    elif isinstance(parsed, list):
        normalized = {
            "plastics": [
                cleaned
                for cleaned in (
                    _normalize_item(item)
                    for item in parsed
                    if isinstance(item, dict)
                )
                if cleaned is not None
            ]
        }
        if not normalized["plastics"]:
            normalized = {}
    else:
        normalized = _normalize_response(raw_text)

    usage = response.get("usage", {}) if isinstance(response, dict) else {}
    result = {
        "model_key": model_key,
        "model_label": preset.label,
        "image_path": image_path,
        "raw_text": raw_text,
        "normalized": normalized,
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
        "elapsed_seconds": round(elapsed, 4),
        "overall_tps": round((usage.get("completion_tokens", 0) / elapsed), 2) if elapsed > 0 else 0.0,
    }
    return result


def compare_three(
    image_path: str,
    first_model: str = "qwen2p5_vl_7b",
    second_model: str = "qwen3p5_9b",
    third_model: str = "gemma4_e4b_it",
) -> list[dict[str, Any]]:
    return [
        clean2(image_path=image_path, model_key=first_model),
        clean2(image_path=image_path, model_key=second_model),
        clean2(image_path=image_path, model_key=third_model),
    ]


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="clean2 llama.cpp experiment for packaging extraction.")
    parser.add_argument("--image", default=DEFAULT_IMAGE, help="Path to one image to analyze.")
    parser.add_argument("--model", default="qwen2p5_vl_7b", choices=sorted(MODEL_PRESETS.keys()), help="Model preset to use.")
    parser.add_argument("--compare", action="store_true", help="Run both presets and print a side-by-side comparison.")
    parser.add_argument("--n-ctx", type=int, default=2048, help="Context length.")
    parser.add_argument("--max-tokens", type=int, default=96, help="Maximum output tokens.")
    parser.add_argument("--temp", type=float, default=0.1, help="Sampling temperature.")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()

    if not HAS_LLAMA_CPP:
        print("llama-cpp-python is not installed.")
        return 1

    if not os.path.exists(_expand(args.image)):
        print(f"Image not found: {args.image}")
        return 1

    print(f"Using image: {args.image}")

    if args.compare:
        outputs = compare_three(
            image_path=args.image,
            first_model="qwen2p5_vl_7b",
            second_model="qwen3p5_9b",
            third_model="gemma4_e4b_it",
        )
        print(json.dumps(outputs, indent=2, ensure_ascii=False))
        return 0

    output = clean2(
        image_path=args.image,
        model_key=args.model,
        n_ctx=args.n_ctx,
        max_tokens=args.max_tokens,
        temp=args.temp,
    )
    print(json.dumps(output, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())