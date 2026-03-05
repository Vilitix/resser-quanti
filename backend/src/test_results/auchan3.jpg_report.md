# Pipeline Test Report: auchan3.jpg

**Date:** 2026-03-05 15:43:30
**File:** `auchan3.jpg`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 4.20s

**OCR Output (Snippet):**
```text
AUCHAN  
CLERMONT-FERRAND  
E.CLEMENTEL - 63100 CLERMONT FD  
TEL: 04 73 16 16 16  
>>> www.auchan.fr <<<

0167  
03 PAMPERS PREMIUM PROTECTION 25,45  
M124 PREMIUM PROTYEC 10,18-  
03 PAMPERS PREMIUM PROTECTION 25,45  
M124 PREMIUM PROTYEC 10,18-  
03 PLAT RECT PYREX COOK AND S 7,90  
Remise en % 50,00% 3,95-  
03 PLAT RECT PYREX COOK AND S 9,90  
Remise en % 50,00% 4,95-  
03 TRIVIAL PURSUIT DECADES 24,90  
Remise en % 50,00% 12,45-  
04*MONT ROUCOUS EAU MIN PLATE 5 2,64 13,20  
04*AUCHAN LAIT...
```

### Step 2: Node `clean`
Time offset: 4.20s

**OCR Output (Snippet):**
```text
E.CLEMENTEL - 63100 CLERMONT FD
03 PAMPERS PREMIUM PROTECTION 25,45
M124 PREMIUM PROTYEC 10,18-
03 PAMPERS PREMIUM PROTECTION 25,45
M124 PREMIUM PROTYEC 10,18-
03 PLAT RECT PYREX COOK AND S 7,90
03 PLAT RECT PYREX COOK AND S 9,90
03 TRIVIAL PURSUIT DECADES 24,90
04*MONT ROUCOUS EAU MIN PLATE 5 2,64 13,20
04*AUCHAN LAIT EQT ECR BT 6X1 2 5,04 10,08
04*EVIAN EAU PLATE 1,5L UNITA 0,52
04*EVIAN EAU PLATE 1,5L UNITA 0,52
04*LA MAISON GUIOT SIROP FRUIT 3,03
04*TROPICANA PP JUS ORANGE SS 6 1,63 9,78
Pai...
```

### Step 3: Node `extract`
Time offset: 7.17s

**Store Detected:** `auchan`

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 03 PAMPERS PREMIUM PROTECTION 25,45 | Couches Pampers Premium Protection 2545 | Bubbies | 0787325101130 | fuzzy | 2 |
| 2 | M124 PREMIUM PROTYEC 10,18- | M124 Premium Protection couches | nu3 | 4260593958430 | fuzzy | 2 |
| 3 | 03 PLAT RECT PYREX COOK AND S 7,90 | Plat rectangulaire Pyrex Cook & Serve | Youcook | 4260334164663 | fuzzy | 1 |
| 4 | 03 PLAT RECT PYREX COOK AND S 9,90 | Plat rectangulaire Pyrex Cook & Serve 990 | Cook | 3417960019763 | fuzzy | 1 |
| 5 | 03 TRIVIAL PURSUIT DECADES 24,90 | Trivial Pursuit Décades | Candia | 5010994762933 | fuzzy | 1 |
| 6 | 04*MONT ROUCOUS EAU MIN PLATE 5 2,64 13,20 | Mont Roucous Eau Minérale en Bouteille de 5L | Mont Blanc, Source Mont blanc | 8024884147615 | fuzzy | 1 |
| 7 | 04*AUCHAN LAIT EQT ECR BT 6X1 2 5,04 10,08 | Lait Équilibre Auchan 6 x 1L | Auchan | 0843517705194 | fuzzy | 1 |
| 8 | 04*EVIAN EAU PLATE 1,5L UNITA 0,52 | Eau Evian en Bouteille Plate 15L | Evian | 3068320124384 | fuzzy | 1 |
| 9 | 04*EVIAN EAU PLATE 1,5L UNITA 0,52 | Eau Evian en Bouteille Plate 15L | Evian | 3068320124384 | fuzzy | 1 |
| 10 | 04*LA MAISON GUIOT SIROP FRUIT 3,03 | Sirop de la Maison Guiot | Maison Guiot | 3265261202441 | fuzzy | 1 |
| 11 | 04*TROPICANA PP JUS ORANGE SS 6 1,63 9,78 | Jus d'orange Tropicana en Bouteille 6 x 200ml | Tropicana | 0048500201619 | fuzzy | 1 |


### Step 4: Node `clean_post_llm`
Time offset: 7.17s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 03 PAMPERS PREMIUM PROTECTION 25,45 | Couches Pampers Premium Protection 2545 | Bubbies | 0787325101130 | fuzzy | 2 |
| 2 | M124 PREMIUM PROTYEC 10,18- | M124 Premium Protection couches | nu3 | 4260593958430 | fuzzy | 2 |
| 3 | 03 PLAT RECT PYREX COOK AND S 7,90 | Plat rectangulaire Pyrex Cook & Serve | Youcook | 4260334164663 | fuzzy | 1 |
| 4 | 03 PLAT RECT PYREX COOK AND S 9,90 | Plat rectangulaire Pyrex Cook & Serve 990 | Cook | 3417960019763 | fuzzy | 1 |
| 5 | 03 TRIVIAL PURSUIT DECADES 24,90 | Trivial Pursuit Décades | Candia | 5010994762933 | fuzzy | 1 |
| 6 | 04*MONT ROUCOUS EAU MIN PLATE 5 2,64 13,20 | Mont Roucous Eau Minérale en Bouteille de 5L | Mont Blanc, Source Mont blanc | 8024884147615 | fuzzy | 1 |
| 7 | 04*AUCHAN LAIT EQT ECR BT 6X1 2 5,04 10,08 | Lait Équilibre Auchan 6 x 1L | Auchan | 0843517705194 | fuzzy | 1 |
| 8 | 04*EVIAN EAU PLATE 1,5L UNITA 0,52 | Eau Evian en Bouteille Plate 15L | Evian | 3068320124384 | fuzzy | 1 |
| 9 | 04*EVIAN EAU PLATE 1,5L UNITA 0,52 | Eau Evian en Bouteille Plate 15L | Evian | 3068320124384 | fuzzy | 1 |
| 10 | 04*LA MAISON GUIOT SIROP FRUIT 3,03 | Sirop de la Maison Guiot | Maison Guiot | 3265261202441 | fuzzy | 1 |
| 11 | 04*TROPICANA PP JUS ORANGE SS 6 1,63 9,78 | Jus d'orange Tropicana en Bouteille 6 x 200ml | Tropicana | 0048500201619 | fuzzy | 1 |


### Step 5: Node `brand_detection`
Time offset: 7.17s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 03 PAMPERS PREMIUM PROTECTION 25,45 | Couches Pampers Premium Protection 2545 | Bubbies | 0787325101130 | fuzzy | 2 |
| 2 | M124 PREMIUM PROTYEC 10,18- | M124 Premium Protection couches | nu3 | 4260593958430 | fuzzy | 2 |
| 3 | 03 PLAT RECT PYREX COOK AND S 7,90 | Plat rectangulaire Pyrex Cook & Serve | Youcook | 4260334164663 | fuzzy | 1 |
| 4 | 03 PLAT RECT PYREX COOK AND S 9,90 | Plat rectangulaire Pyrex Cook & Serve 990 | Cook | 3417960019763 | fuzzy | 1 |
| 5 | 03 TRIVIAL PURSUIT DECADES 24,90 | Trivial Pursuit Décades | Candia | 5010994762933 | fuzzy | 1 |
| 6 | 04*MONT ROUCOUS EAU MIN PLATE 5 2,64 13,20 | Mont Roucous Eau Minérale en Bouteille de 5L | Mont Blanc, Source Mont blanc | 8024884147615 | fuzzy | 1 |
| 7 | 04*AUCHAN LAIT EQT ECR BT 6X1 2 5,04 10,08 | Lait Équilibre Auchan 6 x 1L | Auchan | 0843517705194 | fuzzy | 1 |
| 8 | 04*EVIAN EAU PLATE 1,5L UNITA 0,52 | Eau Evian en Bouteille Plate 15L | Evian | 3068320124384 | fuzzy | 1 |
| 9 | 04*EVIAN EAU PLATE 1,5L UNITA 0,52 | Eau Evian en Bouteille Plate 15L | Evian | 3068320124384 | fuzzy | 1 |
| 10 | 04*LA MAISON GUIOT SIROP FRUIT 3,03 | Sirop de la Maison Guiot | Maison Guiot | 3265261202441 | fuzzy | 1 |
| 11 | 04*TROPICANA PP JUS ORANGE SS 6 1,63 9,78 | Jus d'orange Tropicana en Bouteille 6 x 200ml | Tropicana | 0048500201619 | fuzzy | 1 |


### Step 6: Node `fuzzy_enrich`
Time offset: 11.02s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 03 PAMPERS PREMIUM PROTECTION 25,45 | Couches Pampers Premium Protection 2545 | Bubbies | 0787325101130 | fuzzy | 2 |
| 2 | M124 PREMIUM PROTYEC 10,18- | M124 Premium Protection couches | nu3 | 4260593958430 | fuzzy | 2 |
| 3 | 03 PLAT RECT PYREX COOK AND S 7,90 | Plat rectangulaire Pyrex Cook & Serve | Youcook | 4260334164663 | fuzzy | 1 |
| 4 | 03 PLAT RECT PYREX COOK AND S 9,90 | Plat rectangulaire Pyrex Cook & Serve 990 | Cook | 3417960019763 | fuzzy | 1 |
| 5 | 03 TRIVIAL PURSUIT DECADES 24,90 | Trivial Pursuit Décades | Candia | 5010994762933 | fuzzy | 1 |
| 6 | 04*MONT ROUCOUS EAU MIN PLATE 5 2,64 13,20 | Mont Roucous Eau Minérale en Bouteille de 5L | Mont Blanc, Source Mont blanc | 8024884147615 | fuzzy | 1 |
| 7 | 04*AUCHAN LAIT EQT ECR BT 6X1 2 5,04 10,08 | Lait Équilibre Auchan 6 x 1L | Auchan | 0843517705194 | fuzzy | 1 |
| 8 | 04*EVIAN EAU PLATE 1,5L UNITA 0,52 | Eau Evian en Bouteille Plate 15L | Evian | 3068320124384 | fuzzy | 1 |
| 9 | 04*EVIAN EAU PLATE 1,5L UNITA 0,52 | Eau Evian en Bouteille Plate 15L | Evian | 3068320124384 | fuzzy | 1 |
| 10 | 04*LA MAISON GUIOT SIROP FRUIT 3,03 | Sirop de la Maison Guiot | Maison Guiot | 3265261202441 | fuzzy | 1 |
| 11 | 04*TROPICANA PP JUS ORANGE SS 6 1,63 9,78 | Jus d'orange Tropicana en Bouteille 6 x 200ml | Tropicana | 0048500201619 | fuzzy | 1 |


### Step 7: Node `get_plastic_info`
Time offset: 11.04s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 03 PAMPERS PREMIUM PROTECTION 25,45 | Couches Pampers Premium Protection 2545 | Bubbies | 0787325101130 | fuzzy | 2 |
| 2 | M124 PREMIUM PROTYEC 10,18- | M124 Premium Protection couches | nu3 | 4260593958430 | fuzzy | 2 |
| 3 | 03 PLAT RECT PYREX COOK AND S 7,90 | Plat rectangulaire Pyrex Cook & Serve | Youcook | 4260334164663 | fuzzy | 1 |
| 4 | 03 PLAT RECT PYREX COOK AND S 9,90 | Plat rectangulaire Pyrex Cook & Serve 990 | Cook | 3417960019763 | fuzzy | 1 |
| 5 | 03 TRIVIAL PURSUIT DECADES 24,90 | Trivial Pursuit Décades | Candia | 5010994762933 | fuzzy | 1 |
| 6 | 04*MONT ROUCOUS EAU MIN PLATE 5 2,64 13,20 | Mont Roucous Eau Minérale en Bouteille de 5L | Mont Blanc, Source Mont blanc | 8024884147615 | fuzzy | 1 |
| 7 | 04*AUCHAN LAIT EQT ECR BT 6X1 2 5,04 10,08 | Lait Équilibre Auchan 6 x 1L | Auchan | 0843517705194 | fuzzy | 1 |
| 8 | 04*EVIAN EAU PLATE 1,5L UNITA 0,52 | Eau Evian en Bouteille Plate 15L | Evian | 3068320124384 | fuzzy | 1 |
| 9 | 04*EVIAN EAU PLATE 1,5L UNITA 0,52 | Eau Evian en Bouteille Plate 15L | Evian | 3068320124384 | fuzzy | 1 |
| 10 | 04*LA MAISON GUIOT SIROP FRUIT 3,03 | Sirop de la Maison Guiot | Maison Guiot | 3265261202441 | fuzzy | 1 |
| 11 | 04*TROPICANA PP JUS ORANGE SS 6 1,63 9,78 | Jus d'orange Tropicana en Bouteille 6 x 200ml | Tropicana | 0048500201619 | fuzzy | 1 |


### Step 8: Node `image_to_plastic`
Time offset: 11.04s

## 📝 Final Results Summary

| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | 03 PAMPERS PREMIUM PROTECTION 25,45 | Couches Pampers Premium Protection 2545 | Bubbies | 0787325101130 | fuzzy | 2 |
| 2 | M124 PREMIUM PROTYEC 10,18- | M124 Premium Protection couches | nu3 | 4260593958430 | fuzzy | 2 |
| 3 | 03 PLAT RECT PYREX COOK AND S 7,90 | Plat rectangulaire Pyrex Cook & Serve | Youcook | 4260334164663 | fuzzy | 1 |
| 4 | 03 PLAT RECT PYREX COOK AND S 9,90 | Plat rectangulaire Pyrex Cook & Serve 990 | Cook | 3417960019763 | fuzzy | 1 |
| 5 | 03 TRIVIAL PURSUIT DECADES 24,90 | Trivial Pursuit Décades | Candia | 5010994762933 | fuzzy | 1 |
| 6 | 04*MONT ROUCOUS EAU MIN PLATE 5 2,64 13,20 | Mont Roucous Eau Minérale en Bouteille de 5L | Mont Blanc, Source Mont blanc | 8024884147615 | fuzzy | 1 |
| 7 | 04*AUCHAN LAIT EQT ECR BT 6X1 2 5,04 10,08 | Lait Équilibre Auchan 6 x 1L | Auchan | 0843517705194 | fuzzy | 1 |
| 8 | 04*EVIAN EAU PLATE 1,5L UNITA 0,52 | Eau Evian en Bouteille Plate 15L | Evian | 3068320124384 | fuzzy | 1 |
| 9 | 04*EVIAN EAU PLATE 1,5L UNITA 0,52 | Eau Evian en Bouteille Plate 15L | Evian | 3068320124384 | fuzzy | 1 |
| 10 | 04*LA MAISON GUIOT SIROP FRUIT 3,03 | Sirop de la Maison Guiot | Maison Guiot | 3265261202441 | fuzzy | 1 |
| 11 | 04*TROPICANA PP JUS ORANGE SS 6 1,63 9,78 | Jus d'orange Tropicana en Bouteille 6 x 200ml | Tropicana | 0048500201619 | fuzzy | 1 |


