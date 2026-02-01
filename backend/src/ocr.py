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

from transformers import LightOnOcrForConditionalGeneration, LightOnOcrProcessor

device = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
dtype = torch.float32 if device == "mps" else torch.bfloat16
print(f"OCR Model running on device: {device}")

model = LightOnOcrForConditionalGeneration.from_pretrained(model_path, torch_dtype=dtype).to(device)
processor = LightOnOcrProcessor.from_pretrained(model_path)


def run_ocr_on_image(image_path: str) -> str:
    """
    Internal helper to run the OCR model on a single image file.
    """
    conversation = [{"role": "user", "content": [{"type": "image", "path": image_path}]}]

    inputs = processor.apply_chat_template(
        conversation,
        add_generation_prompt=True,
        tokenize=True,
        return_dict=True,
        return_tensors="pt",
    )
    inputs = {k: v.to(device=device, dtype=dtype) if v.is_floating_point() else v.to(device) for k, v in inputs.items()}

    output_ids = model.generate(**inputs, max_new_tokens=1024)
    generated_ids = output_ids[0, inputs["input_ids"].shape[1]:]
    output_text = processor.decode(generated_ids, skip_special_tokens=True)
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
