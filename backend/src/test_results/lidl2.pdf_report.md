# Pipeline Test Report: lidl2.pdf

**Date:** 2026-03-05 15:45:25
**File:** `lidl2.pdf`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 2.81s

**OCR Output (Snippet):**
```text
<div style="text-align: center;">
  ![image](image_1.png)
  <br />
  SUPERMARCHÉS
</div>

Ticket No. 12345
10:30
Caja: 01

BLATANO CANAD.
1,200 KG 1,200 KG × 1,99 EUR = 2,39 EUR
LECHE DESN. 1 L 0,79
PAN PAYES 0,500 KG × 2,49 EUR = 1,25 EUR
YOGUR NOMB. 4 1,25
YOGUR NOMB. 4 0,45 2,80
AGUA 6 × IVANCLUIDO 2,10 EUR
Importe abonado: 10.00 EUR 10,00 EUR
Mombio: 1,67 1,67

---

MERCI POUR VOTRE ACHAT !

1idl.fr

<div style="text-align: center;">
  ![image](image_2.png)
</div>
```

### Step 2: Node `clean`
Time offset: 2.81s

**OCR Output (Snippet):**
```text
Caja: 01
BLATANO CANAD.
1,200 KG 1,200 KG × 1,99 EUR = 2,39 EUR
LECHE DESN. 1 L 0,79
PAN PAYES 0,500 KG × 2,49 EUR = 1,25 EUR
YOGUR NOMB. 4 1,25
YOGUR NOMB. 4 0,45 2,80
AGUA 6 × IVANCLUIDO 2,10 EUR
Mombio: 1,67 1,67
```

### Step 3: Node `extract`
Time offset: 4.28s

**Store Detected:** `unknown`

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | BLATANO CANAD. | Blé farine ou semoule 12 kg | Natali | 3176800000711 | fuzzy | 1 |
| 2 | 1,200 KG 1,200 KG × 1,99 EUR = 2,39 EUR | Lait demi-écrémé 1 L | Envia | 20842659 | fuzzy | 1 |
| 3 | LECHE DESN. 1 L 0,79 | Pain de mie 05 kg | Leclerc | 0205354010501 | fuzzy | 1 |
| 4 | PAN PAYES 0,500 KG × 2,49 EUR = 1,25 EUR | Yaourt nature n°4 125 g | Nature bio | 3257981685307 | fuzzy | 1 |
| 5 | YOGUR NOMB. 4 1,25 | Yaourt nature n°4 45 g | Nature Bio | 3257982161015 | fuzzy | 2 |
| 6 | YOGUR NOMB. 4 0,45 2,80 | Eau plate 6 unités | nan'nie | 3700004295507 | fuzzy | 1 |


### Step 4: Node `clean_post_llm`
Time offset: 4.28s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | BLATANO CANAD. | Blé farine ou semoule 12 kg | Natali | 3176800000711 | fuzzy | 1 |
| 2 | 1,200 KG 1,200 KG × 1,99 EUR = 2,39 EUR | Lait demi-écrémé 1 L | Envia | 20842659 | fuzzy | 1 |
| 3 | LECHE DESN. 1 L 0,79 | Pain de mie 05 kg | Leclerc | 0205354010501 | fuzzy | 1 |
| 4 | PAN PAYES 0,500 KG × 2,49 EUR = 1,25 EUR | Yaourt nature n°4 125 g | Nature bio | 3257981685307 | fuzzy | 1 |
| 5 | YOGUR NOMB. 4 1,25 | Yaourt nature n°4 45 g | Nature Bio | 3257982161015 | fuzzy | 2 |
| 6 | YOGUR NOMB. 4 0,45 2,80 | Eau plate 6 unités | nan'nie | 3700004295507 | fuzzy | 1 |


### Step 5: Node `brand_detection`
Time offset: 4.28s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | BLATANO CANAD. | Blé farine ou semoule 12 kg | Natali | 3176800000711 | fuzzy | 1 |
| 2 | 1,200 KG 1,200 KG × 1,99 EUR = 2,39 EUR | Lait demi-écrémé 1 L | Envia | 20842659 | fuzzy | 1 |
| 3 | LECHE DESN. 1 L 0,79 | Pain de mie 05 kg | Leclerc | 0205354010501 | fuzzy | 1 |
| 4 | PAN PAYES 0,500 KG × 2,49 EUR = 1,25 EUR | Yaourt nature n°4 125 g | Nature bio | 3257981685307 | fuzzy | 1 |
| 5 | YOGUR NOMB. 4 1,25 | Yaourt nature n°4 45 g | Nature Bio | 3257982161015 | fuzzy | 2 |
| 6 | YOGUR NOMB. 4 0,45 2,80 | Eau plate 6 unités | nan'nie | 3700004295507 | fuzzy | 1 |


### Step 6: Node `fuzzy_enrich`
Time offset: 4.42s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | BLATANO CANAD. | Blé farine ou semoule 12 kg | Natali | 3176800000711 | fuzzy | 1 |
| 2 | 1,200 KG 1,200 KG × 1,99 EUR = 2,39 EUR | Lait demi-écrémé 1 L | Envia | 20842659 | fuzzy | 1 |
| 3 | LECHE DESN. 1 L 0,79 | Pain de mie 05 kg | Leclerc | 0205354010501 | fuzzy | 1 |
| 4 | PAN PAYES 0,500 KG × 2,49 EUR = 1,25 EUR | Yaourt nature n°4 125 g | Nature bio | 3257981685307 | fuzzy | 1 |
| 5 | YOGUR NOMB. 4 1,25 | Yaourt nature n°4 45 g | Nature Bio | 3257982161015 | fuzzy | 2 |
| 6 | YOGUR NOMB. 4 0,45 2,80 | Eau plate 6 unités | nan'nie | 3700004295507 | fuzzy | 1 |


### Step 7: Node `get_plastic_info`
Time offset: 4.44s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | BLATANO CANAD. | Blé farine ou semoule 12 kg | Natali | 3176800000711 | fuzzy | 1 |
| 2 | 1,200 KG 1,200 KG × 1,99 EUR = 2,39 EUR | Lait demi-écrémé 1 L | Envia | 20842659 | fuzzy | 1 |
| 3 | LECHE DESN. 1 L 0,79 | Pain de mie 05 kg | Leclerc | 0205354010501 | fuzzy | 1 |
| 4 | PAN PAYES 0,500 KG × 2,49 EUR = 1,25 EUR | Yaourt nature n°4 125 g | Nature bio | 3257981685307 | fuzzy | 1 |
| 5 | YOGUR NOMB. 4 1,25 | Yaourt nature n°4 45 g | Nature Bio | 3257982161015 | fuzzy | 2 |
| 6 | YOGUR NOMB. 4 0,45 2,80 | Eau plate 6 unités | nan'nie | 3700004295507 | fuzzy | 1 |


### Step 8: Node `image_to_plastic`
Time offset: 4.44s

## 📝 Final Results Summary

| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | BLATANO CANAD. | Blé farine ou semoule 12 kg | Natali | 3176800000711 | fuzzy | 1 |
| 2 | 1,200 KG 1,200 KG × 1,99 EUR = 2,39 EUR | Lait demi-écrémé 1 L | Envia | 20842659 | fuzzy | 1 |
| 3 | LECHE DESN. 1 L 0,79 | Pain de mie 05 kg | Leclerc | 0205354010501 | fuzzy | 1 |
| 4 | PAN PAYES 0,500 KG × 2,49 EUR = 1,25 EUR | Yaourt nature n°4 125 g | Nature bio | 3257981685307 | fuzzy | 1 |
| 5 | YOGUR NOMB. 4 1,25 | Yaourt nature n°4 45 g | Nature Bio | 3257982161015 | fuzzy | 2 |
| 6 | YOGUR NOMB. 4 0,45 2,80 | Eau plate 6 unités | nan'nie | 3700004295507 | fuzzy | 1 |


