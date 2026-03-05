# Pipeline Test Report: carrefour1.png

**Date:** 2026-03-05 15:43:44
**File:** `carrefour1.png`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 8.97s

**OCR Output (Snippet):**
```text
# Carrefour

## VENSISSUEUX

Lok. au Vén. 0800 32 00 79  
Hors au Vén. 0800 32 00 79  
Dém. 0800 4 12 00

---

### TVA 2020/2021 x 1000

20.00% DESCOUSIE DE L’ATOL  
20.00% HORS DES COÛTS DE RETAIL  
20.00% HORS DES COÛTS DE RETAIL

---

### QTE X P.U.

20.00% 1 x 10.79  
20.00% 1 x 4.59  
20.00% 1 x 6.49  
20.00% 1 x 6.49  
20.00% 1 x 6.49  
20.00% 1 x 6.49  
20.00% 1 x 6.49  
20.00% 1 x 6.49  
20.00% 1 x 6.49  
20.00% 1 x 6.49  
20.00% 1 x 6.49  
20.00% 1 x 6.49  
20.00% 1 x 6.49  
20.00% 1 x ...
```

### Step 2: Node `clean`
Time offset: 8.97s

**OCR Output (Snippet):**
```text
## VENSISSUEUX
Dém. 0800 4 12 00
20.00% DESCOUSIE DE L’ATOL
20.00% HORS DES COÛTS DE RETAIL
20.00% HORS DES COÛTS DE RETAIL
### QTE X P.U.
20.00% 1 x 10.79
20.00% 1 x 4.59
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1 x 6.49
20.00% 1...
```

### Step 3: Node `extract`
Time offset: 13.60s

**Store Detected:** `unknown`

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 20.00% 1 x 10.79 | Riz basmati 1kg | Golden Sun | 20008703 | fuzzy | 1 |
| 2 | 20.00% 1 x 4.59 | Pâtes spaghetti 500g | Barilla, Barilla Nr. 3, 166 | 8076800195033 | fuzzy | 1 |
| 3 | 20.00% 1 x 6.49 | Lait demi-écrémé 1L | Envia | 20842659 | fuzzy | 1 |
| 4 | 20.00% 1 x 6.49 | Pain de mie 500g |  | 3070028007166 | fuzzy | 1 |


### Step 4: Node `clean_post_llm`
Time offset: 13.60s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 20.00% 1 x 10.79 | Riz basmati 1kg | Golden Sun | 20008703 | fuzzy | 1 |
| 2 | 20.00% 1 x 4.59 | Pâtes spaghetti 500g | Barilla, Barilla Nr. 3, 166 | 8076800195033 | fuzzy | 1 |
| 3 | 20.00% 1 x 6.49 | Lait demi-écrémé 1L | Envia | 20842659 | fuzzy | 1 |
| 4 | 20.00% 1 x 6.49 | Pain de mie 500g |  | 3070028007166 | fuzzy | 1 |


### Step 5: Node `brand_detection`
Time offset: 13.60s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 20.00% 1 x 10.79 | Riz basmati 1kg | Golden Sun | 20008703 | fuzzy | 1 |
| 2 | 20.00% 1 x 4.59 | Pâtes spaghetti 500g | Barilla, Barilla Nr. 3, 166 | 8076800195033 | fuzzy | 1 |
| 3 | 20.00% 1 x 6.49 | Lait demi-écrémé 1L | Envia | 20842659 | fuzzy | 1 |
| 4 | 20.00% 1 x 6.49 | Pain de mie 500g |  | 3070028007166 | fuzzy | 1 |


### Step 6: Node `fuzzy_enrich`
Time offset: 13.92s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 20.00% 1 x 10.79 | Riz basmati 1kg | Golden Sun | 20008703 | fuzzy | 1 |
| 2 | 20.00% 1 x 4.59 | Pâtes spaghetti 500g | Barilla, Barilla Nr. 3, 166 | 8076800195033 | fuzzy | 1 |
| 3 | 20.00% 1 x 6.49 | Lait demi-écrémé 1L | Envia | 20842659 | fuzzy | 1 |
| 4 | 20.00% 1 x 6.49 | Pain de mie 500g |  | 3070028007166 | fuzzy | 1 |


### Step 7: Node `get_plastic_info`
Time offset: 13.93s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 20.00% 1 x 10.79 | Riz basmati 1kg | Golden Sun | 20008703 | fuzzy | 1 |
| 2 | 20.00% 1 x 4.59 | Pâtes spaghetti 500g | Barilla, Barilla Nr. 3, 166 | 8076800195033 | fuzzy | 1 |
| 3 | 20.00% 1 x 6.49 | Lait demi-écrémé 1L | Envia | 20842659 | fuzzy | 1 |
| 4 | 20.00% 1 x 6.49 | Pain de mie 500g |  | 3070028007166 | fuzzy | 1 |


### Step 8: Node `image_to_plastic`
Time offset: 13.93s

## 📝 Final Results Summary

| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 20.00% 1 x 10.79 | Riz basmati 1kg | Golden Sun | 20008703 | fuzzy | 1 |
| 2 | 20.00% 1 x 4.59 | Pâtes spaghetti 500g | Barilla, Barilla Nr. 3, 166 | 8076800195033 | fuzzy | 1 |
| 3 | 20.00% 1 x 6.49 | Lait demi-écrémé 1L | Envia | 20842659 | fuzzy | 1 |
| 4 | 20.00% 1 x 6.49 | Pain de mie 500g |  | 3070028007166 | fuzzy | 1 |


