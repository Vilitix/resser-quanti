# temporary will then use regex to clean ocr text to accelerate llm process
def clean_ocr_text(ocr_text: str) -> str:
    """Cleans OCR text."""
    return ocr_text