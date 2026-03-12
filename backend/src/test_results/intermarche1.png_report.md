# Pipeline Test Report: intermarche1.png

**Date:** 2026-03-05 15:44:25
**File:** `intermarche1.png`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 4.99s

**OCR Output (Snippet):**
```text
# Intermarché

SAS BERCHEL  
830 AVENUE FOCH  
16600 RUELLE SUR TOUVRE  
TEL : 05 45 65 48 74

TWIX MINIS 403G 3,64 EUR A  
KINDER BUENO6X2 BARR 3,30 EUR A  
CELEBRATION BALLOTIN 4,64 EUR A  
M&M'S PEANUT POCHON 3,65 EUR A  
MINI KIT KAT 350G 3,63 EUR B  
DAIM FLOWPACK 200G 3,87 EUR A  
MINI LION 350G 3,25 EUR A  
SNICKERS MINIS 403G 3,59 EUR A  
CARAMBAR FAMILY 450G 2,51 EUR B  

**MONTANT DU**  
CB EMV

Nombre d'articles vendus=  
A RENDRE  
ESPECES 0,00 EUR

---

**RECAPITULATIF TVA**

<table...
```

### Step 2: Node `clean`
Time offset: 4.99s

**OCR Output (Snippet):**
```text
SAS BERCHEL
830 AVENUE FOCH
16600 RUELLE SUR TOUVRE
TWIX MINIS 403G 3,64 EUR A
KINDER BUENO6X2 BARR 3,30 EUR A
CELEBRATION BALLOTIN 4,64 EUR A
M&M'S PEANUT POCHON 3,65 EUR A
MINI KIT KAT 350G 3,63 EUR B
DAIM FLOWPACK 200G 3,87 EUR A
MINI LION 350G 3,25 EUR A
SNICKERS MINIS 403G 3,59 EUR A
CARAMBAR FAMILY 450G 2,51 EUR B
CB EMV
A RENDRE
A 5,50%
B 20,00%
CAISSIERE: CHANTAL
M09736 C006 00010 T0168
ECHANGE OU RECLAMATION SOUS 48H
```

### Step 3: Node `extract`
Time offset: 7.29s

**Store Detected:** `unknown`

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | TWIX MINIS 403G 3,64 EUR A | Twix Minis 403g | Twix | 5000159442572 | fuzzy | 1 |
| 2 | KINDER BUENO6X2 BARR 3,30 EUR A | Kinder Bueno Barres 6x2 | Kinder | 8000500214169 | fuzzy | 1 |
| 3 | CELEBRATION BALLOTIN 4,64 EUR A | Ballotin de Chocolats Célébration | Emerald | 0010300843252 | fuzzy | 1 |
| 4 | M&M'S PEANUT POCHON 3,65 EUR A | M&M's Peanuts Pochon | M&M's | 0040000001447 | fuzzy | 1 |
| 5 | MINI KIT KAT 350G 3,63 EUR B | Mini Kit Kat 350g | Nestlé, Kit kat mini, Kitkat | 4005500569503 | fuzzy | 1 |
| 6 | DAIM FLOWPACK 200G 3,87 EUR A | Daim Flowpack 200g | Daim | 7622210981516 | fuzzy | 1 |
| 7 | MINI LION 350G 3,25 EUR A | Mini Lion 350g | Nestlé, Lion minis | 7613287109583 | fuzzy | 1 |
| 8 | SNICKERS MINIS 403G 3,59 EUR A | Snickers Minis 403g | Snickers | 5000159473903 | fuzzy | 1 |
| 9 | CARAMBAR FAMILY 450G 2,51 EUR B | Carambar Famille 450g | Carambar | 3664346300841 | fuzzy | 1 |


### Step 4: Node `clean_post_llm`
Time offset: 7.29s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | TWIX MINIS 403G 3,64 EUR A | Twix Minis 403g | Twix | 5000159442572 | fuzzy | 1 |
| 2 | KINDER BUENO6X2 BARR 3,30 EUR A | Kinder Bueno Barres 6x2 | Kinder | 8000500214169 | fuzzy | 1 |
| 3 | CELEBRATION BALLOTIN 4,64 EUR A | Ballotin de Chocolats Célébration | Emerald | 0010300843252 | fuzzy | 1 |
| 4 | M&M'S PEANUT POCHON 3,65 EUR A | M&M's Peanuts Pochon | M&M's | 0040000001447 | fuzzy | 1 |
| 5 | MINI KIT KAT 350G 3,63 EUR B | Mini Kit Kat 350g | Nestlé, Kit kat mini, Kitkat | 4005500569503 | fuzzy | 1 |
| 6 | DAIM FLOWPACK 200G 3,87 EUR A | Daim Flowpack 200g | Daim | 7622210981516 | fuzzy | 1 |
| 7 | MINI LION 350G 3,25 EUR A | Mini Lion 350g | Nestlé, Lion minis | 7613287109583 | fuzzy | 1 |
| 8 | SNICKERS MINIS 403G 3,59 EUR A | Snickers Minis 403g | Snickers | 5000159473903 | fuzzy | 1 |
| 9 | CARAMBAR FAMILY 450G 2,51 EUR B | Carambar Famille 450g | Carambar | 3664346300841 | fuzzy | 1 |


### Step 5: Node `brand_detection`
Time offset: 7.29s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | TWIX MINIS 403G 3,64 EUR A | Twix Minis 403g | Twix | 5000159442572 | fuzzy | 1 |
| 2 | KINDER BUENO6X2 BARR 3,30 EUR A | Kinder Bueno Barres 6x2 | Kinder | 8000500214169 | fuzzy | 1 |
| 3 | CELEBRATION BALLOTIN 4,64 EUR A | Ballotin de Chocolats Célébration | Emerald | 0010300843252 | fuzzy | 1 |
| 4 | M&M'S PEANUT POCHON 3,65 EUR A | M&M's Peanuts Pochon | M&M's | 0040000001447 | fuzzy | 1 |
| 5 | MINI KIT KAT 350G 3,63 EUR B | Mini Kit Kat 350g | Nestlé, Kit kat mini, Kitkat | 4005500569503 | fuzzy | 1 |
| 6 | DAIM FLOWPACK 200G 3,87 EUR A | Daim Flowpack 200g | Daim | 7622210981516 | fuzzy | 1 |
| 7 | MINI LION 350G 3,25 EUR A | Mini Lion 350g | Nestlé, Lion minis | 7613287109583 | fuzzy | 1 |
| 8 | SNICKERS MINIS 403G 3,59 EUR A | Snickers Minis 403g | Snickers | 5000159473903 | fuzzy | 1 |
| 9 | CARAMBAR FAMILY 450G 2,51 EUR B | Carambar Famille 450g | Carambar | 3664346300841 | fuzzy | 1 |


### Step 6: Node `fuzzy_enrich`
Time offset: 7.76s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | TWIX MINIS 403G 3,64 EUR A | Twix Minis 403g | Twix | 5000159442572 | fuzzy | 1 |
| 2 | KINDER BUENO6X2 BARR 3,30 EUR A | Kinder Bueno Barres 6x2 | Kinder | 8000500214169 | fuzzy | 1 |
| 3 | CELEBRATION BALLOTIN 4,64 EUR A | Ballotin de Chocolats Célébration | Emerald | 0010300843252 | fuzzy | 1 |
| 4 | M&M'S PEANUT POCHON 3,65 EUR A | M&M's Peanuts Pochon | M&M's | 0040000001447 | fuzzy | 1 |
| 5 | MINI KIT KAT 350G 3,63 EUR B | Mini Kit Kat 350g | Nestlé, Kit kat mini, Kitkat | 4005500569503 | fuzzy | 1 |
| 6 | DAIM FLOWPACK 200G 3,87 EUR A | Daim Flowpack 200g | Daim | 7622210981516 | fuzzy | 1 |
| 7 | MINI LION 350G 3,25 EUR A | Mini Lion 350g | Nestlé, Lion minis | 7613287109583 | fuzzy | 1 |
| 8 | SNICKERS MINIS 403G 3,59 EUR A | Snickers Minis 403g | Snickers | 5000159473903 | fuzzy | 1 |
| 9 | CARAMBAR FAMILY 450G 2,51 EUR B | Carambar Famille 450g | Carambar | 3664346300841 | fuzzy | 1 |


### Step 7: Node `get_plastic_info`
Time offset: 7.77s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | TWIX MINIS 403G 3,64 EUR A | Twix Minis 403g | Twix | 5000159442572 | fuzzy | 1 |
| 2 | KINDER BUENO6X2 BARR 3,30 EUR A | Kinder Bueno Barres 6x2 | Kinder | 8000500214169 | fuzzy | 1 |
| 3 | CELEBRATION BALLOTIN 4,64 EUR A | Ballotin de Chocolats Célébration | Emerald | 0010300843252 | fuzzy | 1 |
| 4 | M&M'S PEANUT POCHON 3,65 EUR A | M&M's Peanuts Pochon | M&M's | 0040000001447 | fuzzy | 1 |
| 5 | MINI KIT KAT 350G 3,63 EUR B | Mini Kit Kat 350g | Nestlé, Kit kat mini, Kitkat | 4005500569503 | fuzzy | 1 |
| 6 | DAIM FLOWPACK 200G 3,87 EUR A | Daim Flowpack 200g | Daim | 7622210981516 | fuzzy | 1 |
| 7 | MINI LION 350G 3,25 EUR A | Mini Lion 350g | Nestlé, Lion minis | 7613287109583 | fuzzy | 1 |
| 8 | SNICKERS MINIS 403G 3,59 EUR A | Snickers Minis 403g | Snickers | 5000159473903 | fuzzy | 1 |
| 9 | CARAMBAR FAMILY 450G 2,51 EUR B | Carambar Famille 450g | Carambar | 3664346300841 | fuzzy | 1 |


### Step 8: Node `image_to_plastic`
Time offset: 7.77s

## 📝 Final Results Summary

| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | TWIX MINIS 403G 3,64 EUR A | Twix Minis 403g | Twix | 5000159442572 | fuzzy | 1 |
| 2 | KINDER BUENO6X2 BARR 3,30 EUR A | Kinder Bueno Barres 6x2 | Kinder | 8000500214169 | fuzzy | 1 |
| 3 | CELEBRATION BALLOTIN 4,64 EUR A | Ballotin de Chocolats Célébration | Emerald | 0010300843252 | fuzzy | 1 |
| 4 | M&M'S PEANUT POCHON 3,65 EUR A | M&M's Peanuts Pochon | M&M's | 0040000001447 | fuzzy | 1 |
| 5 | MINI KIT KAT 350G 3,63 EUR B | Mini Kit Kat 350g | Nestlé, Kit kat mini, Kitkat | 4005500569503 | fuzzy | 1 |
| 6 | DAIM FLOWPACK 200G 3,87 EUR A | Daim Flowpack 200g | Daim | 7622210981516 | fuzzy | 1 |
| 7 | MINI LION 350G 3,25 EUR A | Mini Lion 350g | Nestlé, Lion minis | 7613287109583 | fuzzy | 1 |
| 8 | SNICKERS MINIS 403G 3,59 EUR A | Snickers Minis 403g | Snickers | 5000159473903 | fuzzy | 1 |
| 9 | CARAMBAR FAMILY 450G 2,51 EUR B | Carambar Famille 450g | Carambar | 3664346300841 | fuzzy | 1 |


