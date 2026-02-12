try:
    from llama_cpp import Llama
except (ImportError, RuntimeError, OSError) as e:
    print(f"Warning: Could not import llama_cpp. LLM features will be disabled. Error: {e}")
    Llama = None
import sys
import re
import json
import os
from abbreviations import ABBREVIATIONS

# --- Configuration Parameters (Override via ENV for Docker) ---
MODEL_PATH = os.getenv("LLM_MODEL_PATH", "/home/arthur/models/Ministral-3-8B-Instruct-2512-Q4_K_M.gguf")
CONTEXT_WINDOW = int(os.getenv("LLM_CONTEXT_WINDOW", "10000"))
TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.9"))
N_GPU_LAYERS = int(os.getenv("LLM_N_GPU_LAYERS", "-1"))  # -1 to offload all layers to GPU
# --------------------------------

# Singleton for LLM to avoid reloading in the server
_llm_instance = None

def get_llm():
    global _llm_instance
    if Llama is None:
        raise RuntimeError("Llama library is not available. Ensure llama-cpp-python is correctly installed and CUDA libraries are present if using a GPU build.")
        
    if _llm_instance is None:
        print(f"Loading LLM model from {MODEL_PATH}...")
        try:
            _llm_instance = Llama(
                model_path=MODEL_PATH,
                n_ctx=CONTEXT_WINDOW,
                n_gpu_layers=N_GPU_LAYERS,
                verbose=False
            )
        except Exception as e:
            print(f"Error loading LLM model: {e}")
            raise e
    return _llm_instance

def clean_ocr_text(text):
    """
    Cleans the OCR text by removing irrelevant lines (dates, phone numbers, totals)
    and normalizing spaces. This reduces token usage and noise for the LLM.
    """
    lines = text.split('\n')
    cleaned_lines = []
    
    # Simple heuristics to keep lines that look like product items or headers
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
    normalized_text = re.sub(r'[^\w\s\.]', ' ', text)
    words = normalized_text.split()
    
    found_abbrs = set()
    
    for word in words:
        # Check 1: Exact word (e.g. "P.D.T")
        if word in ABBREVIATIONS:
            expansion = ABBREVIATIONS[word]
            if isinstance(expansion, list):
                expansion = " / ".join(expansion)
            if word not in found_abbrs:
                hints.append(f"{word} -> {expansion}")
                found_abbrs.add(word)
                continue 

        # Check 2: Upper case cleaned (e.g. "po." -> "PO")
        clean_word = word.strip(".,;:").upper()
        if clean_word in ABBREVIATIONS:
            expansion = ABBREVIATIONS[clean_word]
            if isinstance(expansion, list):
                expansion = " / ".join(expansion)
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
            temperature=0.1, 
            max_tokens=None,
            stream=False
        )
        content = response['choices'][0]['message']['content']
        
        match = re.search(r'```json\n?(.*?)\n?```', content, re.DOTALL)
        if match:
            json_str = match.group(1)
        else:
            json_str = content
            
        data = json.loads(json_str)
        if isinstance(data, list):
            return data
        return data.get("raw_lines", []) if isinstance(data, dict) else []
        
    except Exception as e:
        print(f"Error in extract_raw_lines: {e}")
        return [l for l in cleaned_text.split('\n') if len(l) > 5]


def normalize_items_with_hints(llm, raw_lines):
    """
    Second Prompt: Normalize the extracted lines using hints from the dictionary.
    """
    if not raw_lines:
        return {"items": []}

    lines_with_context = []
    for line in raw_lines:
        hints = find_abbreviation_hints(line)
        if hints:
            lines_with_context.append(f"'{line}' (Suggestions: {hints})")
        else:
            lines_with_context.append(f"'{line}'")
            
    items_block = "\n".join(lines_with_context)
    system_prompt = """
Tu es un expert en normalisation de produits de supermarché.
Je vais te donner une liste de lignes extraites d'un ticket de caisse.
Certaines lignes ont des "Suggestions" pour les abréviations.

TA TACHE :
1. Pour chaque ligne listée ci-dessous, identifie le produit, la marque, la quantité et le prix.
2. NORMALISE le nom du produit ("normalized_name") :
   - Garde le nom originale sans ajouter d'information dont tu n'es pas sur.
   - UTILISE les suggestions fournies pour remplacer les abréviations si elles sont pertinentes pour le contexte, sinon ignore les suggestions et remplace les abréviations par un mot cohérent avec le contexte.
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

    user_prompt = f"Voici les lignes à traiter :\n{items_block}"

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
            
        data = json.loads(json_str)
        if isinstance(data, list):
            return {"items": data}
        return data if isinstance(data, dict) else {"items": []}
    except Exception as e:
        print(f"Error in normalize_items_with_hints: {e}")
        return {"items": []}


def extract_info_from_ticket(ticket_text):
    """
    Main pipeline function to be used by the server.
    """
    llm = get_llm()
    
    # 1. Cleaning
    cleaned_text = clean_ocr_text(ticket_text)
    
    # 2. Detect retail chain (heuristic)
    chain = "unknown"
    ocr_lower = ticket_text.lower()
    known_chains = ["auchan", "leclerc", "carrefour", "lidl", "intermarche", "superu", "biocoop", "monoprix", "match"]
    for c in known_chains:
        if c in ocr_lower:
            chain = c
            break

    # 3. Step 1: Extract Raw Lines
    raw_lines = extract_raw_lines(llm, cleaned_text)
    if not raw_lines:
        return {"chain": chain, "items": []}
        
    # 4. Step 2: Normalize with Dictionary Hints
    final_data = normalize_items_with_hints(llm, raw_lines)
    if isinstance(final_data, dict):
        final_data["chain"] = chain
        return final_data
    
    return {"chain": chain, "items": []}

def main():
    # Only for testing via CLI
    ticket = "Example ticket text..."
    data = extract_info_from_ticket(ticket)
    print(json.dumps(data, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()