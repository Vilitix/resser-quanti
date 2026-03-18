# Pipeline Test Report: leclerc3.png

**Date:** 2026-03-05 15:45:11
**File:** `leclerc3.png`

## 🔄 Step-by-Step Execution

### Step 1: Node `ocr`
Time offset: 8.69s

**OCR Output (Snippet):**
```text
# E. Leclerc

## 1928

### 1928

#### 1928

##### 1928

###### 1928

---

**1928**

**1928**

**1928**

---

**1928**

**1928**

**1928**

---

**1928**

**1928**

**1928**

---

**1928**

**1928**

**1928**

---

**1928**

**1928**

**1928**

---

**1928**

**1928**

**1928**

---

**1928**

**1928**

**1928**

---

**1928**

**1928**

**1928**

---

**1928**

**1928**

**1928**

---

**1928**

**1928**

**1928**

---

**1928**

**1928**

**1928**

---

**1928**

**1928**

**1928**

---

**1928...
```

### Step 2: Node `clean`
Time offset: 8.69s

**OCR Output (Snippet):**
```text
## 1928
### 1928
#### 1928
##### 1928
###### 1928
```

### Step 3: Node `extract`
Time offset: 10.99s

**Store Detected:** `unknown`

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | ## 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 2 | ### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 3 | #### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 4 | ##### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 5 | ###### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |


### Step 4: Node `clean_post_llm`
Time offset: 10.99s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | ## 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 2 | ### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 3 | #### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 4 | ##### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 5 | ###### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |


### Step 5: Node `brand_detection`
Time offset: 10.99s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | ## 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 2 | ### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 3 | #### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 4 | ##### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 5 | ###### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |


### Step 6: Node `fuzzy_enrich`
Time offset: 11.13s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | ## 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 2 | ### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 3 | #### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 4 | ##### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 5 | ###### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |


### Step 7: Node `get_plastic_info`
Time offset: 11.14s

**Items State:**
| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | ## 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 2 | ### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 3 | #### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 4 | ##### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 5 | ###### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |


### Step 8: Node `image_to_plastic`
Time offset: 11.14s

## 📝 Final Results Summary

| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |
|---|---|---|---|---|---|---|
| 1 | ## 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 2 | ### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 3 | #### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 4 | ##### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |
| 5 | ###### 1928 | Article 1928 non identifié |  | 0064777399637 | fuzzy | 1 |


