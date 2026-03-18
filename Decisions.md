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

## 7. Post-OCR Text Cleaning

- **Decision**: Added a text-cleaning step immediately after OCR output — lowercasing, removing phone numbers, stripping HTML tags, and normalising whitespace.
- **Rationale**: Raw OCR often retains receipt artefacts (phone numbers, HTML entities from digital exports) that pollute downstream LLM extraction.
- **Impact**: Improved product-name normalisation accuracy and reduced false positives in fuzzy matching.

## 8. Bulk (Vrac) Product Detection

- **Decision**: Added automatic detection of bulk ("en vrac") products — unpackaged fruits, vegetables, meat, fish and bakery items sold by weight or piece.
- **Rationale**: These items are unbranded and have no barcode; running fuzzy search on them wastes compute and returns false matches.
- **Impact**: Eliminated spurious barcode lookups for bulk items and surfaced a cleaner "N/A" in the frontend.

## 9. Plastic Prediction — ML Experiments

### 9.1 Classification: *Is the product packaged in plastic?*

- **Dataset**: ~7 000 products from the OpenFoodFacts `packagings_with_weights` collection, each with measured packaging weights.
- **Class balance**: ~80 % plastic → down-sampled the majority class before training.
- **Validation**: Stratified 5-fold cross-validation (F1 weighted).

| Model                | F1 (weighted)      |
|----------------------|-------------------|
| Dummy (most frequent)| 0.332 ± 0.000     |
| Logistic Regression  | **0.769 ± 0.015** |
| Random Forest        | 0.748 ± 0.010     |
| Gradient Boosting    | 0.728 ± 0.022     |
| Linear SVC           | 0.735 ± 0.032     |

**Best model**: Logistic Regression (F1 = 0.769).

### 9.2 Regression: *How much plastic (grams) does the product contain?*

- **Decision**: After observing poor results when including non-plastic products (the model couldn't beat a dummy mean predictor), we restricted training to **plastic-containing products only**, dropped unweighed rows, and removed extreme outliers (P99).
- **Additional features**: product quantity (g), number of packaging components, total units, packaging shapes and materials (TF-IDF).

| Metric    | Value         |
|-----------|---------------|
| CV RMSE   | 8.584 ± 0.466 g |
| Test RMSE | 7.865 g       |
| Test MAE  | 4.922 g       |
| Test R²   | 0.6372        |

**Best model**: Random Forest.

#### Sample predictions (test set)

| Product                                     | Predicted (g) | Actual (g) |
|---------------------------------------------|--------------|------------|
| Whaou ! Cracky Crêpes chocolat et Billes    | 15.57        | 17.45      |
| Danette expresso                            | 17.61        | 17.36      |
| Figues Moelleuses                           | 6.70         | 6.00       |
| Lay's MixUps goût fromage                   | 3.73         | 4.70       |
| Raisin, Jus à base de concentré             | 37.49        | 54.24      |
| Mon Jambon Blanc Conservation sans nitrite   | 17.83        | 16.67      |
| Pommes de terre à chair ferme de France      | 15.64        | 12.00      |
| 100% Pur jus multifruits, sans sucres ajoutés| 34.16       | 33.76      |
| Gâteau des fêtes à la pâte d'amande         | 7.31         | 6.40       |
| Rillettes du Mans                           | 16.17        | 19.30      |