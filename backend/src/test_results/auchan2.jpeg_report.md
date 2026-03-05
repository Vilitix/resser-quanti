# Pipeline Test Report: auchan2.jpeg

**Date:** 2026-03-05 15:43:19
**File:** `auchan2.jpeg`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 5.97s

**OCR Output (Snippet):**
```text
# Auchan.fr

**BAMBERLY-SAINT-SULPICE (TROYES)**  
Téléphone: 03 25 71 54 00  
www.auchan.fr

Vous avez été accueilli par SCD  
Le 13 mai 2024 à 17:09:52

Caisse : 171  
Ticket : 5  
Hôte(sse) : 2551

---

**Début Selfscan**  
AUC MOUCHOIRS HOME .. 1,23  
FREEDENT WHITE BUBB.. 3,03  
**Fin Selfscan**

---

**Total** 4,26 €

<table>
  <thead>
    <tr>
      <th>TVAN</th>
      <th>TVA</th>
      <th>Net</th>
      <th>Brut</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>20,00</td>
      <t...
```

### Step 2: Node `clean`
Time offset: 5.97s

**OCR Output (Snippet):**
```text
**BAMBERLY-SAINT-SULPICE (TROYES)**
Téléphone: 03 25 71 54 00
AUC MOUCHOIRS HOME .. 1,23
FREEDENT WHITE BUBB.. 3,03
2 Articles
**VOTRE COMPTE WAADH !**
* AUCHAN *
```

### Step 3: Node `extract`
Time offset: 6.81s

**Store Detected:** `auchan`

**Items State:**
No items found.

### Step 4: Node `clean_post_llm`
Time offset: 6.81s

**Items State:**
No items found.

### Step 5: Node `brand_detection`
Time offset: 6.81s

**Items State:**
No items found.

### Step 6: Node `fuzzy_enrich`
Time offset: 6.81s

**Items State:**
No items found.

### Step 7: Node `get_plastic_info`
Time offset: 6.81s

**Items State:**
No items found.

### Step 8: Node `image_to_plastic`
Time offset: 6.81s

## 📝 Final Results Summary

No items found.

