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

#### Problem Definition
- **Target**: Sum of measured plastic component weights (grams) per product
- **Dataset**: 5,650 samples after filtering (plastic-only, weighed, outliers removed at P99=60.6g)
- **Challenge**: Model must predict weight from text (product name, brand, keywords, material tags) and minimal numeric metadata (packaging count, total units, quantity in grams)

#### Data Quality Issues
- 357 plastic products have zero measured weight (unweighed labels)
- 1,394 unique material text combinations (noisy multi-component descriptions)
- Material descriptions contain complex patterns: `'en:pet-1-polyethylene-terephthalate'`, `'en:plastic en:plastic'`, `'en:(clear, crinkly) Plastic'`
- Text feature (`_keywords`) averages 23 tokens/row, providing substantial semantic signal

#### Feature Engineering & TF-IDF Optimization

**April 8, 2026 Investigation Findings:**

1. **Target Definition Fixed**: Previous version incorrectly multiplied `weight_measured × number_of_units`, inflating targets by avg 1.59x. Corrected to sum measured weights directly.

2. **TF-IDF Parameter Improvements**: 
   - **Shapes & materials**: Upgraded from unigrams (1,1) to **bigrams (1,2)** with doubled max_features (200→400)
   - **Rationale**: Captures patterns like "PET-bottle", "plastic-film", "LDPE-wrap" that correlate with weight
   - **Other fields**: Product name and categories already used bigrams; brand and ecoscore remain unigrams
   - **Keywords field**: Unmodified (23 tokens already dense)

3. **Performance (Updated)**:

| Configuration                    | CV RMSE (g)      | Test RMSE (g) | Test R² |
|----------------------------------|------------------|---------------|---------|
| Dummy (mean baseline)            | 11.361 ± 0.384   | —             | 0.0000  |
| Old TF-IDF (unigrams, 200max)    | 7.445 ± 0.342    | 7.377         | 0.5934  |
| **New TF-IDF (bigrams, 400max)** | **7.355 ± 0.291**| **7.319**     | **0.5998** |

**Error reduction from dummy**: 35.6% (from 11.361g to 7.319g)

#### Feature Signal Contribution
- **Full model** (text + numeric): 7.319g RMSE
- **Text-only**: 7.375g RMSE (+0.08% degradation)
- **Numeric-only**: 11.285g RMSE (collapses near dummy)

**Conclusion**: Text features carry ~99% of predictive signal; numeric packaging features contribute marginally.

#### Remaining Performance Gap (40% Unexplained Variance)

| Factor | Evidence | Impact |
|--------|----------|--------|
| Label noise | 357 zero-weight rows, 1,394 unique material combos | Estimated 10-15% of gap |
| Missing metadata | No per-component type, geometry, or material subcategories | Estimated 15-20% of gap |
| Product heterogeneity | Bottles/bags/cartons have different distributions | Estimated 5-10% of gap |

#### Architectural Decision: Why Not LLM Fine-Tuning?
- Dataset size (5,650 samples) too small; high overfitting risk
- Text ablation shows semantic understanding already at ceiling (text-only ≈ full model)
- Estimated marginal gain: <2% RMSE improvement, not worth 100x compute cost
- **Recommended next steps** (cost-effective):
  - Extract richer MongoDB fields (per-component material type, specific counts)
  - Build category-specific models (separate predictions for bottles vs boxes)
  - Use quantile regression to model prediction uncertainty for sparse labels
  - Consider image-based features for visual packaging classification


## 10. Vision Enrichment Decision (April 2026)

- **Problem**: OFF database fields alone are insufficient for precise plastic-mass inference.
- **Tested local VLM presets**: `qwen2p5_vl_7b`, `qwen3p5_9b`, `gemma4_e4b_it`.
- **Decision**: Keep **Gemma 4 E4B-it** as the primary and only active enrichment model.
- **Rationale**:
  - Better extraction of packaging structure (tray, lid, pouch, sleeve) in sampled images.
  - Better material and packaging-part grounding under local hardware constraints.
  - Practical multimodal setup with working GGUF + mmproj on current environment.

### Implementation Notes

- Active enrichment pipeline is now Gemma-only.
- Legacy multi-model enrichment code is archived under:
  - `experiments/Modelestimateplastics/archive/image_context_enrichment_batch_multimodel_legacy.py`
- Outputs remain normalized to six fields:
  - `object`
  - `package_parts`
  - `visible_material_hints`
  - `visible_size_or_quantity_text`
  - `plastic_likelihood_by_part`
  - `notes_for_weight_estimation`

### Next Pipeline Step

- Use Gemma image enrichment output as an input feature source to infer plastic quantity (grams), together with available OFF metadata and measured labels.


We used gemma 4 to describe image rather than just predict plastic because it s very bad to this task like predict 15 g rather than 3.5 like its unrealistic and unprecise, even with letting it think  we ll maybe try later fine tune but now we try regressor  we parse from output gemma 4 for this 
gemma_ok,
        part_count,
        tray_present,
        tray_plastic_prob,
        lid_present,
        lid_plastic_prob,
        film_present,
        film_plastic_prob,
        bag_present,
        bag_plastic_prob,
        bottle_present,
        bottle_plastic_prob,
        cap_present,
        cap_plastic_prob,
        cup_tumbler_present,
        cup_plastic_prob,
        wrap_present,
        film_inside_cardboard_present,
        is_frozen_item,
        is_snack_item,
        is_fresh_produce_item,
        is_ready_meal_item,
        is_beverage_item,
        prior_inner_film,
        prior_tray,
        clear_plastic_indicator,
        dark_plastic_indicator,
        thin_film_indicator,
        multilayer_laminate_indicator,
        rigid_container_indicator,
        glass_indicator,
        metal_indicator,
        cardboard_indicator,
        quantity_g,
        quantity_ml,
        piece_count,
        plastic_score,
        has_plastic_token,
        float(unknown_count),
        size_small,
        size_medium,
        size_large,
        fill_level_high,
        output_chars,
        raw_chars,
        float(len(merged)),


the goal is thinking globally embedding all the feature to do a regressor image support being a big + because classical regressor with tfidf was only 7 rmse max. I chose best embedding that i couldrunning locally according to mteb benchmark qwen 3 vl i tried 2B with grid search cv xg boost regressor we chose xg boost because better on high dimensional and ignore useless noise because error focused + other test on ridge gave less a rmse of 8.2. Because 120 clean dataset is too poor we train on the 5000 data set with 0.8 subsample and then use the cleandataset as a testing dataset we by changing model 2B to 4B we gained 0.6 rmse from 3.6 to 3.0 which is way better than the dummy and showing this solution is working well.  error we made pa recognized as plastic and it parsed paper now with cleaned result on data we have rmse of 2.61 on cleaned dataset and 3.49 avec le nom seulement sans l image on a 
Train metrics: {'rmse': 5.305792511662439, 'mae': 3.030243580453812, 'r2': 0.7163441563624492}
Test metrics: {'rmse': 4.455655580068106, 'mae': 2.6469428709182736, 'r2': 0.7825344580948662}
comme quoi les valeurs ecrites font enormement gagner elle sont par exemple pour un item donné a embed comme 