# Pipeline Test Report: superu2.png

**Date:** 2026-03-05 15:46:00
**File:** `superu2.png`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 8.78s

**OCR Output (Snippet):**
```text
# D

## alimentation

SAS ORGODES  
2 rue de l'Industrie  
ONSELLE  
Telephone: 8382  
E-mail: 8382@ORGODES  
SITE 3578123000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000...
```

### Step 2: Node `clean`
Time offset: 8.78s

**OCR Output (Snippet):**
```text
# D
SAS ORGODES
Telephone: 8382
E-mail: 8382@ORGODES
SITE 3578123000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000...
```

### Step 3: Node `extract`
Time offset: 10.58s

**Store Detected:** `unknown`

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | SAS ORGODES | 2` `[2] Pain baguette |  | 0200096006232 | fuzzy | 1 |


### Step 4: Node `clean_post_llm`
Time offset: 10.58s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | SAS ORGODES | 2` `[2] Pain baguette |  | 0200096006232 | fuzzy | 1 |


### Step 5: Node `brand_detection`
Time offset: 10.58s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | SAS ORGODES | 2` `[2] Pain baguette |  | 0200096006232 | fuzzy | 1 |


### Step 6: Node `fuzzy_enrich`
Time offset: 10.59s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | SAS ORGODES | 2` `[2] Pain baguette |  | 0200096006232 | fuzzy | 1 |


### Step 7: Node `get_plastic_info`
Time offset: 10.59s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | SAS ORGODES | 2` `[2] Pain baguette |  | 0200096006232 | fuzzy | 1 |


### Step 8: Node `image_to_plastic`
Time offset: 10.59s

## 📝 Final Results Summary

| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | SAS ORGODES | 2` `[2] Pain baguette |  | 0200096006232 | fuzzy | 1 |


