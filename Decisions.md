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


create brand db from open food fact unique products to give simplify brand detection and reduce llm burden 
whole pipeline in a langgraph


TESSeract bad with putting lines together, we tried other parameters but it failed easy ocr same problem (it is only for very fast inference for scan item, like multi page pdf because light on is slow)