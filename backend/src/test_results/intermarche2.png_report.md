# Pipeline Test Report: intermarche2.png

**Date:** 2026-03-05 15:44:34
**File:** `intermarche2.png`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 8.84s

**OCR Output (Snippet):**
```text
# Intermarché

## INTERMARCHÉ MONTGOMERY AVANTAGEUR 813
391-0000000000  
Tel : 01 02 81 01 40 50

---

**ARIEL POOLS 270 COMP**  
13,07 EUR B  
**ARIEL POOLS 270 COMP**  
13,07 EUR B  
**ARIEL POOLS 270 COMP**  
13,07 EUR B  
**BON DE REDUCTION**  
3,00 EUR  
**CB SANS COÛT**  
1,00 EUR  

Nombre d'articles vendus = 3  
A MENSURE  
ESFRES  

0,00 EUR  
0,00 EUR  

---

**MÉCABILITÉ TVA**  
Code TVA 32501818181818181818181818181818181818181818181818181818181818181818181818181818181818181818181818...
```

### Step 2: Node `clean`
Time offset: 8.84s

**OCR Output (Snippet):**
```text
## INTERMARCHÉ MONTGOMERY AVANTAGEUR 813
**ARIEL POOLS 270 COMP**
13,07 EUR B
**ARIEL POOLS 270 COMP**
13,07 EUR B
**ARIEL POOLS 270 COMP**
13,07 EUR B
3,00 EUR
**CB SANS COÛT**
1,00 EUR
A MENSURE
0,00 EUR
0,00 EUR
```

### Step 3: Node `extract`
Time offset: 9.29s

**Store Detected:** `unknown`

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | **ARIEL POOLS 270 COMP** | Ariel Liquide lessive pour linge 270 cl | Valentine et Patachou | 3102870046694 | fuzzy | 3 |


### Step 4: Node `clean_post_llm`
Time offset: 9.29s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | **ARIEL POOLS 270 COMP** | Ariel Liquide lessive pour linge 270 cl | Valentine et Patachou | 3102870046694 | fuzzy | 3 |


### Step 5: Node `brand_detection`
Time offset: 9.29s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | **ARIEL POOLS 270 COMP** | Ariel Liquide lessive pour linge 270 cl | Valentine et Patachou | 3102870046694 | fuzzy | 3 |


### Step 6: Node `fuzzy_enrich`
Time offset: 9.32s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | **ARIEL POOLS 270 COMP** | Ariel Liquide lessive pour linge 270 cl | Valentine et Patachou | 3102870046694 | fuzzy | 3 |


### Step 7: Node `get_plastic_info`
Time offset: 9.33s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | **ARIEL POOLS 270 COMP** | Ariel Liquide lessive pour linge 270 cl | Valentine et Patachou | 3102870046694 | fuzzy | 3 |


### Step 8: Node `image_to_plastic`
Time offset: 9.33s

## 📝 Final Results Summary

| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | **ARIEL POOLS 270 COMP** | Ariel Liquide lessive pour linge 270 cl | Valentine et Patachou | 3102870046694 | fuzzy | 3 |


