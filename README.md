# RESSER Quanti

RESSER Quanti is a tool for extracting and analyzing food receipt data using OCR and fuzzy matching against the Open Food Facts database.

## Installation & Usage (Docker) — Recommended

The easiest way to run the project is Docker (database, backend, frontend). **GPU inference** uses local weights under `./models` mounted at `/models` in the backend (LightOn OCR, Ministral GGUF, and **full** Qwen3-Embedding-4B text weights, ~8 GiB for Qwen alone—see [models/README.md](models/README.md)).

### Prerequisites
- Docker & Docker Compose (Compose V2: `docker compose` or legacy `docker-compose`)
- **GPU stack:** NVIDIA Container Toolkit
- Enough **disk space** for `./models` (order of **tens of GiB** with the full Qwen 4B embedding checkpoint; see [models/README.md](models/README.md))

### 1. Download model weights (host)

From the **repository root**:

```bash
pip install "huggingface_hub>=0.20"
python scripts/download_models.py
```

Optional: `python scripts/download_models.py --only lighton ministral`, or `--root /other/path` (then change the volume in `docker-compose.yml` to match).

To **bake** weights into the image instead of a bind mount, set `INSTALL_MODELS: "1"` under `backend.build.args` in `docker-compose.gpu.yml` and rebuild (very large image).

### 2. Run on CPU (default)

Without a GPU, the backend uses **Tesseract** and skips GPU-only stacks; `./models` may be empty.

```bash
docker compose up -d --build
```

### 3. Run on GPU

Adds the CUDA 12.8 PyTorch stack, CUDA `llama-cpp-python`, and uses `/models` inside the container (from `./models` on the host).

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
```

*Requires NVIDIA Container Toolkit and a populated `./models` directory (unless models are baked in at build with `INSTALL_MODELS=1`).*

### 4. Access the application
*   **Web Interface**: [http://localhost:5173](http://localhost:5173)
*   **API Backend**: [http://localhost:8000](http://localhost:8000)
    *   Swagger Docs: [http://localhost:8000/docs](http://localhost:8000/docs)
*   **MongoDB**: host port **27018** → container `27017` (see `docker-compose.yml`)

### 5. Stop the application
```bash
docker compose down
```

---

## Manual Installation (Development)

If you prefer to run the components manually for development, follow these steps.

### 1. Conda Environment
Create the environment from the provided `environment.yaml` file:

```bash
conda env create -f environment.yaml
conda activate pidr
```

Using `environment.yaml` ensures a reproducible environment with all exact versions of dependencies.

If you want to run the Gemma 4 vision preset, use the separate CUDA 12.8 env:

```bash
conda env create -f environment.gemma4.yaml
conda activate gemma4
```

The existing `qwen35` env currently has `llama_cpp 0.3.20`, so it is not new enough for the Gemma 4 multimodal path.

### 2. Database Setup (MongoDB)

To run the fuzzy search logic, you need a local MongoDB instance populated with the Open Food Facts (OFF) data.

#### A. Install MongoDB
1. **MongoDB Server**: Follow the [official installation guide](https://www.mongodb.com/docs/manual/installation/) for your OS.
2. **MongoDB Database Tools**: You specifically need `mongoimport`, which is part of the [Database Tools package](https://www.mongodb.com/docs/database-tools/installation/installation/).

#### B. Import Data (`off_slim.gz`)
If you have the `off_slim.gz` dump, import it into the `off.products` collection:

```bash
# Decompress and import
gunzip -c off_slim.gz | mongoimport --db off --collection products --drop
```

#### C. Create Mandatory Indexes
For high-performance fuzzy searching, you **must** create indexes on the keywords and brand fields:

```bash
mongosh off --eval '
  db.products.createIndex({ "_keywords": 1 });
  db.products.createIndex({ "brands": 1 });
  db.products.createIndex({ "product_name_fr": 1 });
'
```

#### D. Archiving / Exporting Data
If you modify the database (e.g., adding user mappings or correcting brands) and want to persist these changes for Docker builds or backups, use `mongodump` with compression:

```bash
mongodump --db brands_db --gzip --archive=brands_db.gz
```
*(Replace `brands_db` with `off` if dumping the main product database).*

### 3. Model weights (manual / non-Docker)

Use the same layout as Docker (`./models/...`) so paths match the defaults in `docker-compose.yml`:

```bash
pip install "huggingface_hub>=0.20"
python scripts/download_models.py
```

Then point the backend at the snapshot and GGUF files with environment variables (see [models/README.md](models/README.md)):

```bash
export OCR_MODEL_PATH="$PWD/models/LightOnOCR-2-1B"
export OCR_MODEL_ID="lightonai/LightOnOCR-2-1B"
export LLM_MODEL_PATH="$PWD/models/Ministral/Ministral-3-8B-Instruct-2512-Q4_K_M.gguf"
export QWEN_EMBEDDING_MODEL_PATH="$PWD/models/Qwen3-Embedding-4B"
```

### 4. Start the Backend API
The backend is powered by FastAPI and handles file uploads and OCR processing.

```bash
# Ensure the conda environment is active
conda activate pidr
# Ensure MongoDB is running locally on port 27017 
export MONGO_URI="mongodb://localhost:27017/"
python backend/src/server.py
```
The API will be available at `http://localhost:8000`.

### 5. Start the Frontend
The frontend is built with React, Vite, and Tailwind CSS.

```bash
cd frontend
npm install  # First time only
npm run dev
```
The interface will be available at `http://localhost:5173`.

---

## Features

### Advanced OCR Pipeline
Uses **LightOn OCR 2-1B** for high-accuracy text extraction from receipts.
- **Optimization**: Images are automatically downsized to **1024px** max dimension, reducing processing time by **40%** without losing accuracy.
- **Adaptive Fallback**: Seamlessly switches to **Tesseract** on CPU-only hosts to avoid model loading overhead.

### LLM-Based Extraction & Normalization
Uses **Ministral-3-8B** to intelligently parse raw OCR text.
- **Normalization**: Handles store-specific abbreviations using a custom lookup dictionary.
- **Token Optimization**: Outputs data in a **Compact Pipe-Delimited format** (`RAW | NORM | BRAND`), reducing generation latency by **30%**.
- **CPU Fallback**: Reverts to Regex-based extraction and Fuzzy matching when LLM acceleration is unavailable.

### Fuzzy Search & Enrichment
Matches extracted products against the Open Food Facts (OFF) database.
- **Cross-Referencing**: Searches across multiple fields (`_keywords`, `product_name_fr`, `brands`).
- **Plastic Analysis**: Retrieves detailed packaging composition and calculates total plastic weight per item.

### Learning Loop
- **Local Mapping Table**: Stores user-validated mappings in a CSV file to "teach" the system store-specific variants.
- **Barcode Verification**: Integrated scanner for manual correction of mismatched products.

---

## Technical Documentation
For detailed information on architectural choices and performance optimizations, refer to [Decisions.md](./Decisions.md).

---

## License

This repository is licensed under the [Creative Commons Attribution 4.0 International (CC BY 4.0)](./LICENSE) license.

[![CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-lightgrey.svg)](http://creativecommons.org/licenses/by/4.0/)