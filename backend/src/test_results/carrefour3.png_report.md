# Pipeline Test Report: carrefour3.png

**Date:** 2026-03-05 15:44:06
**File:** `carrefour3.png`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 9.01s

**OCR Output (Snippet):**
```text
# Carrefour

**BREST**

Tel.: 02 50 47 79  
Fax: 02 50 47 79  
Lire: 09:00 à 21:00  
Vos coupons: 09:00 à 12:00  
Dern.: 09:00 à 12:00

09/09/2006 11:00:00

---

## TVA Produit

<table>
  <thead>
    <tr>
      <th>TVA</th>
      <th>QTE x P.U.</th>
      <th>Montant TVA</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>5.5%</td>
      <td>1 x 2.59</td>
      <td>2.59</td>
    </tr>
    <tr>
      <td>5.5%</td>
      <td>1 x 4.40</td>
      <td>4.40</td>
    </tr>
    <tr>
      <td>5.5%</t...
```

### Step 2: Node `clean`
Time offset: 9.01s

**OCR Output (Snippet):**
```text
QTE x P.U.
1 x 2.59
1 x 4.40
1 x 4.40
1 x 1.215
1 x 1.29
1 x 6.09
1 x 0.99
1 x 4.99
1 x 4.99
1 x 4.99
1 x 4.99
1 x 4.99
1 x 4.99
1 x 4.99
1 x 4.99
1 x 4.99
1 x 4.99
1 x 4.99
1 x 4.99
1 x 4.99
```

### Step 3: Node `extract`
Time offset: 11.62s

**Store Detected:** `unknown`

**Items State:**
No items found.

### Step 4: Node `clean_post_llm`
Time offset: 11.62s

**Items State:**
No items found.

### Step 5: Node `brand_detection`
Time offset: 11.62s

**Items State:**
No items found.

### Step 6: Node `fuzzy_enrich`
Time offset: 11.62s

**Items State:**
No items found.

### Step 7: Node `get_plastic_info`
Time offset: 11.62s

**Items State:**
No items found.

### Step 8: Node `image_to_plastic`
Time offset: 11.62s

## 📝 Final Results Summary

No items found.

