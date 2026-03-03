import os
model_path = os.getenv("OCR_MODEL_PATH", "/home/arthur/models/LightOnOCR-2-1B")

import torch
import os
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
if device != "cpu":
    print(f"Loading LightOn OCR model on {device}...")
    model = LightOnOcrForConditionalGeneration.from_pretrained(model_path, torch_dtype=dtype).to(device)
    processor = LightOnOcrProcessor.from_pretrained(model_path)
else:
    print("CPU detected. Skipping LightOn OCR model load. Will use Tesseract fallback.")
    model = None
    processor = None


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

def run_ocr_on_image(image_path: str) -> str:
    """
    Internal helper to run the OCR model on a single image file.
    """
    # Crop to content first
    cropped_path = crop_to_content(image_path)
    using_temp_cropped = (cropped_path != image_path)

    # Resize image if needed (using the cropped version)
    resized_path = resize_image_for_ocr(cropped_path, max_dim=1024)
    using_temp_resized = (resized_path != cropped_path)

    try:
        if model is None or device == "cpu":
            return run_tesseract_ocr(resized_path)

        t_start = time.time()
        
        conversation = [{"role": "user", "content": [{"type": "image", "path": resized_path}]}]

        inputs = processor.apply_chat_template(
            conversation,
            add_generation_prompt=True,
            tokenize=True,
            return_dict=True,
            return_tensors="pt",
        )
        inputs = {k: v.to(device=device, dtype=dtype) if v.is_floating_point() else v.to(device) for k, v in inputs.items()}

        # Define timeout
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
            return run_tesseract_ocr(resized_path)
        
        generated_ids = output_ids[0, inputs["input_ids"].shape[1]:]
        output_text = processor.decode(generated_ids, skip_special_tokens=True)
        
        t_end = time.time()
        #Utiliser "docker logs resser_backend" pour voir le temps pris par l'ocr
        print(f"OCR Timing - Pre-process: {t_inference_start - t_start:.4f}s | Inference: {t_inference_end - t_inference_start:.4f}s | Decode: {t_end - t_inference_end:.4f}s", flush=True)
        
        return output_text
        
    finally:
        # Clean up temporary resized file if one was created
        if using_temp_resized and os.path.exists(resized_path):
            try:
                os.remove(resized_path)
            except Exception as e:
                print(f"Warning: Failed to remove temp resized file {resized_path}: {e}")
        
        # Clean up temporary cropped file if one was created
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
        # Assume it's an image
        return run_ocr_on_image(file_path)

if __name__ == "__main__":
    # Path provided by user
    receipt_path = "/home/arthur/Desktop/resser-quanti/backend/data/data/receiptauchan.jpg"
    
    if os.path.exists(receipt_path):
        print(f"--- Processing Real Receipt: {receipt_path} ---")
        t0 = time.time()
        ocr_result = get_ocr_text(receipt_path)
        duration = time.time() - t0
        
        print(f"\nOCR processed in {duration:.2f}s")
        print(f"Result length: {len(ocr_result)} chars")
        print("-" * 30)
        print(ocr_result)
        print("-" * 30)
    else:
        print(f"Error: File not found at {receipt_path}")
        
        # Fallback to dummy test if user path is missing
        print("\n--- Falling back to Dummy Test ---")
        dummy_large_path = "test_large_image.jpg"
        try:
            img = Image.new('RGB', (1500, 2000), color = 'blue')
            img.save(dummy_large_path)
            res = get_ocr_text(dummy_large_path)
            print(f"Dummy OCR done (len: {len(res)})")
        finally:
            if os.path.exists(dummy_large_path):
                os.remove(dummy_large_path)

    print("\n--- End Test ---")
