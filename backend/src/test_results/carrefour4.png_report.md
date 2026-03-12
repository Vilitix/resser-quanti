# Pipeline Test Report: carrefour4.png

**Date:** 2026-03-05 15:44:17
**File:** `carrefour4.png`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 8.28s

**OCR Output (Snippet):**
```text
# CONTACT DOUCHY LES MINES

Tél: 03 27 33 31 64  
Lun. au Sam.: 08:00 à 20:00  
Dim.: 09:00 à 13:00

18/01/2023 à 11h58

<table>
  <thead>
    <tr>
      <th>TVA</th>
      <th>Produit</th>
      <th>QTE x P.U.</th>
      <th>Montant €</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>20.0%</td>
      <td>SAC DE CAISSE A PS C</td>
      <td>1 x 0.26</td>
      <td>0.26</td>
    </tr>
    <tr>
      <td>5.5%</td>
      <td>BRK 2L NECT MULTI ST</td>
      <td>1 x 1.47</td>
      <td>1.47</td>...
```

### Step 2: Node `clean`
Time offset: 8.28s

**OCR Output (Snippet):**
```text
# CONTACT DOUCHY LES MINES
Tél: 03 27 33 31 64
QTE x P.U.
1 x 0.26
BRK 2L NECT MULTI ST
1 x 1.47
BANANE VRAC
1 x 1.99
184G COOKIES BIG CHU
1 x 1.59
BRK 6X1L LT UHT PL 1
1 x 6.24
200G BTE FROM.FOND.1
1 x 2.24
184G COOKIES BIG CHU
1 x 1.59
200G BTE FROM.FOND.1
1 x 2.24
```

### Step 3: Node `extract`
Time offset: 10.36s

**Store Detected:** `unknown`

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | BRK 2L NECT MULTI ST | Brique 2L Nectar Multi-Saison {Nectar aromatisé} | Paquito | 3250391855926 | fuzzy | 1 |
| 2 | BANANE VRAC | Banane vrac | biomonde vrac | 0210330013841 | fuzzy | 1 |
| 3 | 184G COOKIES BIG CHU | Cookies Big Chu 184g | Hersley’s | 0034000196203 | fuzzy | 1 |
| 4 | BRK 6X1L LT UHT PL 1 | Brique 6x1L Lait UHT {Lait entier} {Longue Conservation} | Bio Village, Marque Repère | 3564707120210 | fuzzy | 1 |
| 5 | 200G BTE FROM.FOND.1 | Biscuit à tartiner Fondant 200g {Type Nutella ou similaire} | nutella | 8000500310427 | fuzzy | 1 |
| 6 | 184G COOKIES BIG CHU | Cookies Big Chu 184g | Hersley’s | 0034000196203 | fuzzy | 1 |
| 7 | 200G BTE FROM.FOND.1 | Biscuit à tartiner Fondant 200g {Type Nutella ou similaire} | nutella | 8000500310427 | fuzzy | 1 |


### Step 4: Node `clean_post_llm`
Time offset: 10.36s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | BRK 2L NECT MULTI ST | Brique 2L Nectar Multi-Saison {Nectar aromatisé} | Paquito | 3250391855926 | fuzzy | 1 |
| 2 | BANANE VRAC | Banane vrac | biomonde vrac | 0210330013841 | fuzzy | 1 |
| 3 | 184G COOKIES BIG CHU | Cookies Big Chu 184g | Hersley’s | 0034000196203 | fuzzy | 1 |
| 4 | BRK 6X1L LT UHT PL 1 | Brique 6x1L Lait UHT {Lait entier} {Longue Conservation} | Bio Village, Marque Repère | 3564707120210 | fuzzy | 1 |
| 5 | 200G BTE FROM.FOND.1 | Biscuit à tartiner Fondant 200g {Type Nutella ou similaire} | nutella | 8000500310427 | fuzzy | 1 |
| 6 | 184G COOKIES BIG CHU | Cookies Big Chu 184g | Hersley’s | 0034000196203 | fuzzy | 1 |
| 7 | 200G BTE FROM.FOND.1 | Biscuit à tartiner Fondant 200g {Type Nutella ou similaire} | nutella | 8000500310427 | fuzzy | 1 |


### Step 5: Node `brand_detection`
Time offset: 10.36s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | BRK 2L NECT MULTI ST | Brique 2L Nectar Multi-Saison {Nectar aromatisé} | Paquito | 3250391855926 | fuzzy | 1 |
| 2 | BANANE VRAC | Banane vrac | biomonde vrac | 0210330013841 | fuzzy | 1 |
| 3 | 184G COOKIES BIG CHU | Cookies Big Chu 184g | Hersley’s | 0034000196203 | fuzzy | 1 |
| 4 | BRK 6X1L LT UHT PL 1 | Brique 6x1L Lait UHT {Lait entier} {Longue Conservation} | Bio Village, Marque Repère | 3564707120210 | fuzzy | 1 |
| 5 | 200G BTE FROM.FOND.1 | Biscuit à tartiner Fondant 200g {Type Nutella ou similaire} | nutella | 8000500310427 | fuzzy | 1 |
| 6 | 184G COOKIES BIG CHU | Cookies Big Chu 184g | Hersley’s | 0034000196203 | fuzzy | 1 |
| 7 | 200G BTE FROM.FOND.1 | Biscuit à tartiner Fondant 200g {Type Nutella ou similaire} | nutella | 8000500310427 | fuzzy | 1 |


### Step 6: Node `fuzzy_enrich`
Time offset: 11.59s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | BRK 2L NECT MULTI ST | Brique 2L Nectar Multi-Saison {Nectar aromatisé} | Paquito | 3250391855926 | fuzzy | 1 |
| 2 | BANANE VRAC | Banane vrac | biomonde vrac | 0210330013841 | fuzzy | 1 |
| 3 | 184G COOKIES BIG CHU | Cookies Big Chu 184g | Hersley’s | 0034000196203 | fuzzy | 1 |
| 4 | BRK 6X1L LT UHT PL 1 | Brique 6x1L Lait UHT {Lait entier} {Longue Conservation} | Bio Village, Marque Repère | 3564707120210 | fuzzy | 1 |
| 5 | 200G BTE FROM.FOND.1 | Biscuit à tartiner Fondant 200g {Type Nutella ou similaire} | nutella | 8000500310427 | fuzzy | 1 |
| 6 | 184G COOKIES BIG CHU | Cookies Big Chu 184g | Hersley’s | 0034000196203 | fuzzy | 1 |
| 7 | 200G BTE FROM.FOND.1 | Biscuit à tartiner Fondant 200g {Type Nutella ou similaire} | nutella | 8000500310427 | fuzzy | 1 |


### Step 7: Node `get_plastic_info`
Time offset: 11.60s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | BRK 2L NECT MULTI ST | Brique 2L Nectar Multi-Saison {Nectar aromatisé} | Paquito | 3250391855926 | fuzzy | 1 |
| 2 | BANANE VRAC | Banane vrac | biomonde vrac | 0210330013841 | fuzzy | 1 |
| 3 | 184G COOKIES BIG CHU | Cookies Big Chu 184g | Hersley’s | 0034000196203 | fuzzy | 1 |
| 4 | BRK 6X1L LT UHT PL 1 | Brique 6x1L Lait UHT {Lait entier} {Longue Conservation} | Bio Village, Marque Repère | 3564707120210 | fuzzy | 1 |
| 5 | 200G BTE FROM.FOND.1 | Biscuit à tartiner Fondant 200g {Type Nutella ou similaire} | nutella | 8000500310427 | fuzzy | 1 |
| 6 | 184G COOKIES BIG CHU | Cookies Big Chu 184g | Hersley’s | 0034000196203 | fuzzy | 1 |
| 7 | 200G BTE FROM.FOND.1 | Biscuit à tartiner Fondant 200g {Type Nutella ou similaire} | nutella | 8000500310427 | fuzzy | 1 |


### Step 8: Node `image_to_plastic`
Time offset: 11.60s

## 📝 Final Results Summary

| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | BRK 2L NECT MULTI ST | Brique 2L Nectar Multi-Saison {Nectar aromatisé} | Paquito | 3250391855926 | fuzzy | 1 |
| 2 | BANANE VRAC | Banane vrac | biomonde vrac | 0210330013841 | fuzzy | 1 |
| 3 | 184G COOKIES BIG CHU | Cookies Big Chu 184g | Hersley’s | 0034000196203 | fuzzy | 1 |
| 4 | BRK 6X1L LT UHT PL 1 | Brique 6x1L Lait UHT {Lait entier} {Longue Conservation} | Bio Village, Marque Repère | 3564707120210 | fuzzy | 1 |
| 5 | 200G BTE FROM.FOND.1 | Biscuit à tartiner Fondant 200g {Type Nutella ou similaire} | nutella | 8000500310427 | fuzzy | 1 |
| 6 | 184G COOKIES BIG CHU | Cookies Big Chu 184g | Hersley’s | 0034000196203 | fuzzy | 1 |
| 7 | 200G BTE FROM.FOND.1 | Biscuit à tartiner Fondant 200g {Type Nutella ou similaire} | nutella | 8000500310427 | fuzzy | 1 |


