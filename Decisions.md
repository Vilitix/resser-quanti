# Technical Decisions - RESSER Quanti

This document outlines the architectural choices and optimizations implemented to ensure a fast, robust, and accurate receipt processing pipeline.

## 1. Processing Pipeline & Optimization

### Image Pre-processing (OCR Speedup)
- **Decision**: Automatically downsize incoming images to a maximum dimension of **1024px** while maintaining aspect ratio.
- **Rationale**: Large high-resolution photos (3MB+) from modern smartphones cause significant latency in OCR vision models.
- **Impact**: Reduced OCR processing time by approximately **40%** without noticeable loss in text recognition accuracy for receipt layouts.

### Compact LLM Tokenization (Latency Reduction)
- **Decision**: Switched from structured JSON output to a **Compact Pipe-Delimited format** (`RAW_LINE | NORMALIZED_NAME | BRAND`).
- **Rationale**: JSON keys and structural characters (braces, quotes) account for ~60% of generated tokens. LLM generation speed is limited by token count.
- **Impact**: Reduced LLM inference latency by approximately **30%** by eliminating redundant structural tokens.

### Adaptive Hardware Scaling (Fallback Mechanism)
- **Decision**: The system detects available hardware (CUDA/MPS vs. CPU) at runtime and adjusts the pipeline.
- **OCR Strategy**: 
    - **GPU/MPS**: Uses **LightOn OCR 2-1B** (specialized in receipts).
    - **CPU**: Skips loading LightOn (to save 2GB+ RAM) and falls back to **Tesseract** for immediate results.
- **Extraction Strategy**:
    - **GPU/MPS**: Uses **Ministral-3-8B** for intelligent normalization and abbreviation expansion.
    - **CPU**: Uses **Regex-based extraction** and **Fuzzy Search** to maintain functionality without excessive latency.

## 2. Model Selection

- **OCR - LightOn OCR 2**: Selected for its specialization in French receipt layouts and excellent balance between speed (~6s with 1024px images) and accuracy.
- **LLM - Ministral-3-8B-Instruct-2512 (Q4_K_M)**: Released Dec 2024, chosen for its superior performance on French language tasks and efficient footprint (fits in 8GB VRAM).

## 3. Data Strategy & Persistence

- **Learning Database (CSV)**: User-validated mappings (OCR Name -> Real Barcode) are stored locally.
- **Fuzzy Matching**: Normalized product names are matched against a slimmed OpenFoodFacts MongoDB collection to enrichment items with plastic/nutritional data.
- **Feedback Loop**: Manual barcode scans by the user act as "ground truth" labels, continuously improving the local mapping table for future receipts.

## 4. Infrastructure

- **Dockerization**: The entire stack is containerized. 
- **GPU Passthrough**: Supported via `nvidia-container-toolkit` for high-speed processing, while remaining fully functional in "CPU-only" mode for standard server deployments.


## 5. Advanced OCR Pre-processing
- **Decision**: For multi-page PDFs (typically exported from digital grocery accounts), implemented a **Black Pixel Bounding Box** cropping strategy.
- **Rationale**: Digital exports often contain significant white margins that waste OCR compute and can lead to line-merging issues in Tesseract. LightOn OCR is also slower on multi-page documents.
- **Mechanism**: The pipeline identifies the extreme coordinates (top, left, bottom, right) of all non-white pixels (intensity < 127), adds a 10px margin, and crops the document to this tight "content-only" rectangle.
- **Impact**: Significant reduction in noise and processing time for digital receipts.

## 6. Known Limitations & Logic
- **OCR Engine Limitations**: Tesseract often struggles with vertical line alignment in multi-column receipts. While we tuned parameters, specialized models (LightOn) or the custom cropping logic are preferred for accuracy.
- **Brand Lookup Expansion**: To reduce LLM burden, we maintain a dedicated brand detection node that scans for ~6000+ validated brands from OpenFoodFacts, allowing the LLM to focus on product normalization rather than brand classification.
- **Abbreviation Handling**: Integrated a store-specific abbreviation dictionary (e.g., `T.D'OR` -> `Tablette d'Or`) to bridge the gap between cryptic POS names and real product names.

added text cleaning post ocr lower case sentences total phone number ... html balise 
ameliorer cleaning 
ajouter detection de produit en vrac 
