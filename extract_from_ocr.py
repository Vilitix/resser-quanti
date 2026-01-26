from bs4 import BeautifulSoup
import json
import re


def is_caps_lock(text):
    """
    Checks if the text is primarily uppercase letters.
    """
    # Remove characters that are not letters to check if the letters are all uppercase
    # We also want to ensure there is at least one letter to avoid keeping "1,67" if considered.
    letters = re.sub(r'[^a-zA-Z]', '', text)
    if not letters:
        return False
    return letters.isupper()

def extract_caps_rows(ocr_content: str):
    """
    Parses HTML-like OCR content and extracts rows where the first cell is in CAPS LOCK.
    Returns a list of cleaned product names.
    """
    soup = BeautifulSoup(ocr_content, 'html.parser')
    rows = []
    
    for tr in soup.find_all('tr'):
        cells = tr.find_all('td')
        if not cells:
            continue        
        first_cell_text = cells[0].get_text(strip=True)
        
        if is_caps_lock(first_cell_text):
            row_data = cells[0].get_text(strip=True)
            # Because name in certain tickets start and end with technical characters
            row_data = re.sub(r'^\*', '', row_data)
            row_data = re.sub(r'\.$', '', row_data)
            rows.append(row_data)
            
    return rows

def extract_to_json(ocr_content: str) -> str:
    """
    Complete processing from OCR string to JSON string.
    Includes retail chain detection and item list.
    """
    items = extract_caps_rows(ocr_content)
    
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

