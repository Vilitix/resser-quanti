# Handle all OCR gpu or not, crop image to content to gain time in case of scanned pages, 
# split tall images in slices to avoid cutting words and improve accuracy, merge text with overlap detection to remove duplicates at slice boundaries, 
# and fallback to Tesseract if the model fails or times out.

import os
import json
model_id = os.getenv("OCR_MODEL_ID", "lightonai/LightOnOCR-2-1B")
model_path = os.getenv("OCR_MODEL_PATH", model_id)

import math
import difflib
import torch
import tempfile
from PIL import Image
try:
    import pypdfium2 as pdfium
except ImportError:
    pdfium = None

import pytesseract
import time
import cv2
import numpy as np
from transformers import LightOnOcrForConditionalGeneration, LightOnOcrProcessor, StoppingCriteria, StoppingCriteriaList

device = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
dtype = torch.float32 if device == "mps" else torch.bfloat16

# ---- Lazy model loading (avoids loading GPU weights on import) ----
_ocr_model = None
_ocr_processor = None
_ocr_load_failed = False


def _resolve_ocr_source() -> str:
    """Prefer a local model directory, otherwise fall back to the HF repo id."""
    # If OCR_MODEL_PATH is already a HF repo id (e.g. namespace/repo), use it directly.
    if model_path and not model_path.startswith("/") and "/" in model_path:
        return model_path

    if os.path.isdir(model_path):
        config_path = os.path.join(model_path, "config.json")
        if os.path.isfile(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    config = json.load(f)
                model_type = str(config.get("model_type", "")).strip().lower()
                if model_type and model_type != "lighton_ocr":
                    print(
                        f"Warning: Local OCR model at {model_path} has model_type='{model_type}' "
                        f"(expected 'lighton_ocr'). Falling back to Hugging Face repo '{model_id}'.",
                        flush=True,
                    )
                    return model_id
            except Exception as e:
                print(
                    f"Warning: Could not validate local OCR config at {config_path}. "
                    f"Falling back to Hugging Face repo '{model_id}'. Error: {e}",
                    flush=True,
                )
                return model_id
        return model_path
    print(
        f"Warning: OCR model path not found ({model_path}). Falling back to Hugging Face repo '{model_id}'.",
        flush=True,
    )
    return model_id

def get_ocr_model():
    """Returns (model, processor) tuple, loading from disk on first call."""
    global _ocr_model, _ocr_processor, _ocr_load_failed
    if _ocr_model is None:
        if device == "cpu":
            # CPU: no LightOn model, fall back to Tesseract everywhere
            return None, None
        if _ocr_load_failed:
            # Avoid retrying a known-bad model load on each page/slice.
            return None, None
        print(f"Loading LightOn OCR model on {device}...", flush=True)
        source = _resolve_ocr_source()
        try:
            _ocr_model = LightOnOcrForConditionalGeneration.from_pretrained(
                source, torch_dtype=dtype
            ).to(device)
            _ocr_processor = LightOnOcrProcessor.from_pretrained(source)
        except Exception as e:
            _ocr_load_failed = True
            print(
                f"Warning: Failed to load LightOn OCR model from '{source}'. "
                f"Falling back to Tesseract. Error: {e}",
                flush=True,
            )
            return None, None
    return _ocr_model, _ocr_processor



class TimeLimitStoppingCriteria(StoppingCriteria):
    def __init__(self, time_limit_seconds):
        self.start_time = time.time()
        self.time_limit = time_limit_seconds
        self.timed_out = False

    def __call__(self, input_ids, scores, **kwargs):
        if time.time() - self.start_time > self.time_limit:
            self.timed_out = True
            return True
        return False

def run_tesseract_ocr(image_path: str) -> str:
    print("Running Tesseract OCR fallback...", flush=True)
    t_start = time.time()
    try:
        # Default to French + English
        # Tesseract usually comes with eng by default. 
        # Check if 'fra' is installed or just use default.
        # Given we installed tesseract-ocr, we might need tesseract-ocr-fra package for French.
        # Let's try default first if fra fails.
        try:
             res = pytesseract.image_to_string(Image.open(image_path), lang='fra')
        except:
             res = pytesseract.image_to_string(Image.open(image_path))
        
        duration = time.time() - t_start
        print(f"Tesseract OCR Timing: {duration:.2f}s", flush=True)
        return res
    except Exception as e:
        return f"Error during Tesseract fallback: {e}"

def resize_image_for_ocr(image_path: str, max_dim: int = 1024) -> str:
    """
    Resizes the image at image_path so that its largest dimension is at most max_dim.
    Returns the path to the resized image (a new temp file) if resizing was performed, 
    otherwise returns the original image_path.
    """
    try:
        with Image.open(image_path) as img:
            width, height = img.size
            if width <= max_dim and height <= max_dim:
                return image_path
            
            # Calculate new size maintaining aspect ratio
            if width > height:
                new_width = max_dim
                new_height = int(height * (max_dim / width))
            else:
                new_height = max_dim
                new_width = int(width * (max_dim / height))
                
            print(f"Resizing image from {width}x{height} to {new_width}x{new_height}...", flush=True)
            img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # Save to a new temp file
            # We use a context manager in the caller or just delete manually
            fd, new_path = tempfile.mkstemp(suffix=".jpg")
            os.close(fd)
            img.save(new_path, quality=95)
            return new_path
    except Exception as e:
        print(f"Error resizing image: {e}", flush=True)
        return image_path

def crop_to_content(image_path: str) -> str:
    """
    Crops the image to the bounding box of black pixels with 10px margin.
    Creates a new temp file for the cropped image and returns its path.
    """
    try:
        img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
        if img is None:
            return image_path
            
        black_pixels = np.where(img < 127)
        if len(black_pixels[0]) == 0:
            return image_path
            
        y_coords, x_coords = black_pixels
        min_y, max_y = np.min(y_coords), np.max(y_coords)
        min_x, max_x = np.min(x_coords), np.max(x_coords)
        
        margin = 10
        h_img, w_img = img.shape
        
        crop_y1 = max(0, min_y - margin)
        crop_y2 = min(h_img, max_y + margin)
        crop_x1 = max(0, min_x - margin)
        crop_x2 = min(w_img, max_x + margin)
        
        cropped = img[crop_y1:crop_y2, crop_x1:crop_x2]
        
        # Save to a new temp file
        fd, cropped_path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        cv2.imwrite(cropped_path, cropped)
        print(f"Cropped image to content: ({crop_x1}, {crop_y1}) to ({crop_x2}, {crop_y2})", flush=True)
        return cropped_path
    except Exception as e:
        print(f"Error cropping image: {e}", flush=True)
        return image_path

def split_tall_image(image_path: str, max_height: int = 2000, overlap: int = 150) -> list:
    """
    Splits a very tall image into overlapping vertical slices to improve OCR accuracy.
    Returns a list of temp file paths for each slice.
    If the image is short enough (height <= max_height), returns [image_path] unchanged.
    Each slice overlaps the next by `overlap` pixels to avoid cutting words at boundaries.
    """
    try:
        with Image.open(image_path) as img:
            width, height = img.size
            if height <= max_height:
                return [image_path]

            n_slices = math.ceil((height - overlap) / (max_height - overlap))
            print(f"Image too tall ({width}x{height}px), splitting into {n_slices} slices (max_height={max_height}, overlap={overlap})...", flush=True)

            slice_paths = []
            for i in range(n_slices):
                top = i * (max_height - overlap)
                bottom = min(top + max_height, height)

                # Re-open each time to avoid issues with seek position
                with Image.open(image_path) as img_src:
                    slice_img = img_src.crop((0, top, width, bottom))
                    fd, slice_path = tempfile.mkstemp(suffix=".png")
                    os.close(fd)
                    slice_img.save(slice_path)
                    slice_paths.append(slice_path)
                    print(f"  Slice {i + 1}/{n_slices}: y={top} → y={bottom} ({bottom - top}px)", flush=True)

            return slice_paths
    except Exception as e:
        print(f"Error splitting image: {e}", flush=True)
        return [image_path]


def merge_ocr_slices(texts: list, context_lines: int = 12) -> str:
    """
    Merges OCR texts from overlapping slices by detecting and removing the
    duplicated lines at each junction.

    For each pair of consecutive slices, it compares the last `context_lines`
    lines of the first slice with the first `context_lines` lines of the next,
    finds the best overlap using SequenceMatcher, and trims the duplicate region.
    If no reliable overlap is found, the slices are joined with a simple newline.
    """
    if len(texts) == 1:
        return texts[0]

    merged = texts[0]
    for next_text in texts[1:]:
        tail = merged.strip().split('\n')[-context_lines:]
        head = next_text.strip().split('\n')[:context_lines]

        best_score = 0.0
        best_cut = 0  # number of leading lines to drop from next_text

        # Try every possible overlap size from 1 to context_lines
        for overlap in range(1, context_lines + 1):
            a = '\n'.join(tail[-overlap:])
            b = '\n'.join(head[:overlap])
            score = difflib.SequenceMatcher(None, a, b).ratio()
            if score > best_score:
                best_score = score
                best_cut = overlap

        if best_score >= 0.80:
            # Drop the duplicated leading lines from the next slice
            next_lines = next_text.strip().split('\n')
            trimmed_next = '\n'.join(next_lines[best_cut:])
            print(f"Slice merge: dropped {best_cut} duplicate line(s) at junction (similarity={best_score:.2f})", flush=True)
        else:
            trimmed_next = next_text.strip()
            print(f"Slice merge: no clear overlap found (best score={best_score:.2f}), joining as-is", flush=True)

        merged = merged.rstrip('\n') + '\n' + trimmed_next

    return merged


def _run_ocr_on_prepared_image(image_path: str) -> str:
    """
    Low-level OCR on an already-prepared (cropped + resized) image.
    Does NOT perform any further crop or resize — call this when the image
    has already been pre-processed by the caller.
    """
    model, processor = get_ocr_model()
    if model is None or device == "cpu":
        return run_tesseract_ocr(image_path)

    t_start = time.time()

    conversation = [{"role": "user", "content": [{"type": "image", "path": image_path}]}]

    inputs = processor.apply_chat_template(
        conversation,
        add_generation_prompt=True,
        tokenize=True,
        return_dict=True,
        return_tensors="pt",
    )
    inputs = {k: v.to(device=device, dtype=dtype) if v.is_floating_point() else v.to(device) for k, v in inputs.items()}

    timeout_seconds = 180
    stopping_criteria = TimeLimitStoppingCriteria(timeout_seconds)

    t_inference_start = time.time()

    output_ids = model.generate(
        **inputs,
        max_new_tokens=1024,
        do_sample=False,
        stopping_criteria=StoppingCriteriaList([stopping_criteria])
    )

    t_inference_end = time.time()

    if stopping_criteria.timed_out:
        print(f"OCR Timeout reached (> {timeout_seconds}s). Switching to Tesseract fallback.", flush=True)
        return run_tesseract_ocr(image_path)

    generated_ids = output_ids[0, inputs["input_ids"].shape[1]:]
    output_text = processor.decode(generated_ids, skip_special_tokens=True)

    t_end = time.time()
    # Utiliser "docker logs resser_backend" pour voir le temps pris par l'ocr
    print(f"OCR Timing - Pre-process: {t_inference_start - t_start:.4f}s | Inference: {t_inference_end - t_inference_start:.4f}s | Decode: {t_end - t_inference_end:.4f}s", flush=True)

    return output_text


def run_ocr_on_image(image_path: str) -> str:
    """
    Runs OCR on a single image file.
    Crops to content, resizes so the largest dimension ≤ 1024 px, then runs the model.
    """
    # Crop to content first
    cropped_path = crop_to_content(image_path)
    using_temp_cropped = (cropped_path != image_path)

    # Resize image if needed (using the cropped version)
    resized_path = resize_image_for_ocr(cropped_path, max_dim=1024)
    using_temp_resized = (resized_path != cropped_path)

    try:
        return _run_ocr_on_prepared_image(resized_path)
    finally:
        if using_temp_resized and os.path.exists(resized_path):
            try:
                os.remove(resized_path)
            except Exception as e:
                print(f"Warning: Failed to remove temp resized file {resized_path}: {e}")

        if using_temp_cropped and os.path.exists(cropped_path):
            try:
                os.remove(cropped_path)
            except Exception as e:
                print(f"Warning: Failed to remove temp cropped file {cropped_path}: {e}")


def get_ocr_text(file_path: str) -> str:
    """
    Takes a file path (image or PDF) and returns the extracted text.
    If it's a PDF, it converts pages to images first.
    """
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".pdf":
        if pdfium is None:
            return "Error: pypdfium2 is not installed. PDF support is unavailable."
        
        pdf = pdfium.PdfDocument(file_path)
        full_text = []
        
        try:
            # Process each page
            for i in range(len(pdf)):
                page = pdf.get_page(i)
                # Render page to PIL image
                bitmap = page.render(scale=2) # scale=2 for better OCR quality
                pil_image = bitmap.to_pil()
                
                # Save to temp file
                with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                    tmp_path = tmp.name
                    pil_image.save(tmp_path)
                
                try:
                    page_text = run_ocr_on_image(tmp_path)
                    full_text.append(page_text)
                finally:
                    if os.path.exists(tmp_path):
                        os.remove(tmp_path)
                
                # Explicitly close page and bitmap to avoid memory leak warnings
                bitmap.close()
                page.close()
        finally:
            pdf.close()
        
        return "\n\n".join(full_text)
    
    else:
        # Step 1: crop to content
        cropped_path = crop_to_content(file_path)
        using_temp_cropped = (cropped_path != file_path)

        # Step 2: resize so the largest dimension ≤ 1024 px
        resized_path = resize_image_for_ocr(cropped_path, max_dim=1024)
        using_temp_resized = (resized_path != cropped_path)

        # Step 3: NOW check if the resized image is still tall and split if needed
        slice_paths = split_tall_image(resized_path)
        is_split = len(slice_paths) > 1

        try:
            if not is_split:
                # Single image — run OCR directly (already cropped + resized)
                return _run_ocr_on_prepared_image(resized_path)

            # Multiple slices — run OCR on each without re-processing
            texts = []
            for slice_path in slice_paths:
                try:
                    texts.append(_run_ocr_on_prepared_image(slice_path))
                finally:
                    if os.path.exists(slice_path):
                        try:
                            os.remove(slice_path)
                        except Exception as e:
                            print(f"Warning: Failed to remove temp slice file {slice_path}: {e}")

            return merge_ocr_slices(texts)

        finally:
            if using_temp_resized and os.path.exists(resized_path):
                try:
                    os.remove(resized_path)
                except Exception as e:
                    print(f"Warning: Failed to remove temp resized file {resized_path}: {e}")

            if using_temp_cropped and os.path.exists(cropped_path):
                try:
                    os.remove(cropped_path)
                except Exception as e:
                    print(f"Warning: Failed to remove temp cropped file {cropped_path}: {e}")

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python ocr.py <path_to_receipt_image_or_pdf>")
        sys.exit(1)

    receipt_path = sys.argv[1]

    if not os.path.exists(receipt_path):
        print(f"Error: File not found at {receipt_path}")
        sys.exit(1)

    print(f"--- Processing: {receipt_path} ---")
    import time as _time
    t0 = _time.time()
    ocr_result = get_ocr_text(receipt_path)
    duration = _time.time() - t0

    print(f"\nOCR processed in {duration:.2f}s — {len(ocr_result)} chars")
    print("-" * 30)
    print(ocr_result)
    print("-" * 30)
