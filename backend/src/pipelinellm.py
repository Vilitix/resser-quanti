from llama_cpp import Llama
import sys
import re
import json
from abbreviations import ABBREVIATIONS

# --- Configuration Parameters ---
MODEL_PATH = "/home/arthur/models/Ministral-3-8B-Instruct-2512-Q4_K_M.gguf"
CONTEXT_WINDOW = 10000
TEMPERATURE = 0.9
N_GPU_LAYERS = -1  # -1 to offload all layers to GPU
# --------------------------------


def clean_ocr_text(text):
    """
    Cleans the OCR text by removing irrelevant lines (dates, phone numbers, totals)
    and normalizing spaces. This reduces token usage and noise for the LLM.
    """
    lines = text.split('\n')
    cleaned_lines = []
    
    # Simple heuristics to keep lines that look like product items or headers
    # We keep lines that start with * or have a price format, or contain heavy text
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        # Skip common non-product lines
        if re.match(r'^(Telephone|Tel|Fax|www|http|Siret|RCS|TVA|Total|Net|Brut|Espece|Carte|Rendu|Le \d{2}/\d{2})', line, re.IGNORECASE):
            continue
            
        cleaned_lines.append(line)
        
    return "\n".join(cleaned_lines)


def find_abbreviation_hints(text):
    """
    Scans the text for words present in the ABBREVIATIONS dictionary.
    Returns a string of hints found.
    """
    hints = []
    # Tokenize broadly to catch words
    # We replace common punctuation with space to isolate words
    normalized_text = re.sub(r'[^\w\s\.]', ' ', text)
    words = normalized_text.split()
    
    found_abbrs = set()
    
    for word in words:
        # Check 1: Exact word (e.g. "P.D.T")
        if word in ABBREVIATIONS:
            expansion = ABBREVIATIONS[word]
            if word not in found_abbrs:
                hints.append(f"{word} -> {expansion}")
                found_abbrs.add(word)
                continue # Skip check 2 if found

        # Check 2: Upper case cleaned (e.g. "po." -> "PO")
        clean_word = word.strip(".,;:").upper()
        if clean_word in ABBREVIATIONS:
            expansion = ABBREVIATIONS[clean_word]
            if clean_word not in found_abbrs:
                hints.append(f"{clean_word} -> {expansion}")
                found_abbrs.add(clean_word)
                
    return ", ".join(hints) if hints else None


def extract_raw_lines(llm, cleaned_text):
    """
    First Prompt: Extract the list of product lines from the text purely.
    """
    system_prompt = """
ANALYSE ce ticket de caisse et EXTRAIS la liste des lignes correspondant à des articles achetés.
NE MODIFIE PAS le texte. Recopie exactement le libellé brut de chaque article.
IGNORE les totaux, dates, paiements, vendeurs, etc.

OUTPUT doit être un objet JSON simple avec une liste de chaînes de caractères :
{
  "raw_lines": [
    "LIBELLE ARTICLE 1",
    "LIBELLE ARTICLE 2"
  ]
}
"""
    try:
        response = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": cleaned_text}
            ],
            temperature=0.1, # Low temp for extraction
            max_tokens=None,
            stream=False
        )
        content = response['choices'][0]['message']['content']
        
        # Extract JSON
        match = re.search(r'```json\n?(.*?)\n?```', content, re.DOTALL)
        if match:
            json_str = match.group(1)
        else:
            json_str = content
            
        data = json.loads(json_str)
        return data.get("raw_lines", [])
        
    except Exception as e:
        print(f"Error in extract_raw_lines: {e}")
        # Fallback: Split by newlines if LLM fails (dangerous but better than crash)
        return [l for l in cleaned_text.split('\n') if len(l) > 5]


def normalize_items_with_hints(llm, raw_lines):
    """
    Second Prompt: Normalize the extracted lines using hints from the dictionary.
    """
    if not raw_lines:
        return {"items": []}

    # Pre-process lines to generate hints
    lines_with_context = []
    for line in raw_lines:
        hints = find_abbreviation_hints(line)
        if hints:
            lines_with_context.append(f"- LIGNE: '{line}' (Suggestions: {hints})")
        else:
            lines_with_context.append(f"- LIGNE: '{line}'")
            
    items_block = "\n".join(lines_with_context)
    
    system_prompt = """
Tu es un expert en normalisation de produits de supermarché.
Je vais te donner une liste de lignes extraites d'un ticket de caisse.
Certaines lignes ont des "Suggestions" pour les abréviations.

TA TACHE :
1. Pour chaque ligne listée ci-dessous, identifie le produit, la marque, la quantité et le prix.
2. NORMALISE le nom du produit ("normalized_name") :
   - Garde le nom originale sans ajouter d'information dont tu n'es pas sur.
   - UTILISE les suggestions fournies pour les abréviations si elles sont pertinentes pour le contexte.
   - Si plusieurs suggestions ou ambiguïté, CHOISIS la plus logique pour un produit alimentaire dans le contexte.
   - Supprime la marque du nom normalisé.

FORMAT DE SORTIE (JSON uniquement) :
{
  "items": [
    {
      "raw_line": "texte original exact de la ligne fournie",
      "normalized_name": "nom normalisé (sans marque)",
      "brand": "marque détectée (ou null)",
      "quantity": 1,
      "unit_price": 0.00
    }
  ]
}
"""

    user_prompt = f"""
Voici les lignes à traiter :
{items_block}
"""

    try:
        response = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=TEMPERATURE,
            max_tokens=None,
            stream=False
        )
        content = response['choices'][0]['message']['content']
        
        match = re.search(r'```json\n?(.*?)\n?```', content, re.DOTALL)
        if match:
            json_str = match.group(1)
        else:
            json_str = content
            
        return json.loads(json_str)
        
    except Exception as e:
        print(f"Error in normalize_items_with_hints: {e}")
        # print("Content was:", content) # Debug
        return None


def extract_info_from_ticket(llm, ticket_text):
    """
    Main pipeline function.
    """
    # 1. Cleaning
    cleaned_text = clean_ocr_text(ticket_text)
    
    # 2. Step 1: Extract Raw Lines
    print("--- Step 1: Extracting separate lines ---")
    raw_lines = extract_raw_lines(llm, cleaned_text)
    if not raw_lines:
        print("No lines extracted.")
        return None
        
    print(f"Extracted {len(raw_lines)} lines.")
    # for l in raw_lines:
    #     print(f" - {l}")
        
    # 3. Step 2: Normalize with Dictionary Hints
    print("\n--- Step 2: Normalizing with Hints ---")
    final_data = normalize_items_with_hints(llm, raw_lines)
    
    return final_data


def main():
    print(f"Loading model from {MODEL_PATH}...")
    try:
        llm = Llama(
            model_path=MODEL_PATH,
            n_ctx=CONTEXT_WINDOW,
            n_gpu_layers=N_GPU_LAYERS,
            verbose=False
        )
    except Exception as e:
        print(f"Error loading model: {e}")
        sys.exit(1)

    ticket = """
Telephone: 03.83.38.74.54  
www.auchan.fr

Vous avez été accueilli par CLAIRE  
Le 14 décembre 2025 à 10:52:33

Caisse : 008  
Ticket : 76832  
Hôte(sse) : 513


  
    AUCHAN SUCRE BLANC
    1,67
  
  
    *VERGERS ASTERIX PO.
    5,38
  
  
    *QUAKER CRUESLI CHO.
    2,93
  
  
    *SUZIWAN SAUCE SOJA.
    2,13
  
  
    *BARILLA SAUCE PEST.
    1,94
  
  
    *BARILLA COQUILLETT.
    2,00
  
  
    *OIGNON 1KG GAMME +
    2,99
  
  
    *PDT FRITE PUREE PO.
    2,89
  
  
    *TOMATE RONDE EN GR.
    1,17
  
  
    *FOURNEE DOREE BRIO.
    1,65
  
  
    *BANANE ANTILLES 5
    2,45
  
  
    *AUCHAN WRAPS X6 370G
    2*2,35
    4,70
  
  
    *NATURE VALLEY BARR.
    2,41
  
  
    *LONGUE CONSERVATIO.
    2,17
  
  
    *BANANE ANTILLES 3
    1,50
  
  
    *BLANC DE POIREAU 5.
    3,59
  
  
    *FLEURY JB SUP CSN
    2,91
  
  
    *FINDUS EPINARDS BR.
    2,99
  
  
    *FILET TRANCHE POUL.
    3,47
  
  
    *FLEURY JB SUP CSN
    2,91
  
 

Articles avec Remise


  
    *KLEENEX NOUV FAMIL.
    2*3,07
    4,30
  
  
    BOITE DE MOUCHOIR.
    -1,84
  
 
TOTAL REMISES -1,84

Total 58,15 €


  
    TVA%
    TVA
    Net
    Brut
  
  
    5,50
    2,82
    51,03
    53,85
  
  
    20,00
    0,72
    3,58
    4,30
"""
    
    data = extract_info_from_ticket(llm, ticket)
    
    if data:
        print("\n--- Extracted Data (JSON) ---")
        print(json.dumps(data, indent=2, ensure_ascii=False))
        
        print("\n--- Normalized Names ---")
        if "items" in data:
            for item in data["items"]:
                print(f"{item.get('raw_line', '???')} -> {item.get('normalized_name', 'Unknown')}")
        else:
            print("No 'items' key in JSON")

if __name__ == "__main__":
    main()