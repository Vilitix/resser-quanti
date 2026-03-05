# Pipeline Test Report: superu3.png

**Date:** 2026-03-05 15:46:11
**File:** `superu3.png`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 8.89s

**OCR Output (Snippet):**
```text
# Commerçants aliment

SOMA DISTRIBUTION  
Place Bertin  
SAINT PIERRE  
75007 PARIS  
Telephone: 059072890  
SHEET 4722 / 9000442800 / 472110  
4722444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444...
```

### Step 2: Node `clean`
Time offset: 8.89s

**OCR Output (Snippet):**
```text
SOMA DISTRIBUTION
SAINT PIERRE
75007 PARIS
Telephone: 059072890
SHEET 4722 / 9000442800 / 472110
```

### Step 3: Node `extract`
Time offset: 10.72s

**Store Detected:** `unknown`

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | SAINT PIERRE | 2` `[2] Pain baguette |  | 0200096006232 | fuzzy | 1 |


### Step 4: Node `clean_post_llm`
Time offset: 10.72s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | SAINT PIERRE | 2` `[2] Pain baguette |  | 0200096006232 | fuzzy | 1 |


### Step 5: Node `brand_detection`
Time offset: 10.72s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | SAINT PIERRE | 2` `[2] Pain baguette |  | 0200096006232 | fuzzy | 1 |


### Step 6: Node `fuzzy_enrich`
Time offset: 10.73s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | SAINT PIERRE | 2` `[2] Pain baguette |  | 0200096006232 | fuzzy | 1 |


### Step 7: Node `get_plastic_info`
Time offset: 10.73s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | SAINT PIERRE | 2` `[2] Pain baguette |  | 0200096006232 | fuzzy | 1 |


### Step 8: Node `image_to_plastic`
Time offset: 10.73s

## 📝 Final Results Summary

| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | SAINT PIERRE | 2` `[2] Pain baguette |  | 0200096006232 | fuzzy | 1 |


