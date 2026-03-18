# Pipeline Test Report: lidl3.pdf

**Date:** 2026-03-05 15:45:39
**File:** `lidl3.pdf`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 9.00s

**OCR Output (Snippet):**
```text
# Ticket de vente

<div style="text-align: center;">
  ![image](image_1.png)
</div>

## Ticket de vente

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
      <td>Boulettes au boeuf V</td>
      <td>6,49 x 1</td>
      <td></td>
      <td>6,49 A</td>
    </tr>
    <tr>
      <td>Rabais 30%</td>
      <td></td>
      <td></td>
      <td>-1,95</td>
    </tr>
    <tr>
      <td>Viande hachée 350g ...
```

### Step 2: Node `clean`
Time offset: 9.00s

**OCR Output (Snippet):**
```text
6,49 x 1
6,49 A
Rabais 30%
5,39 x 1
5,39 A
Rabais 30%
2,35 x 2
4,70 A
0,95 x 2
1,90 A
1,77 x 1
1,77 B
0,79 x 1
0,79 A
2,59 x 1
2,59 A
1,69 x 1
1,69 A
A 5,5%
B 20%
```

### Step 3: Node `extract`
Time offset: 14.33s

**Store Detected:** `unknown`

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 6,49 x 1 | Produit {Lait} demi-écrémé 1L {Lait} | Envia | 20842659 | fuzzy | 1 |
| 2 | 6,49 A | Produit {Lait} demi-écrémé 1L {Lait} A | Envia | 20842659 | fuzzy | 1 |
| 3 | 5,39 x 1 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 1 |
| 4 | 2,35 x 2 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} 2 unités | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 2 |
| 5 | 0,95 x 2 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} 2 unités | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 2 |
| 6 | 1,77 x 1 | Produit {Café} {type indéterminé} {ex: Café soluble} | Danone | 3033491236921 | fuzzy | 1 |
| 7 | 0,79 x 1 | Produit {Thé} {type indéterminé} {ex: Thé en sachet} | Dardenne | 3258590004053 | fuzzy | 1 |
| 8 | 2,59 x 1 | Produit {Chocolat} {type indéterminé} {ex: Tablette} | Soignon | 0014481000084 | fuzzy | 1 |
| 9 | 1,69 x 1 | Produit {Céréales} {type indéterminé} {ex: Corn Flakes} |  | 2098053019351 | fuzzy | 1 |


### Step 4: Node `clean_post_llm`
Time offset: 14.33s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 6,49 x 1 | Produit {Lait} demi-écrémé 1L {Lait} | Envia | 20842659 | fuzzy | 1 |
| 2 | 6,49 A | Produit {Lait} demi-écrémé 1L {Lait} A | Envia | 20842659 | fuzzy | 1 |
| 3 | 5,39 x 1 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 1 |
| 4 | 2,35 x 2 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} 2 unités | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 2 |
| 5 | 0,95 x 2 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} 2 unités | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 2 |
| 6 | 1,77 x 1 | Produit {Café} {type indéterminé} {ex: Café soluble} | Danone | 3033491236921 | fuzzy | 1 |
| 7 | 0,79 x 1 | Produit {Thé} {type indéterminé} {ex: Thé en sachet} | Dardenne | 3258590004053 | fuzzy | 1 |
| 8 | 2,59 x 1 | Produit {Chocolat} {type indéterminé} {ex: Tablette} | Soignon | 0014481000084 | fuzzy | 1 |
| 9 | 1,69 x 1 | Produit {Céréales} {type indéterminé} {ex: Corn Flakes} |  | 2098053019351 | fuzzy | 1 |


### Step 5: Node `brand_detection`
Time offset: 14.33s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 6,49 x 1 | Produit {Lait} demi-écrémé 1L {Lait} | Envia | 20842659 | fuzzy | 1 |
| 2 | 6,49 A | Produit {Lait} demi-écrémé 1L {Lait} A | Envia | 20842659 | fuzzy | 1 |
| 3 | 5,39 x 1 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 1 |
| 4 | 2,35 x 2 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} 2 unités | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 2 |
| 5 | 0,95 x 2 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} 2 unités | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 2 |
| 6 | 1,77 x 1 | Produit {Café} {type indéterminé} {ex: Café soluble} | Danone | 3033491236921 | fuzzy | 1 |
| 7 | 0,79 x 1 | Produit {Thé} {type indéterminé} {ex: Thé en sachet} | Dardenne | 3258590004053 | fuzzy | 1 |
| 8 | 2,59 x 1 | Produit {Chocolat} {type indéterminé} {ex: Tablette} | Soignon | 0014481000084 | fuzzy | 1 |
| 9 | 1,69 x 1 | Produit {Céréales} {type indéterminé} {ex: Corn Flakes} |  | 2098053019351 | fuzzy | 1 |


### Step 6: Node `fuzzy_enrich`
Time offset: 14.45s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 6,49 x 1 | Produit {Lait} demi-écrémé 1L {Lait} | Envia | 20842659 | fuzzy | 1 |
| 2 | 6,49 A | Produit {Lait} demi-écrémé 1L {Lait} A | Envia | 20842659 | fuzzy | 1 |
| 3 | 5,39 x 1 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 1 |
| 4 | 2,35 x 2 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} 2 unités | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 2 |
| 5 | 0,95 x 2 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} 2 unités | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 2 |
| 6 | 1,77 x 1 | Produit {Café} {type indéterminé} {ex: Café soluble} | Danone | 3033491236921 | fuzzy | 1 |
| 7 | 0,79 x 1 | Produit {Thé} {type indéterminé} {ex: Thé en sachet} | Dardenne | 3258590004053 | fuzzy | 1 |
| 8 | 2,59 x 1 | Produit {Chocolat} {type indéterminé} {ex: Tablette} | Soignon | 0014481000084 | fuzzy | 1 |
| 9 | 1,69 x 1 | Produit {Céréales} {type indéterminé} {ex: Corn Flakes} |  | 2098053019351 | fuzzy | 1 |


### Step 7: Node `get_plastic_info`
Time offset: 14.46s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 6,49 x 1 | Produit {Lait} demi-écrémé 1L {Lait} | Envia | 20842659 | fuzzy | 1 |
| 2 | 6,49 A | Produit {Lait} demi-écrémé 1L {Lait} A | Envia | 20842659 | fuzzy | 1 |
| 3 | 5,39 x 1 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 1 |
| 4 | 2,35 x 2 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} 2 unités | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 2 |
| 5 | 0,95 x 2 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} 2 unités | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 2 |
| 6 | 1,77 x 1 | Produit {Café} {type indéterminé} {ex: Café soluble} | Danone | 3033491236921 | fuzzy | 1 |
| 7 | 0,79 x 1 | Produit {Thé} {type indéterminé} {ex: Thé en sachet} | Dardenne | 3258590004053 | fuzzy | 1 |
| 8 | 2,59 x 1 | Produit {Chocolat} {type indéterminé} {ex: Tablette} | Soignon | 0014481000084 | fuzzy | 1 |
| 9 | 1,69 x 1 | Produit {Céréales} {type indéterminé} {ex: Corn Flakes} |  | 2098053019351 | fuzzy | 1 |


### Step 8: Node `image_to_plastic`
Time offset: 14.46s

## 📝 Final Results Summary

| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 6,49 x 1 | Produit {Lait} demi-écrémé 1L {Lait} | Envia | 20842659 | fuzzy | 1 |
| 2 | 6,49 A | Produit {Lait} demi-écrémé 1L {Lait} A | Envia | 20842659 | fuzzy | 1 |
| 3 | 5,39 x 1 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 1 |
| 4 | 2,35 x 2 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} 2 unités | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 2 |
| 5 | 0,95 x 2 | Produit {Biscuits} {type indéterminé} {ex: Petit Beurre} 2 unités | Petit navire,MWBrands/Ets Paul Paulet | 30190080071005 | fuzzy | 2 |
| 6 | 1,77 x 1 | Produit {Café} {type indéterminé} {ex: Café soluble} | Danone | 3033491236921 | fuzzy | 1 |
| 7 | 0,79 x 1 | Produit {Thé} {type indéterminé} {ex: Thé en sachet} | Dardenne | 3258590004053 | fuzzy | 1 |
| 8 | 2,59 x 1 | Produit {Chocolat} {type indéterminé} {ex: Tablette} | Soignon | 0014481000084 | fuzzy | 1 |
| 9 | 1,69 x 1 | Produit {Céréales} {type indéterminé} {ex: Corn Flakes} |  | 2098053019351 | fuzzy | 1 |


