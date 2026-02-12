# Technical Decisions

## Infrastructure
- Project is dockerized for consistency across environments.

## Processing Pipeline
- **Extraction Strategy**:
  - *Discarded*: Regex cleaning followed by fuzzy search on OpenFoodFacts. Rejected due to edge cases with promotions and store-specific variants.
  - *Selected*: LLM-based extraction and normalization supplemented by an injection of known abbreviations. Normalized output is then fuzzy-matched against the database.
- **OCR Engine**:
  - **LightOn OCR 2**: Selected for its recent release and specialization in receipt data. While processing takes ~10s, it provides the most reliable balance of speed and accuracy compared to available alternatives.
  - **Fallback**: Tesseract on CPU to avoid excessive processing times (~10 mins) when GPU acceleration is unavailable.
- **Language Model**:
  - **Ministral-3-8B-Instruct-2512-Q4_K_M**: Chosen for its high performance on French data and efficient RAM usage via Q4 quantization. Released in December 2024, it offers competitive benchmarks for its size.

## Validation & Feedback Loop
- **User Validation**: If the inferred product is incorrect, the user manually validates via barcode scan.
- **No Retry Loop**: We rely on user correction rather than complex re-computation for failed cases.

## Data Persistence
- **Learning Database**: User-validated mappings are stored in a CSV file.
- **Purpose**: Acts as a cache for known products and a dataset for training future, specialized models.
