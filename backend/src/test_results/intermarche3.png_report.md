# Pipeline Test Report: intermarche3.png

**Date:** 2026-03-05 15:44:43
**File:** `intermarche3.png`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 5.34s

**OCR Output (Snippet):**
```text
# Intermarché

SAS GREECE-6  
ZAC CHATEAUFARINE  
25000 BESANCON  
TEL: 08.31.41.44.00  

pdv10663@mousquetaires.com  

OUVERT DU LUNDI AU SAMEDI  
DE 08H30 A 20H30  

PERLE LAIT PANAC. AR 3,73 EUR A  
ALWAYS SS VETEMENT L 24,81 EUR A  
SOD BOX TORT RICOT/E 2,95 EUR A  
MCCAIN FRITES COTE B 2,94 EUR A  
DUCROS ANTHE 13G 1,82 EUR A  
CONCOMBRE PIECE 1,39 EUR A  
PAT SKYR NATURE 450G 1,98 EUR A  
3 Total-Vign. CURVER  
MONTANT DU CB SANS CONTACT 39,62 EUR  
39,62 EUR  

Nombre d'articles vendus= 7...
```

### Step 2: Node `clean`
Time offset: 5.35s

**OCR Output (Snippet):**
```text
SAS GREECE-6
ZAC CHATEAUFARINE
25000 BESANCON
OUVERT DU LUNDI AU SAMEDI
DE 08H30 A 20H30
PERLE LAIT PANAC. AR 3,73 EUR A
ALWAYS SS VETEMENT L 24,81 EUR A
SOD BOX TORT RICOT/E 2,95 EUR A
MCCAIN FRITES COTE B 2,94 EUR A
DUCROS ANTHE 13G 1,82 EUR A
CONCOMBRE PIECE 1,39 EUR A
PAT SKYR NATURE 450G 1,98 EUR A
39,62 EUR
A RENDRE 0,00 EUR
A 5,50
MU0663 C08 09082 T0068
A TRES BIENTOUT DANS VOTRE MAGASIN
```

### Step 3: Node `extract`
Time offset: 7.12s

**Store Detected:** `unknown`

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | PERLE LAIT PANAC. AR 3,73 EUR A | Lait Panaché Perle 373 L | Délisse, Marque Repère | 3564700007174 | fuzzy | 1 |
| 2 | ALWAYS SS VETEMENT L 24,81 EUR A | Vêtement Always T-shirt ou polo |  | 5060307411768 | fuzzy | 1 |
| 3 | SOD BOX TORT RICOT/E 2,95 EUR A | Boîte de sodas Ricoté | Michel Cluizel | 0659253195201 | fuzzy | 1 |
| 4 | MCCAIN FRITES COTE B 2,94 EUR A | Frites McCain à cuire | McCain | 3256830002357 | fuzzy | 1 |
| 5 | DUCROS ANTHE 13G 1,82 EUR A | Anthe thé ou infusion Ducros 13g | Lipton | 0068400295136 | fuzzy | 1 |
| 6 | CONCOMBRE PIECE 1,39 EUR A | Concombre pièce | Agro bio | 3760034600115 | fuzzy | 1 |
| 7 | PAT SKYR NATURE 450G 1,98 EUR A | Skyr nature yaourt grec Pat 450g | Nature Bio | 3257982161015 | fuzzy | 1 |


### Step 4: Node `clean_post_llm`
Time offset: 7.12s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | PERLE LAIT PANAC. AR 3,73 EUR A | Lait Panaché Perle 373 L | Délisse, Marque Repère | 3564700007174 | fuzzy | 1 |
| 2 | ALWAYS SS VETEMENT L 24,81 EUR A | Vêtement Always T-shirt ou polo |  | 5060307411768 | fuzzy | 1 |
| 3 | SOD BOX TORT RICOT/E 2,95 EUR A | Boîte de sodas Ricoté | Michel Cluizel | 0659253195201 | fuzzy | 1 |
| 4 | MCCAIN FRITES COTE B 2,94 EUR A | Frites McCain à cuire | McCain | 3256830002357 | fuzzy | 1 |
| 5 | DUCROS ANTHE 13G 1,82 EUR A | Anthe thé ou infusion Ducros 13g | Lipton | 0068400295136 | fuzzy | 1 |
| 6 | CONCOMBRE PIECE 1,39 EUR A | Concombre pièce | Agro bio | 3760034600115 | fuzzy | 1 |
| 7 | PAT SKYR NATURE 450G 1,98 EUR A | Skyr nature yaourt grec Pat 450g | Nature Bio | 3257982161015 | fuzzy | 1 |


### Step 5: Node `brand_detection`
Time offset: 7.12s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | PERLE LAIT PANAC. AR 3,73 EUR A | Lait Panaché Perle 373 L | Délisse, Marque Repère | 3564700007174 | fuzzy | 1 |
| 2 | ALWAYS SS VETEMENT L 24,81 EUR A | Vêtement Always T-shirt ou polo |  | 5060307411768 | fuzzy | 1 |
| 3 | SOD BOX TORT RICOT/E 2,95 EUR A | Boîte de sodas Ricoté | Michel Cluizel | 0659253195201 | fuzzy | 1 |
| 4 | MCCAIN FRITES COTE B 2,94 EUR A | Frites McCain à cuire | McCain | 3256830002357 | fuzzy | 1 |
| 5 | DUCROS ANTHE 13G 1,82 EUR A | Anthe thé ou infusion Ducros 13g | Lipton | 0068400295136 | fuzzy | 1 |
| 6 | CONCOMBRE PIECE 1,39 EUR A | Concombre pièce | Agro bio | 3760034600115 | fuzzy | 1 |
| 7 | PAT SKYR NATURE 450G 1,98 EUR A | Skyr nature yaourt grec Pat 450g | Nature Bio | 3257982161015 | fuzzy | 1 |


### Step 6: Node `fuzzy_enrich`
Time offset: 8.99s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | PERLE LAIT PANAC. AR 3,73 EUR A | Lait Panaché Perle 373 L | Délisse, Marque Repère | 3564700007174 | fuzzy | 1 |
| 2 | ALWAYS SS VETEMENT L 24,81 EUR A | Vêtement Always T-shirt ou polo |  | 5060307411768 | fuzzy | 1 |
| 3 | SOD BOX TORT RICOT/E 2,95 EUR A | Boîte de sodas Ricoté | Michel Cluizel | 0659253195201 | fuzzy | 1 |
| 4 | MCCAIN FRITES COTE B 2,94 EUR A | Frites McCain à cuire | McCain | 3256830002357 | fuzzy | 1 |
| 5 | DUCROS ANTHE 13G 1,82 EUR A | Anthe thé ou infusion Ducros 13g | Lipton | 0068400295136 | fuzzy | 1 |
| 6 | CONCOMBRE PIECE 1,39 EUR A | Concombre pièce | Agro bio | 3760034600115 | fuzzy | 1 |
| 7 | PAT SKYR NATURE 450G 1,98 EUR A | Skyr nature yaourt grec Pat 450g | Nature Bio | 3257982161015 | fuzzy | 1 |


### Step 7: Node `get_plastic_info`
Time offset: 9.00s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | PERLE LAIT PANAC. AR 3,73 EUR A | Lait Panaché Perle 373 L | Délisse, Marque Repère | 3564700007174 | fuzzy | 1 |
| 2 | ALWAYS SS VETEMENT L 24,81 EUR A | Vêtement Always T-shirt ou polo |  | 5060307411768 | fuzzy | 1 |
| 3 | SOD BOX TORT RICOT/E 2,95 EUR A | Boîte de sodas Ricoté | Michel Cluizel | 0659253195201 | fuzzy | 1 |
| 4 | MCCAIN FRITES COTE B 2,94 EUR A | Frites McCain à cuire | McCain | 3256830002357 | fuzzy | 1 |
| 5 | DUCROS ANTHE 13G 1,82 EUR A | Anthe thé ou infusion Ducros 13g | Lipton | 0068400295136 | fuzzy | 1 |
| 6 | CONCOMBRE PIECE 1,39 EUR A | Concombre pièce | Agro bio | 3760034600115 | fuzzy | 1 |
| 7 | PAT SKYR NATURE 450G 1,98 EUR A | Skyr nature yaourt grec Pat 450g | Nature Bio | 3257982161015 | fuzzy | 1 |


### Step 8: Node `image_to_plastic`
Time offset: 9.00s

## 📝 Final Results Summary

| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | PERLE LAIT PANAC. AR 3,73 EUR A | Lait Panaché Perle 373 L | Délisse, Marque Repère | 3564700007174 | fuzzy | 1 |
| 2 | ALWAYS SS VETEMENT L 24,81 EUR A | Vêtement Always T-shirt ou polo |  | 5060307411768 | fuzzy | 1 |
| 3 | SOD BOX TORT RICOT/E 2,95 EUR A | Boîte de sodas Ricoté | Michel Cluizel | 0659253195201 | fuzzy | 1 |
| 4 | MCCAIN FRITES COTE B 2,94 EUR A | Frites McCain à cuire | McCain | 3256830002357 | fuzzy | 1 |
| 5 | DUCROS ANTHE 13G 1,82 EUR A | Anthe thé ou infusion Ducros 13g | Lipton | 0068400295136 | fuzzy | 1 |
| 6 | CONCOMBRE PIECE 1,39 EUR A | Concombre pièce | Agro bio | 3760034600115 | fuzzy | 1 |
| 7 | PAT SKYR NATURE 450G 1,98 EUR A | Skyr nature yaourt grec Pat 450g | Nature Bio | 3257982161015 | fuzzy | 1 |


