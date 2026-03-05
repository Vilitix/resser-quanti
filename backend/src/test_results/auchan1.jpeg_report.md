# Pipeline Test Report: auchan1.jpeg

**Date:** 2026-03-05 15:43:12
**File:** `auchan1.jpeg`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 10.07s

**OCR Output (Snippet):**
```text
# AUCHAN

La Cloche D'Or  
Auchan Cloche d'Or  
L-2411 LUXEMBOURG  
tel : 352/43 77 43 1  
www.auchan.lu  

Vous avez été accueilli par SCO  
le 08 mars 2024 à 10:48:51  

Caisse : 040  
Ticket : 2496  
Hôtel(sse) : 7061  

---

<table>
  <tr>
    <td>RABENHORST GEMUESAFT</td>
    <td>1*2,99</td>
    <td>2,99</td>
  </tr>
  <tr>
    <td>+ RO91 / CONSIGNE BOUTEILLE..</td>
    <td></td>
    <td>0,19</td>
  </tr>
  <tr>
    <td>ARBREV LIQ VAIS FLE..</td>
    <td>1*1,89</td>
    <td>1,89</td>
  </tr...
```

### Step 2: Node `clean`
Time offset: 10.07s

**OCR Output (Snippet):**
```text
# AUCHAN
L-2411 LUXEMBOURG
RABENHORST GEMUESAFT
+ RO91 / CONSIGNE BOUTEILLE..
ARBREV LIQ VAIS FLE..
GB MACADAMIA BIO
KEFIR 0.5 L
ARBRE REC LES LIQ P..
GOURMET GOLD TIMBAL..
GB NOIX BRESIL 250G
FELIX PARTY MIX MAX..
BALCAT PATE A FILO ..
BIO LYRE AIGUILLETT..
BIO LYRE AIGUILLETT..
EMINCEE DE VEAU
OEUF'S BLANC L
EPINARDS BIO EMBALLEE
BIO NYRT ENTIER 5..
BIO FUMAGALLI TACCH..
ARBREV TAB LV BICAR..
ARBREV TAB LV CITRO..
```

### Step 3: Node `extract`
Time offset: 15.83s

**Store Detected:** `auchan`

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | L-2411 LUXEMBOURG | Lait Luxembourg 1L | Luxlait | 5450168511620 | fuzzy | 1 |
| 2 | RABENHORST GEMUESAFT | Gemüseaft Jus de légumes Rabenhorst | Rabenhorst | 4004191004171 | fuzzy | 1 |
| 3 | + RO91 / CONSIGNE BOUTEILLE.. | Consigne bouteille | Ogeu | 3119070959013 | fuzzy | 1 |
| 4 | ARBREV LIQ VAIS FLE.. | Liquide vaisselle Arbrev | Pouce | 3596710517565 | fuzzy | 1 |
| 5 | GB MACADAMIA BIO | Beurre de cacahuète Macadamia bio | Jean Hervé, ti! bio | 3390390002249 | fuzzy | 1 |
| 6 | KEFIR 0.5 L | Kéfir 05L |  | 3850108030532 | fuzzy | 1 |
| 7 | ARBRE REC LES LIQ P.. | Liquide lessive Arbrev |  | 20827045 | fuzzy | 1 |
| 8 | GOURMET GOLD TIMBAL.. | Timbal Gourmet Gold | Alb Gold | 4005961002304 | fuzzy | 1 |
| 9 | GB NOIX BRESIL 250G | Noix du Brésil bio 250g | Racines Bio | 3700019520922 | fuzzy | 1 |
| 10 | FELIX PARTY MIX MAX.. | Mélange pour fête Felix Party Mix Max | Felix | 7613033737091 | fuzzy | 1 |
| 11 | BALCAT PATE A FILO .. | Pâte à filer Balcat |  | 0002000004316 | fuzzy | 1 |
| 12 | BIO LYRE AIGUILLETT.. | Lyre en aiguillettes bio | Biocoop | 2268601071043 | fuzzy | 1 |
| 13 | BIO LYRE AIGUILLETT.. | Lyre en aiguillettes bio | Biocoop | 2268601071043 | fuzzy | 1 |
| 14 | EMINCEE DE VEAU | Émincé de veau | Migros | 7613269685692 | fuzzy | 1 |
| 15 | OEUF'S BLANC L | Œufs blancs 1L | Nutri | 0061719011930 | fuzzy | 1 |
| 16 | EPINARDS BIO EMBALLEE | Épinards bio en sachet | Casino, Casino Bio | 3222473991747 | fuzzy | 1 |
| 17 | BIO NYRT ENTIER 5.. | Nyrt entier bio 5... | Casino bio | 3222475124747 | fuzzy | 1 |
| 18 | BIO FUMAGALLI TACCH.. | Fumagalli bio taccalin ? | Fumagalli | 8002469691975 | fuzzy | 1 |
| 19 | ARBREV TAB LV BICAR.. | Tablette lavante liquide Arbrev bicarbonate | DV SAS | 3555080708591 | fuzzy | 1 |
| 20 | ARBREV TAB LV CITRO.. | Tablette lavante liquide Arbrev citron | Maison Guinguet | 3701474901455 | fuzzy | 1 |


### Step 4: Node `clean_post_llm`
Time offset: 15.83s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | L-2411 LUXEMBOURG | Lait Luxembourg 1L | Luxlait | 5450168511620 | fuzzy | 1 |
| 2 | RABENHORST GEMUESAFT | Gemüseaft Jus de légumes Rabenhorst | Rabenhorst | 4004191004171 | fuzzy | 1 |
| 3 | + RO91 / CONSIGNE BOUTEILLE.. | Consigne bouteille | Ogeu | 3119070959013 | fuzzy | 1 |
| 4 | ARBREV LIQ VAIS FLE.. | Liquide vaisselle Arbrev | Pouce | 3596710517565 | fuzzy | 1 |
| 5 | GB MACADAMIA BIO | Beurre de cacahuète Macadamia bio | Jean Hervé, ti! bio | 3390390002249 | fuzzy | 1 |
| 6 | KEFIR 0.5 L | Kéfir 05L |  | 3850108030532 | fuzzy | 1 |
| 7 | ARBRE REC LES LIQ P.. | Liquide lessive Arbrev |  | 20827045 | fuzzy | 1 |
| 8 | GOURMET GOLD TIMBAL.. | Timbal Gourmet Gold | Alb Gold | 4005961002304 | fuzzy | 1 |
| 9 | GB NOIX BRESIL 250G | Noix du Brésil bio 250g | Racines Bio | 3700019520922 | fuzzy | 1 |
| 10 | FELIX PARTY MIX MAX.. | Mélange pour fête Felix Party Mix Max | Felix | 7613033737091 | fuzzy | 1 |
| 11 | BALCAT PATE A FILO .. | Pâte à filer Balcat |  | 0002000004316 | fuzzy | 1 |
| 12 | BIO LYRE AIGUILLETT.. | Lyre en aiguillettes bio | Biocoop | 2268601071043 | fuzzy | 1 |
| 13 | BIO LYRE AIGUILLETT.. | Lyre en aiguillettes bio | Biocoop | 2268601071043 | fuzzy | 1 |
| 14 | EMINCEE DE VEAU | Émincé de veau | Migros | 7613269685692 | fuzzy | 1 |
| 15 | OEUF'S BLANC L | Œufs blancs 1L | Nutri | 0061719011930 | fuzzy | 1 |
| 16 | EPINARDS BIO EMBALLEE | Épinards bio en sachet | Casino, Casino Bio | 3222473991747 | fuzzy | 1 |
| 17 | BIO NYRT ENTIER 5.. | Nyrt entier bio 5... | Casino bio | 3222475124747 | fuzzy | 1 |
| 18 | BIO FUMAGALLI TACCH.. | Fumagalli bio taccalin ? | Fumagalli | 8002469691975 | fuzzy | 1 |
| 19 | ARBREV TAB LV BICAR.. | Tablette lavante liquide Arbrev bicarbonate | DV SAS | 3555080708591 | fuzzy | 1 |
| 20 | ARBREV TAB LV CITRO.. | Tablette lavante liquide Arbrev citron | Maison Guinguet | 3701474901455 | fuzzy | 1 |


### Step 5: Node `brand_detection`
Time offset: 15.91s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | L-2411 LUXEMBOURG | Lait Luxembourg 1L | Luxlait | 5450168511620 | fuzzy | 1 |
| 2 | RABENHORST GEMUESAFT | Gemüseaft Jus de légumes Rabenhorst | Rabenhorst | 4004191004171 | fuzzy | 1 |
| 3 | + RO91 / CONSIGNE BOUTEILLE.. | Consigne bouteille | Ogeu | 3119070959013 | fuzzy | 1 |
| 4 | ARBREV LIQ VAIS FLE.. | Liquide vaisselle Arbrev | Pouce | 3596710517565 | fuzzy | 1 |
| 5 | GB MACADAMIA BIO | Beurre de cacahuète Macadamia bio | Jean Hervé, ti! bio | 3390390002249 | fuzzy | 1 |
| 6 | KEFIR 0.5 L | Kéfir 05L |  | 3850108030532 | fuzzy | 1 |
| 7 | ARBRE REC LES LIQ P.. | Liquide lessive Arbrev |  | 20827045 | fuzzy | 1 |
| 8 | GOURMET GOLD TIMBAL.. | Timbal Gourmet Gold | Alb Gold | 4005961002304 | fuzzy | 1 |
| 9 | GB NOIX BRESIL 250G | Noix du Brésil bio 250g | Racines Bio | 3700019520922 | fuzzy | 1 |
| 10 | FELIX PARTY MIX MAX.. | Mélange pour fête Felix Party Mix Max | Felix | 7613033737091 | fuzzy | 1 |
| 11 | BALCAT PATE A FILO .. | Pâte à filer Balcat |  | 0002000004316 | fuzzy | 1 |
| 12 | BIO LYRE AIGUILLETT.. | Lyre en aiguillettes bio | Biocoop | 2268601071043 | fuzzy | 1 |
| 13 | BIO LYRE AIGUILLETT.. | Lyre en aiguillettes bio | Biocoop | 2268601071043 | fuzzy | 1 |
| 14 | EMINCEE DE VEAU | Émincé de veau | Migros | 7613269685692 | fuzzy | 1 |
| 15 | OEUF'S BLANC L | Œufs blancs 1L | Nutri | 0061719011930 | fuzzy | 1 |
| 16 | EPINARDS BIO EMBALLEE | Épinards bio en sachet | Casino, Casino Bio | 3222473991747 | fuzzy | 1 |
| 17 | BIO NYRT ENTIER 5.. | Nyrt entier bio 5... | Casino bio | 3222475124747 | fuzzy | 1 |
| 18 | BIO FUMAGALLI TACCH.. | Fumagalli bio taccalin ? | Fumagalli | 8002469691975 | fuzzy | 1 |
| 19 | ARBREV TAB LV BICAR.. | Tablette lavante liquide Arbrev bicarbonate | DV SAS | 3555080708591 | fuzzy | 1 |
| 20 | ARBREV TAB LV CITRO.. | Tablette lavante liquide Arbrev citron | Maison Guinguet | 3701474901455 | fuzzy | 1 |


### Step 6: Node `fuzzy_enrich`
Time offset: 24.41s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | L-2411 LUXEMBOURG | Lait Luxembourg 1L | Luxlait | 5450168511620 | fuzzy | 1 |
| 2 | RABENHORST GEMUESAFT | Gemüseaft Jus de légumes Rabenhorst | Rabenhorst | 4004191004171 | fuzzy | 1 |
| 3 | + RO91 / CONSIGNE BOUTEILLE.. | Consigne bouteille | Ogeu | 3119070959013 | fuzzy | 1 |
| 4 | ARBREV LIQ VAIS FLE.. | Liquide vaisselle Arbrev | Pouce | 3596710517565 | fuzzy | 1 |
| 5 | GB MACADAMIA BIO | Beurre de cacahuète Macadamia bio | Jean Hervé, ti! bio | 3390390002249 | fuzzy | 1 |
| 6 | KEFIR 0.5 L | Kéfir 05L |  | 3850108030532 | fuzzy | 1 |
| 7 | ARBRE REC LES LIQ P.. | Liquide lessive Arbrev |  | 20827045 | fuzzy | 1 |
| 8 | GOURMET GOLD TIMBAL.. | Timbal Gourmet Gold | Alb Gold | 4005961002304 | fuzzy | 1 |
| 9 | GB NOIX BRESIL 250G | Noix du Brésil bio 250g | Racines Bio | 3700019520922 | fuzzy | 1 |
| 10 | FELIX PARTY MIX MAX.. | Mélange pour fête Felix Party Mix Max | Felix | 7613033737091 | fuzzy | 1 |
| 11 | BALCAT PATE A FILO .. | Pâte à filer Balcat |  | 0002000004316 | fuzzy | 1 |
| 12 | BIO LYRE AIGUILLETT.. | Lyre en aiguillettes bio | Biocoop | 2268601071043 | fuzzy | 1 |
| 13 | BIO LYRE AIGUILLETT.. | Lyre en aiguillettes bio | Biocoop | 2268601071043 | fuzzy | 1 |
| 14 | EMINCEE DE VEAU | Émincé de veau | Migros | 7613269685692 | fuzzy | 1 |
| 15 | OEUF'S BLANC L | Œufs blancs 1L | Nutri | 0061719011930 | fuzzy | 1 |
| 16 | EPINARDS BIO EMBALLEE | Épinards bio en sachet | Casino, Casino Bio | 3222473991747 | fuzzy | 1 |
| 17 | BIO NYRT ENTIER 5.. | Nyrt entier bio 5... | Casino bio | 3222475124747 | fuzzy | 1 |
| 18 | BIO FUMAGALLI TACCH.. | Fumagalli bio taccalin ? | Fumagalli | 8002469691975 | fuzzy | 1 |
| 19 | ARBREV TAB LV BICAR.. | Tablette lavante liquide Arbrev bicarbonate | DV SAS | 3555080708591 | fuzzy | 1 |
| 20 | ARBREV TAB LV CITRO.. | Tablette lavante liquide Arbrev citron | Maison Guinguet | 3701474901455 | fuzzy | 1 |


### Step 7: Node `get_plastic_info`
Time offset: 24.44s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | L-2411 LUXEMBOURG | Lait Luxembourg 1L | Luxlait | 5450168511620 | fuzzy | 1 |
| 2 | RABENHORST GEMUESAFT | Gemüseaft Jus de légumes Rabenhorst | Rabenhorst | 4004191004171 | fuzzy | 1 |
| 3 | + RO91 / CONSIGNE BOUTEILLE.. | Consigne bouteille | Ogeu | 3119070959013 | fuzzy | 1 |
| 4 | ARBREV LIQ VAIS FLE.. | Liquide vaisselle Arbrev | Pouce | 3596710517565 | fuzzy | 1 |
| 5 | GB MACADAMIA BIO | Beurre de cacahuète Macadamia bio | Jean Hervé, ti! bio | 3390390002249 | fuzzy | 1 |
| 6 | KEFIR 0.5 L | Kéfir 05L |  | 3850108030532 | fuzzy | 1 |
| 7 | ARBRE REC LES LIQ P.. | Liquide lessive Arbrev |  | 20827045 | fuzzy | 1 |
| 8 | GOURMET GOLD TIMBAL.. | Timbal Gourmet Gold | Alb Gold | 4005961002304 | fuzzy | 1 |
| 9 | GB NOIX BRESIL 250G | Noix du Brésil bio 250g | Racines Bio | 3700019520922 | fuzzy | 1 |
| 10 | FELIX PARTY MIX MAX.. | Mélange pour fête Felix Party Mix Max | Felix | 7613033737091 | fuzzy | 1 |
| 11 | BALCAT PATE A FILO .. | Pâte à filer Balcat |  | 0002000004316 | fuzzy | 1 |
| 12 | BIO LYRE AIGUILLETT.. | Lyre en aiguillettes bio | Biocoop | 2268601071043 | fuzzy | 1 |
| 13 | BIO LYRE AIGUILLETT.. | Lyre en aiguillettes bio | Biocoop | 2268601071043 | fuzzy | 1 |
| 14 | EMINCEE DE VEAU | Émincé de veau | Migros | 7613269685692 | fuzzy | 1 |
| 15 | OEUF'S BLANC L | Œufs blancs 1L | Nutri | 0061719011930 | fuzzy | 1 |
| 16 | EPINARDS BIO EMBALLEE | Épinards bio en sachet | Casino, Casino Bio | 3222473991747 | fuzzy | 1 |
| 17 | BIO NYRT ENTIER 5.. | Nyrt entier bio 5... | Casino bio | 3222475124747 | fuzzy | 1 |
| 18 | BIO FUMAGALLI TACCH.. | Fumagalli bio taccalin ? | Fumagalli | 8002469691975 | fuzzy | 1 |
| 19 | ARBREV TAB LV BICAR.. | Tablette lavante liquide Arbrev bicarbonate | DV SAS | 3555080708591 | fuzzy | 1 |
| 20 | ARBREV TAB LV CITRO.. | Tablette lavante liquide Arbrev citron | Maison Guinguet | 3701474901455 | fuzzy | 1 |


### Step 8: Node `image_to_plastic`
Time offset: 24.44s

## 📝 Final Results Summary

| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | L-2411 LUXEMBOURG | Lait Luxembourg 1L | Luxlait | 5450168511620 | fuzzy | 1 |
| 2 | RABENHORST GEMUESAFT | Gemüseaft Jus de légumes Rabenhorst | Rabenhorst | 4004191004171 | fuzzy | 1 |
| 3 | + RO91 / CONSIGNE BOUTEILLE.. | Consigne bouteille | Ogeu | 3119070959013 | fuzzy | 1 |
| 4 | ARBREV LIQ VAIS FLE.. | Liquide vaisselle Arbrev | Pouce | 3596710517565 | fuzzy | 1 |
| 5 | GB MACADAMIA BIO | Beurre de cacahuète Macadamia bio | Jean Hervé, ti! bio | 3390390002249 | fuzzy | 1 |
| 6 | KEFIR 0.5 L | Kéfir 05L |  | 3850108030532 | fuzzy | 1 |
| 7 | ARBRE REC LES LIQ P.. | Liquide lessive Arbrev |  | 20827045 | fuzzy | 1 |
| 8 | GOURMET GOLD TIMBAL.. | Timbal Gourmet Gold | Alb Gold | 4005961002304 | fuzzy | 1 |
| 9 | GB NOIX BRESIL 250G | Noix du Brésil bio 250g | Racines Bio | 3700019520922 | fuzzy | 1 |
| 10 | FELIX PARTY MIX MAX.. | Mélange pour fête Felix Party Mix Max | Felix | 7613033737091 | fuzzy | 1 |
| 11 | BALCAT PATE A FILO .. | Pâte à filer Balcat |  | 0002000004316 | fuzzy | 1 |
| 12 | BIO LYRE AIGUILLETT.. | Lyre en aiguillettes bio | Biocoop | 2268601071043 | fuzzy | 1 |
| 13 | BIO LYRE AIGUILLETT.. | Lyre en aiguillettes bio | Biocoop | 2268601071043 | fuzzy | 1 |
| 14 | EMINCEE DE VEAU | Émincé de veau | Migros | 7613269685692 | fuzzy | 1 |
| 15 | OEUF'S BLANC L | Œufs blancs 1L | Nutri | 0061719011930 | fuzzy | 1 |
| 16 | EPINARDS BIO EMBALLEE | Épinards bio en sachet | Casino, Casino Bio | 3222473991747 | fuzzy | 1 |
| 17 | BIO NYRT ENTIER 5.. | Nyrt entier bio 5... | Casino bio | 3222475124747 | fuzzy | 1 |
| 18 | BIO FUMAGALLI TACCH.. | Fumagalli bio taccalin ? | Fumagalli | 8002469691975 | fuzzy | 1 |
| 19 | ARBREV TAB LV BICAR.. | Tablette lavante liquide Arbrev bicarbonate | DV SAS | 3555080708591 | fuzzy | 1 |
| 20 | ARBREV TAB LV CITRO.. | Tablette lavante liquide Arbrev citron | Maison Guinguet | 3701474901455 | fuzzy | 1 |


