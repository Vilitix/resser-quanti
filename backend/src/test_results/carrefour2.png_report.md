# Pipeline Test Report: carrefour2.png

**Date:** 2026-03-05 15:43:54
**File:** `carrefour2.png`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 8.92s

**OCR Output (Snippet):**
```text
# Carrefour

## MOC'S SAINT MUNION

*1970-2020*

*1970-2020*

<table>
  <thead>
    <tr>
      <th>THA</th>
      <th>Product</th>
      <th>QTE</th>
      <th>P/L</th>
      <th>Member £</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>1</td>
      <td>1</td>
      <td>1</td>
      <td>1</td>
      <td>1</td>
    </tr>
    <tr>
      <td>2</td>
      <td>1</td>
      <td>1</td>
      <td>1</td>
      <td>1</td>
    </tr>
    <tr>
      <td>3</td>
      <td>1</td>
      <td>1</td>
      <t...
```

### Step 2: Node `clean`
Time offset: 8.92s

**OCR Output (Snippet):**
```text
## MOC'S SAINT MUNION
```

### Step 3: Node `extract`
Time offset: 10.57s

**Store Detected:** `unknown`

**Items State:**
No items found.

### Step 4: Node `clean_post_llm`
Time offset: 10.57s

**Items State:**
No items found.

### Step 5: Node `brand_detection`
Time offset: 10.57s

**Items State:**
No items found.

### Step 6: Node `fuzzy_enrich`
Time offset: 10.57s

**Items State:**
No items found.

### Step 7: Node `get_plastic_info`
Time offset: 10.57s

**Items State:**
No items found.

### Step 8: Node `image_to_plastic`
Time offset: 10.57s

## 📝 Final Results Summary

No items found.

