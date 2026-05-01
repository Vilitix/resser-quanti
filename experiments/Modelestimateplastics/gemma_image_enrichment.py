#!/usr/bin/env python3
"""Gemma-only image context enrichment utilities.

This module centralizes model loading, prompt execution, and robust output
normalization for `google/gemma-4-E4B-it` GGUF + mmproj in llama.cpp.
"""

from __future__ import annotations

import base64
import json
import os
import re
import time
from io import BytesIO
from pathlib import Path
from typing import Any

from llama_cpp import Llama

from clean2_llama_cpp import Gemma4VisionChatHandler

try:
    from PIL import Image

    HAS_PIL = True
except ImportError:
    HAS_PIL = False


DEFAULT_GEMMA_MODEL = os.environ.get(
    "GEMMA4_E4B_MODEL_PATH",
    "/home/arthur/models/llama-cpp/gemma-4-e4b-it/gemma-4-e4b-it-Q4_K_M.gguf",
)
DEFAULT_GEMMA_MMPROJ = os.environ.get(
    "GEMMA4_E4B_MMPROJ_PATH",
    "/home/arthur/models/llama-cpp/gemma-4-e4b-it/mmproj-gemma-4-e4b-it-bf16.gguf",
)

PROMPT = (
    "Describe only what is visibly present in this product image. "
    "Do not estimate weight, do not infer hidden/internal contents, and do not explain reasoning. "
    "Output exactly 6 lines, one label per line, and no extra text before or after the 6 lines. "
    "Use exactly these labels in this order: "
    "object, package_parts, visible_material_hints, visible_size_or_quantity_text, "
    "plastic_likelihood_by_part, notes_for_weight_estimation. "
    "Use this strict format: "
    "object must be a short visible description only. "
    "package_parts must be comma-separated tokens from [tray,lid,film,bag,bottle,cap,cup,wrap,box,carton,container,jar,can,sleeve,clamshell,pouch,sachet,unknown]. "
    "visible_material_hints must be comma-separated tokens from [plastic,pet,pp,pe,hdpe,ldpe,pvc,ps,paper,cardboard,glass,metal,foil,laminate,clear,dark,opaque,unknown]. "
    "visible_size_or_quantity_text must contain only visible text such as 500g, 1L, x4, 2 pieces, or unknown. "
    "plastic_likelihood_by_part must be comma-separated part=level pairs where level is one of [high,medium,low,unknown], e.g. tray=high,lid=medium. "
    "notes_for_weight_estimation must start exactly with category=<frozen|snack|fresh_produce|ready_meal|beverage|unknown>;fill_level=<high|medium|low|unknown>; then optional visible note text. "
    "Do not copy the full allowed token lists into output. "
    "Use at most 4 package_parts tokens and at most 5 visible_material_hints tokens. "
    "Use best-effort visible cues: if a part is visible but material is uncertain, still provide likely hints and non-unknown likelihood levels. "
    "Reserve unknown only when the image truly gives no usable clue. "
    "Keep tokens canonical and compact. "
)

STOP = ["<turn|>", "<|channel|>", "```"]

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

EXPECTED_LABELS = [
    "object",
    "package_parts",
    "visible_material_hints",
    "visible_size_or_quantity_text",
    "plastic_likelihood_by_part",
    "notes_for_weight_estimation",
]

ALIASES = {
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


def encode_image(image_path: Path, max_dimension: int = 1024) -> str:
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


def build_gemma_model(model_path: str, mmproj_path: str, n_ctx: int = 2048) -> Llama:
    model_path = os.path.expanduser(model_path)
    mmproj_path = os.path.expanduser(mmproj_path)

    if not Path(model_path).exists():
        raise FileNotFoundError(f"Model file not found: {model_path}")
    if not Path(mmproj_path).exists():
        raise FileNotFoundError(f"mmproj file not found: {mmproj_path}")

    return Llama(
        model_path=model_path,
        chat_handler=Gemma4VisionChatHandler(clip_model_path=mmproj_path, verbose=False),
        n_ctx=n_ctx,
        n_gpu_layers=-1,
        flash_attn=True,
        n_batch=512,
        verbose=False,
    )


def clean_output(text: str) -> str:
    cleaned = text.replace("<|channel>thought", "").replace("<channel|>", "")
    cleaned = cleaned.replace("<|turn>", "").replace("<turn|>", "")
    cleaned = re.sub(r"```(?:json)?", "", cleaned, flags=re.I)
    cleaned = re.sub(r"constraint checklist.*", "", cleaned, flags=re.I | re.S)
    cleaned = re.sub(r"^(?:analyze|describe|identify|note|assess|estimate).*?:\s*", "", cleaned, flags=re.I | re.M)

    lines: list[str] = []
    for line in cleaned.splitlines():
        compact = line.strip()
        if not compact:
            continue
        compact = compact.replace("**", "")
        compact = re.sub(r"^[\-\*\d\.)\s]+", "", compact)
        lines.append(compact)

    return "\n".join(lines).strip()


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


def _pick_tokens(text: str, vocab: list[str]) -> list[str]:
    lower = text.lower()
    out: list[str] = []
    for token in vocab:
        if re.search(rf"\b{re.escape(token)}\b", lower):
            out.append(token)
    return out


def _normalize_plastic_likelihood(package_parts: str, plastic_text: str) -> str:
    part_vocab = [
        "tray", "lid", "film", "bag", "bottle", "cap", "cup", "wrap", "box", "carton", "container", "jar", "can", "sleeve", "clamshell", "pouch", "sachet",
    ]
    levels = ["high", "medium", "low", "unknown"]

    explicit_pairs: list[str] = []
    for piece in re.split(r",|;", plastic_text):
        piece = piece.strip().lower()
        if "=" not in piece:
            continue
        part, level = [p.strip() for p in piece.split("=", 1)]
        if part in part_vocab and level in levels:
            explicit_pairs.append(f"{part}={level}")

    if explicit_pairs:
        return ",".join(dict.fromkeys(explicit_pairs))

    parts = _pick_tokens(package_parts, part_vocab)
    if not parts:
        parts = _pick_tokens(plastic_text, part_vocab)
    if not parts:
        return "unknown"

    lower = plastic_text.lower()
    if "high" in lower:
        guessed = "high"
    elif "medium" in lower:
        guessed = "medium"
    elif "low" in lower:
        guessed = "low"
    else:
        guessed = "unknown"

    return ",".join(f"{p}={guessed}" for p in parts)


def _normalize_notes(notes: str, context_text: str = "") -> str:
    lower = notes.lower()
    context_lower = context_text.lower()
    categories = ["frozen", "snack", "fresh_produce", "ready_meal", "beverage"]
    fill_levels = ["high", "medium", "low"]

    category = "unknown"
    for cat in categories:
        if cat.replace("_", " ") in lower or cat in lower:
            category = cat
            break

    if category == "unknown":
        category_aliases = {
            "frozen": ["frozen", "surgel", "congel", "ice", "glace"],
            "snack": ["snack", "chips", "biscuit", "cookie", "nuts", "bar"],
            "fresh_produce": ["salad", "lettuce", "fruit", "vegetable", "fresh", "mache", "produce"],
            "ready_meal": ["pizza", "ravioli", "nems", "prepared", "ready meal", "poele"],
            "beverage": ["juice", "drink", "beverage", "lait", "milk", "soda"],
        }
        for cat, aliases in category_aliases.items():
            if any(alias in context_lower for alias in aliases):
                category = cat
                break

    fill = "unknown"
    for level in fill_levels:
        if re.search(rf"\b{level}\b", lower):
            fill = level
            break

    if fill == "unknown":
        if any(token in context_lower for token in ["full", "filled", "packed", "dominated", "bulk"]):
            fill = "high"
        elif any(token in context_lower for token in ["half", "partially", "mid"]):
            fill = "medium"

    # Keep only compact trailing notes after standardized tags.
    trailing = notes.strip()
    trailing = re.sub(r"^category\s*=\s*[^;]+;?", "", trailing, flags=re.I).strip()
    trailing = re.sub(r"^fill_level\s*=\s*[^;]+;?", "", trailing, flags=re.I).strip()
    trailing = trailing if trailing and trailing.lower() != "unknown" else ""

    base = f"category={category};fill_level={fill}"
    return f"{base}; {trailing}" if trailing else base


def normalize_enrichment_output(text: str) -> str:
    values = {label: "unknown" for label in EXPECTED_LABELS}

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or ":" not in line:
            continue

        key_raw, value_raw = line.split(":", 1)
        normalized_key = re.sub(r"[^a-z_ ]", "", key_raw.lower()).strip()
        normalized_key = re.sub(r"\s+", " ", normalized_key)
        canonical_key = ALIASES.get(normalized_key)
        if canonical_key is None:
            continue

        value = value_raw.strip() or "unknown"
        if _is_placeholder(value):
            continue
        values[canonical_key] = value

    if values["object"] == "unknown":
        recovered = _extract_with_patterns(text, [r"(?:determine|identify)\s+the\s+object\s*:\s*([^\n]+)", r"object\s*:\s*([^\n]+)"])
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
        recovered = _extract_with_patterns(text, [r"plastic\s+likelihood\s*(?:by\s+part)?\s*:\s*([^\n]+)", r"plastic_likelihood_by_part\s*:\s*([^\n]+)"])
        if recovered:
            values["plastic_likelihood_by_part"] = recovered

    if values["notes_for_weight_estimation"] == "unknown":
        recovered = _extract_with_patterns(
            text,
            [
                r"visible\s+context\s+clues\s*:\s*([^\n]+)",
                r"visible\s+training\s+clues\s*:\s*([^\n]+)",
                r"notes\s+for\s+weight\s+estimation\s*:\s*([^\n]+)",
                r"notes_for_weight_estimation\s*:\s*([^\n]+)",
            ],
        )
        if recovered:
            values["notes_for_weight_estimation"] = recovered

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

    # Canonicalize outputs so the downstream regressor parser can rely on stable grammar.
    part_vocab = [
        "tray", "lid", "film", "bag", "bottle", "cap", "cup", "wrap", "box", "carton", "container", "jar", "can", "sleeve", "clamshell", "pouch", "sachet",
    ]
    material_vocab = [
        "plastic", "pet", "pp", "pe", "hdpe", "ldpe", "pvc", "ps", "paper", "cardboard", "glass", "metal", "foil", "laminate", "clear", "dark", "opaque",
    ]

    part_tokens = _pick_tokens(values["package_parts"], part_vocab)
    # Guardrail against prompt-echo failures where the model emits nearly all allowed tokens.
    if len(part_tokens) > 4:
        part_tokens = part_tokens[:4]
    values["package_parts"] = ",".join(dict.fromkeys(part_tokens)) if part_tokens else "unknown"

    material_tokens = _pick_tokens(values["visible_material_hints"], material_vocab)
    if len(material_tokens) > 5:
        material_tokens = material_tokens[:5]
    values["visible_material_hints"] = ",".join(dict.fromkeys(material_tokens)) if material_tokens else "unknown"

    values["plastic_likelihood_by_part"] = _normalize_plastic_likelihood(
        package_parts=values["package_parts"],
        plastic_text=values["plastic_likelihood_by_part"],
    )

    if values["plastic_likelihood_by_part"] != "unknown" and values["package_parts"] != "unknown":
        keep_parts = set(values["package_parts"].split(","))
        filtered_pairs: list[str] = []
        for pair in values["plastic_likelihood_by_part"].split(","):
            pair = pair.strip()
            if "=" not in pair:
                continue
            part, level = [x.strip() for x in pair.split("=", 1)]
            if part in keep_parts:
                filtered_pairs.append(f"{part}={level}")
        if filtered_pairs:
            values["plastic_likelihood_by_part"] = ",".join(filtered_pairs)

    combined_for_fallback = " ".join(
        [
            values.get("object", ""),
            values.get("package_parts", ""),
            values.get("visible_material_hints", ""),
            values.get("visible_size_or_quantity_text", ""),
            values.get("plastic_likelihood_by_part", ""),
            values.get("notes_for_weight_estimation", ""),
            text,
        ]
    ).lower()

    if values["visible_material_hints"] == "unknown":
        inferred_materials: list[str] = []
        package_parts_set = set(values["package_parts"].split(",")) if values["package_parts"] != "unknown" else set()
        if package_parts_set.intersection({"box", "carton", "sleeve"}):
            inferred_materials.append("cardboard")
        if package_parts_set.intersection({"tray", "film", "bag", "bottle", "cap", "cup", "wrap", "clamshell", "pouch", "sachet", "lid", "container"}):
            inferred_materials.append("plastic")
        if "clear" in combined_for_fallback or "transparent" in combined_for_fallback:
            inferred_materials.append("clear")
        if "opaque" in combined_for_fallback or "dark" in combined_for_fallback or "black" in combined_for_fallback:
            inferred_materials.append("opaque")
        if inferred_materials:
            values["visible_material_hints"] = ",".join(dict.fromkeys(inferred_materials))

    if values["plastic_likelihood_by_part"] != "unknown":
        pairs = [p.strip() for p in values["plastic_likelihood_by_part"].split(",") if p.strip()]
        all_unknown = bool(pairs) and all(p.endswith("=unknown") for p in pairs)
        if all_unknown:
            prior = {
                "tray": "medium",
                "lid": "medium",
                "film": "high",
                "bag": "high",
                "bottle": "high",
                "cap": "high",
                "cup": "medium",
                "wrap": "high",
                "box": "low",
                "carton": "low",
                "container": "medium",
                "jar": "low",
                "can": "low",
                "sleeve": "low",
                "clamshell": "high",
                "pouch": "high",
                "sachet": "high",
            }
            resolved_pairs: list[str] = []
            for pair in pairs:
                if "=" not in pair:
                    continue
                part, _ = pair.split("=", 1)
                part = part.strip()
                resolved_pairs.append(f"{part}={prior.get(part, 'unknown')}")
            if resolved_pairs:
                values["plastic_likelihood_by_part"] = ",".join(resolved_pairs)

    values["notes_for_weight_estimation"] = _normalize_notes(
        values["notes_for_weight_estimation"],
        context_text=combined_for_fallback,
    )

    return "\n".join(f"{label}: {values[label]}" for label in EXPECTED_LABELS)


def enrich_single_image(
    llm: Llama,
    image_path: Path,
    temp: float = 0.1,
    max_tokens: int = 220,
) -> dict[str, Any]:
    image_b64 = encode_image(image_path)
    image_url = f"data:image/jpeg;base64,{image_b64}"
    messages = [
        {"role": "system", "content": "You are a visual descriptor assistant. Only report visible cues."},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": PROMPT},
                {"type": "image_url", "image_url": {"url": image_url}},
            ],
        },
    ]

    t0 = time.perf_counter()
    response = llm.create_chat_completion(
        messages=messages,
        temperature=temp,
        max_tokens=max_tokens,
        stop=STOP,
        stream=False,
    )
    elapsed = time.perf_counter() - t0
    raw_text = response["choices"][0]["message"]["content"]
    output = normalize_enrichment_output(clean_output(raw_text))
    usage = response.get("usage", {})

    return {
        "status": "ok",
        "output": output,
        "raw_output": raw_text,
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
        "elapsed_seconds": round(elapsed, 4),
    }


def run_gemma_enrichment_batch(
    image_dir: Path,
    limit: int,
    output_path: Path,
    model_path: str = DEFAULT_GEMMA_MODEL,
    mmproj_path: str = DEFAULT_GEMMA_MMPROJ,
    n_ctx: int = 2048,
    max_tokens: int = 220,
    temp: float = 0.1,
) -> list[dict[str, Any]]:
    images = sorted([p for p in image_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}])[:limit]
    if not images:
        raise RuntimeError(f"No images found in {image_dir}")

    llm = build_gemma_model(model_path=model_path, mmproj_path=mmproj_path, n_ctx=n_ctx)

    results: list[dict[str, Any]] = []
    for idx, image_path in enumerate(images, start=1):
        try:
            record = enrich_single_image(llm=llm, image_path=image_path, temp=temp, max_tokens=max_tokens)
            record.update({"model_key": "gemma4_e4b_it", "image": image_path.name})
            results.append(record)
            print(f"[gemma4_e4b_it] {idx}/{len(images)} {image_path.name} ok ({record['elapsed_seconds']:.2f}s)")
        except Exception as exc:
            results.append(
                {
                    "model_key": "gemma4_e4b_it",
                    "image": image_path.name,
                    "status": "error",
                    "error": str(exc),
                }
            )
            print(f"[gemma4_e4b_it] {idx}/{len(images)} {image_path.name} error: {exc}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        for row in results:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    return results
