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

### Fuzzy Search
Perform fuzzy matching between OCR-extracted item names and the Open Food Facts (OFF) database.

**Prerequisite: MongoDB Database**
This feature requires a local MongoDB instance with the Open Food Facts database imported:
- **Database Name**: `off`
- **Collection Name**: `products`
- **Recommended Indexes**: `code`, `_keywords`, `product_name_fr`

Usage:
```bash
python fuzzy_search.py "Pates spaghettoni Barilla"
```

The script handles:
- **Normalization**: Stripping accents and case normalization for OCR compatibility.
- **Multi-field matching**: Searching across `_keywords`, `product_name_fr`, `generic_name_fr`, and `brands_tags`.
- **Ranking**: A custom scoring system based on keyword density and string similarity (`SequenceMatcher`).

## Web Interface

The project includes a modern web interface for easier interaction.

### 1. Start the Backend API
The backend is powered by FastAPI and handles file uploads and OCR processing.

```bash
# Ensure the conda environment is active
conda activate pidr
python server.py
```
The API will be available at `http://localhost:8000`.

### 2. Start the Frontend
The frontend is built with React, Vite, and Tailwind CSS.

```bash
cd web
npm install  # First time only
npm run dev
```
The interface will be available at `http://localhost:5173`.

## Future Work
- **Dockerization**: A fully dockerized version of this repository will be available soon for easier deployment and environment consistency.


