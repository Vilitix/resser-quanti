"""Fallback OCR parsing and conversion utilities.

This module implements rule-based extraction of product names and prices
from OCR output (HTML-like or plain text). It is intended as a GPU/LLM-free
fallback extractor.
"""

from bs4 import BeautifulSoup
import json
import re
from difflib import SequenceMatcher


def is_valid_product_name(text):
    """
    Checks if the text looks like a valid product name.
    Allows ALL CAPS or Title Case, but filters out obvious noise.
    """
    text = text.strip()
    if len(text) < 3:
        return False
    
    # Filter out lines that are mostly numbers/symbols
    letters = re.sub(r'[^a-zA-Zà-üÀ-Ü]', '', text)
    if len(letters) < 2:
        return False
        
    # Reject if it looks like a phone number or date
    if re.search(r'\d{2}/\d{2}', text) or re.search(r'\d{2}\.\d{2}\.\d{4}', text):
        return False

    return True

def extract_items(ocr_content: str):
    """
    Parses OCR content and extracts product names.
    Handles both HTML-like tables (Auchan) and plain text lines (Leclerc).
    """
    soup = BeautifulSoup(ocr_content, 'html.parser')
    raw_items = [] # List of (name, price)
    
    # 1. Try Auchan-style HTML extraction
    if soup.find('tr'):
        for tr in soup.find_all('tr'):
            cells = tr.find_all('td')
            if not cells:
                continue        
            first_cell_text = cells[0].get_text(strip=True)
            
            # Use improved validation instead of just CAPS
            if is_valid_product_name(first_cell_text):
                item_name = first_cell_text
                item_name = re.sub(r'^\*', '', item_name)
                item_name = re.sub(r'\.$', '', item_name)
                
                price = "0.00"
                if len(cells) > 1:
                    price = cells[-1].get_text(strip=True)

                if item_name not in ["TVA", "TOTAL", "NET", "BRUT", "TVA%"]:
                    raw_items.append((item_name, price))
    
    # 2. Try Leclerc-style/Plain Text extraction
    if not raw_items:
        lines = ocr_content.split('\n')
        in_item_section = False
        footer_markers = ["reste à payer", "carte bancaire", "merci de votre visite", "bons de reduction", "cumul disponible", "total remises"]
        
        pending_item_name = None
        
        for line in lines:
            clean_line = line.strip()
            if not clean_line:
                continue
            
            lower_line = clean_line.lower()
            
            # Section detection
            if ">>" in clean_line or any(m in lower_line for m in ["epicerie", "cremerie", "volaill", "fruits", "legumes", "traiteur", "charcuter", "saurisserie"]):
                in_item_section = True
                pending_item_name = None 
                continue
            
            if any(marker in lower_line for marker in footer_markers) or ("total" in lower_line and "articles" in lower_line):
                in_item_section = False
                continue

            if in_item_section:
                # Check for multiplier line: e.g. "3 X 1.42€ 4.26"
                is_multiplier_line = re.search(r'\d+\s*[Xx]\s*\d+[.,]\d{2}', clean_line)
                
                # Check for price at end: e.g. "9.73" or "-0.50"
                price_match = re.search(r'(-?\d+[.,]\d{2})$', clean_line)
                
                if is_multiplier_line:
                    # If we had a pending name from the line above, it's definitely an item
                    if pending_item_name:
                        # Extract the total price for this multiplier line if present
                        m_price = price_match.group(1) if price_match else "0.00"
                        raw_items.append((pending_item_name, m_price))
                        pending_item_name = None
                    continue # Skip the multiplier line itself
                
                if price_match:
                    item_name = clean_line[:price_match.start()].strip()
                    item_name = re.sub(r'^\* ', '', item_name)
                    item_name = re.sub(r'[,. ]+$', '', item_name)
                    price = price_match.group(1)
                    
                    if is_valid_product_name(item_name):
                        raw_items.append((item_name, price))
                        pending_item_name = None
                    elif pending_item_name:
                        # Price belongs to the name on the line above
                        raw_items.append((pending_item_name, price))
                        pending_item_name = None
                else:
                    # Line with no price - could be a product name (Leclerc style)
                    if is_valid_product_name(clean_line):
                        pending_item_name = clean_line

    # 3. Fallback / Universal Extraction strategy (e.g. for Tesseract output)
    # If explicit sections were not found or yielded very few items, scan everything.
    if len(raw_items) < 2:
        lines = ocr_content.split('\n')
        pending_item_name = None
        
        for line in lines:
            clean_line = line.strip()
            if not clean_line:
                continue
            
            # Stop markers
            lower_line = clean_line.lower()
            if any(marker in lower_line for marker in ["total", "montant", "payer", "carte bancaire"]):
                 # If we found at least some items, stop at footer. 
                 # If we have 0 items, keep going just in case.
                 if len(raw_items) > 0:
                     pending_item_name = None
                     continue

            # Look for price at end of line
            price_match = re.search(r'(-?\d+[.,]\d{2})(?:[ ]?[€eE])?$', clean_line)
            
            if price_match:
                price = price_match.group(1)
                # Name is everything before the price
                potential_name = clean_line[:price_match.start()].strip()
                
                # Cleanup typical OCR noise in names
                potential_name = re.sub(r'^[*\->\.]+', '', potential_name).strip()
                
                if is_valid_product_name(potential_name):
                    raw_items.append((potential_name, price))
                    pending_item_name = None
                elif pending_item_name:
                     # Maybe the price is on a new line and name was on previous line
                     raw_items.append((pending_item_name, price))
                     pending_item_name = None
            else:
                # Store line as potential name for next iteration
                if is_valid_product_name(clean_line):
                    pending_item_name = clean_line

    # Final cleanup and fuzzy deduplication
    final_names = []
    
    for i, (name, price) in enumerate(raw_items):
        # Clean current name
        name = re.sub(r'^\* ', '', name)
        name = re.sub(r'[,. ]+$', '', name)
        
        # Filter out some common non-food noise
        if any(noise in name for noise in ["TICKET L.E.", "POINTS", "SOLDE"]):
            continue

        # Fuzzy check against NEXT item to see if current is a misread
        # (OCR sometimes repeats a block with better quality)
        is_misread = False
        if i + 1 < len(raw_items):
            next_name, next_price = raw_items[i+1]
            next_name = re.sub(r'^\* ', '', next_name).strip(" ,.")
            
            if price == next_price and name != next_name:
                similarity = SequenceMatcher(None, name, next_name).ratio()
                if similarity > 0.6: # High fuzzy match but not identical
                    is_misread = True # Skip this one in favor of the next one
        
        if not is_misread:
            final_names.append(name)
                
    return final_names

def extract_to_json(ocr_content: str) -> str:
    """
    Complete processing from OCR string to JSON string.
    Includes retail chain detection and item list.
    """
    items = extract_items(ocr_content)
    
    # Detect retail chain
    chain = "unknown"
    ocr_lower = ocr_content.lower()
    known_chains = ["auchan", "leclerc", "carrefour", "lidl", "intermarche", "superu", "biocoop", "monoprix", "match"]
    
    for c in known_chains:
        if c in ocr_lower:
            chain = c
            break
        
    result = {
        "chain": chain,
        "items": items
    }
    return json.dumps(result, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    sample_ocr_content = """
Telephone: 03.83.38.74.54  
www.auchan.fr

Vous avez été accueilli par CLAIRE  
Le 14 décembre 2025 à 10:52:33

Caisse : 008  
Ticket : 76832  
Hôte(sse) : 513

<table>
  <tr>
    <td>AUCHAN SUCRE BLANC</td>
    <td>1,67</td>
  </tr>
  <tr>
    <td>*VERGERS ASTERIX PO.</td>
    <td>5,38</td>
  </tr>
  <tr>
    <td>*QUAKER CRUESLI CHO.</td>
    <td>2,93</td>
  </tr>
  <tr>
    <td>*SUZIWAN SAUCE SOJA.</td>
    <td>2,13</td>
  </tr>
  <tr>
    <td>*BARILLA SAUCE PEST.</td>
    <td>1,94</td>
  </tr>
  <tr>
    <td>*BARILLA COQUILLETT.</td>
    <td>2,00</td>
  </tr>
  <tr>
    <td>*OIGNON 1KG GAMME +</td>
    <td>2,99</td>
  </tr>
  <tr>
    <td>*PDT FRITE PUREE PO.</td>
    <td>2,89</td>
  </tr>
  <tr>
    <td>*TOMATE RONDE EN GR.</td>
    <td>1,17</td>
  </tr>
  <tr>
    <td>*FOURNEE DOREE BRIO.</td>
    <td>1,65</td>
  </tr>
  <tr>
    <td>*BANANE ANTILLES 5</td>
    <td>2,45</td>
  </tr>
  <tr>
    <td>*AUCHAN WRAPS X6 370G</td>
    <td>2*2,35</td>
    <td>4,70</td>
  </tr>
  <tr>
    <td>*NATURE VALLEY BARR.</td>
    <td>2,41</td>
  </tr>
  <tr>
    <td>*LONGUE CONSERVATIO.</td>
    <td>2,17</td>
  </tr>
  <tr>
    <td>*BANANE ANTILLES 3</td>
    <td>1,50</td>
  </tr>
  <tr>
    <td>*BLANC DE POIREAU 5.</td>
    <td>3,59</td>
  </tr>
  <tr>
    <td>*FLEURY JB SUP CSN</td>
    <td>2,91</td>
  </tr>
  <tr>
    <td>*FINDUS EPINARDS BR.</td>
    <td>2,99</td>
  </tr>
  <tr>
    <td>*FILET TRANCHE POUL.</td>
    <td>3,47</td>
  </tr>
  <tr>
    <td>*FLEURY JB SUP CSN</td>
    <td>2,91</td>
  </tr>
</table>

Articles avec Remise

<table>
  <tr>
    <td>*KLEENEX NOUV FAMIL.</td>
    <td>2*3,07</td>
    <td>4,30</td>
  </tr>
  <tr>
    <td>BOITE DE MOUCHOIR.</td>
    <td>-1,84</td>
  </tr>
</table>

TOTAL REMISES -1,84

Total 58,15 €

<table>
  <tr>
    <th>TVA%</th>
    <th>TVA</th>
    <th>Net</th>
    <th>Brut</th>
  </tr>
  <tr>
    <td>5,50</td>
    <td>2,82</td>
    <td>51,03</td>
    <td>53,85</td>
  </tr>
  <tr>
    <td>20,00</td>
    <td>0,72</td>
    <td>3,58</td>
    <td>4,30
"""
    json_output = extract_to_json(sample_ocr_content)
    print(json_output)

