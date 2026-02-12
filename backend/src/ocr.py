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
    try:
        # Default to French + English
        # Tesseract usually comes with eng by default. 
        # Check if 'fra' is installed or just use default.
        # Given we installed tesseract-ocr, we might need tesseract-ocr-fra package for French.
        # Let's try default first if fra fails.
        try:
             return pytesseract.image_to_string(Image.open(image_path), lang='fra')
        except:
             return pytesseract.image_to_string(Image.open(image_path))
    except Exception as e:
        return f"Error during Tesseract fallback: {e}"

def run_ocr_on_image(image_path: str) -> str:
    """
    Internal helper to run the OCR model on a single image file.
    """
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

    # Define timeout
    timeout_seconds = 180
    stopping_criteria = TimeLimitStoppingCriteria(timeout_seconds)

    t_inference_start = time.time()
    
    output_ids = model.generate(
        **inputs, 
        max_new_tokens=1024,
        stopping_criteria=StoppingCriteriaList([stopping_criteria])
    )
    
    t_inference_end = time.time()
    
    if stopping_criteria.timed_out:
        print(f"OCR Timeout reached (> {timeout_seconds}s). Switching to Tesseract fallback.", flush=True)
        return run_tesseract_ocr(image_path)
    
    generated_ids = output_ids[0, inputs["input_ids"].shape[1]:]
    output_text = processor.decode(generated_ids, skip_special_tokens=True)
    
    t_end = time.time()
    #Utiliser "docker logs resser_backend" pour voir le temps pris par l'ocr
    print(f"OCR Timing - Pre-process: {t_inference_start - t_start:.4f}s | Inference: {t_inference_end - t_inference_start:.4f}s | Decode: {t_end - t_inference_end:.4f}s", flush=True)
    
    return output_text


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
    path = "data/receiptleclerc.pdf"
    print(get_ocr_text(path))
