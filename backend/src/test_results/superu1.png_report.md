# Pipeline Test Report: superu1.png

**Date:** 2026-03-05 15:45:49
**File:** `superu1.png`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 8.83s

**OCR Output (Snippet):**
```text
SOPHOS  
AV DE LA GAME  
38393 FR  
TELEX 08000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000...
```

### Step 2: Node `clean`
Time offset: 8.83s

**OCR Output (Snippet):**
```text
AV DE LA GAME
38393 FR
TELEX 080000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000...
```

### Step 3: Node `extract`
Time offset: 9.92s

**Store Detected:** `unknown`

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 38393 FR | Frites | Delicato | 0634065622138 | fuzzy | 1 |


### Step 4: Node `clean_post_llm`
Time offset: 9.92s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 38393 FR | Frites | Delicato | 0634065622138 | fuzzy | 1 |


### Step 5: Node `brand_detection`
Time offset: 9.92s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 38393 FR | Frites | Delicato | 0634065622138 | fuzzy | 1 |


### Step 6: Node `fuzzy_enrich`
Time offset: 9.96s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 38393 FR | Frites | Delicato | 0634065622138 | fuzzy | 1 |


### Step 7: Node `get_plastic_info`
Time offset: 9.96s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 38393 FR | Frites | Delicato | 0634065622138 | fuzzy | 1 |


### Step 8: Node `image_to_plastic`
Time offset: 9.96s

## 📝 Final Results Summary

| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 38393 FR | Frites | Delicato | 0634065622138 | fuzzy | 1 |


