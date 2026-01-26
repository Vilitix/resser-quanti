## Installation & Setup

### 1. Conda Environment
Create the environment from the provided `environment.yaml` file:

```bash
conda env create -f environment.yaml
conda activate pidr
```

Using `environment.yaml` ensures a reproducible environment with all exact versions of dependencies (including `transformers` dev version and `torch`).

### 2. Download the Model
Download the `LightOnOCR-2-1B` model from Hugging Face. You can use the `huggingface-cli`:

```bash
pip install "huggingface_hub[cli]"
huggingface-cli download lightonai/LightOnOCR-2-1B --local-dir /path/to/models/LightOnOCR-2-1B
```

*Note: Update the `model_path` in `ocr.py` to point to your local model directory.*

## Usage

### OCR Extraction
Use `ocr.py` to extract text from a receipt image. It returns the raw output (often containing HTML-like table structures).

```bash
python ocr.py
```

### Data Parsing
Use `extract_from_ocr.py` to parse the OCR output into a structured JSON format containing the detected retail chain and the list of items.

```bash
python extract_from_ocr.py
```

Example JSON output:
```json
{
  "chain": "auchan",
  "items": [
    "AUCHAN SUCRE BLANC",
    "VERGERS ASTERIX PO",
    "QUAKER CRUESLI CHO"
  ]
}
```

## Future Work
- **Dockerization**: A fully dockerized version of this repository will be available soon for easier deployment and environment consistency.


