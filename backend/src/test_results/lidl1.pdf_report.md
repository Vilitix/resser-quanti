# Pipeline Test Report: lidl1.pdf

**Date:** 2026-03-05 15:45:21
**File:** `lidl1.pdf`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 6.80s

**OCR Output (Snippet):**
```text
# LIDL

Les Jardins du Triangle  
FR-57290 fameck  
Ticket de vente

<table>
  <thead>
    <tr>
      <th>Article</th>
      <th>P.U.EUR</th>
      <th>Qté</th>
      <th>EUR</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Parmesan DOP</td>
      <td>2,39 x</td>
      <td>1</td>
      <td>2,39 A</td>
    </tr>
    <tr>
      <td>Speck premium</td>
      <td>1,99 x</td>
      <td>1</td>
      <td>1,99 A</td>
    </tr>
    <tr>
      <td>Farine fluide</td>
      <td>0,55 x</td>
      <td>1<...
```

### Step 2: Node `clean`
Time offset: 6.80s

**OCR Output (Snippet):**
```text
# LIDL
2,39 x
2,39 A
1,99 x
1,99 A
0,55 x
0,55 A
1,95 x
1,95 A
3,99 x
3,99 A
1,49 x
1,49 A
1,29 x
1,29 A
1,89 x
3,78 A
A 5,5% 17,43 0,91 16,52
NI: FR 85 343 262 622
```

### Step 3: Node `extract`
Time offset: 9.61s

**Store Detected:** `lidl`

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 2,39 x | Frites 55% de réduction | Bâton Rouge | 0628456810037 | fuzzy | 1 |
| 2 | A 5,5% 17,43 0,91 16,52 | Frites Lidl 55% de réduction | Lidl | 20855437 | fuzzy | 1 |


### Step 4: Node `clean_post_llm`
Time offset: 9.61s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 2,39 x | Frites 55% de réduction | Bâton Rouge | 0628456810037 | fuzzy | 1 |
| 2 | A 5,5% 17,43 0,91 16,52 | Frites Lidl 55% de réduction | Lidl | 20855437 | fuzzy | 1 |


### Step 5: Node `brand_detection`
Time offset: 9.61s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 2,39 x | Frites 55% de réduction | Bâton Rouge | 0628456810037 | fuzzy | 1 |
| 2 | A 5,5% 17,43 0,91 16,52 | Frites Lidl 55% de réduction | Lidl | 20855437 | fuzzy | 1 |


### Step 6: Node `fuzzy_enrich`
Time offset: 9.68s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 2,39 x | Frites 55% de réduction | Bâton Rouge | 0628456810037 | fuzzy | 1 |
| 2 | A 5,5% 17,43 0,91 16,52 | Frites Lidl 55% de réduction | Lidl | 20855437 | fuzzy | 1 |


### Step 7: Node `get_plastic_info`
Time offset: 9.68s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 2,39 x | Frites 55% de réduction | Bâton Rouge | 0628456810037 | fuzzy | 1 |
| 2 | A 5,5% 17,43 0,91 16,52 | Frites Lidl 55% de réduction | Lidl | 20855437 | fuzzy | 1 |


### Step 8: Node `image_to_plastic`
Time offset: 9.68s

## 📝 Final Results Summary

| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 2,39 x | Frites 55% de réduction | Bâton Rouge | 0628456810037 | fuzzy | 1 |
| 2 | A 5,5% 17,43 0,91 16,52 | Frites Lidl 55% de réduction | Lidl | 20855437 | fuzzy | 1 |


