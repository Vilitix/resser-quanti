# part a the pipeline that use the LLM to extract items from the cleaned OCR text and normalize them (quantity, category, bulk or not) with a single prompt 
#using line IDs to preserve the raw line for better accuracy and to avoid hallucinations. 
#It also detects the retail chain from the text for better matching in the future.
try:
    from llama_cpp import Llama
except (ImportError, RuntimeError, OSError) as e:
    print(f"Warning: Could not import llama_cpp. LLM features will be disabled. Error: {e}")
    Llama = None
import sys
import re
import json
import os
import time
from typing import List, Optional, Dict, Any
from abbreviations import ABBREVIATIONS
from receipt_item import ReceiptItem  # noqa: F401 – re-exported for back-compat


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
                verbose=False,
                flash_attn=True, # kwarg if supported
                flash_attn_type=1 # 1 = LLAMA_FLASH_ATTN_TYPE_ENABLED
            )
        except Exception as e:
            print(f"Error loading LLM model: {e}")
            raise e
    return _llm_instance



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


def enhance_text_with_hints(text):
    """
    Scans the text, finds abbreviations, and appends them to the end of each line.
    Also adds a [Line ID] at the start of each line for reliable extraction.
    """
    lines = text.split('\n')
    enhanced_lines = []
    
    for i, line in enumerate(lines):
        if not line.strip():
            continue
            
        hints = find_abbreviation_hints(line)
        # Add [Line ID] for the LLM to reference
        base = f"[{i}] {line}"
        if hints:
            enhanced_lines.append(f"{base}  {{Suggestions: {hints}}}")
        else:
            enhanced_lines.append(base)
            
    return "\n".join(enhanced_lines), lines


def extract_and_normalize_items(llm, enhanced_text, original_lines):
    """
    Single Combined Prompt: Extract items and normalize them using IDs to preserve raw_line.
    Identifies bulk products (vrac).
    """
    system_prompt = """
Tu es un expert en extraction de produits de tickets de caisse.
Je te donne un ticket où chaque ligne commence par un ID entre crochets, ex: [12].

TA TACHE :
1. Identifie TOUS les articles achetés, même si le nom est en majuscules ou contient des points de suspension.
2. Pour chaque article, génère une ligne : ID | NOM_NORMALISE | QUANTITE | EST_VRAC | CATEGORIE

Règles pour EST_VRAC :
- Reponds par "OUI" UNIQUEMENT si le produit est SANS MARQUE (vendu au poids ou à la pièce) ET appartient à l'une de ces catégories spécifiques : Fruits, Légumes (ex: "Bananes", "Oignons", "Tomates").
- Reponds par "NON" dans tous les autres cas (produits de marques, produits industriels,poulet, produits laitiers, traiteur, épicerie,viande, poisson etc.), même s'ils n'ont pas de marque évidente.

Règles pour NOM_NORMALISE :
- Ignore les prix à la fin de la ligne (ex: 1,23 ou 3.03).
- Ignore les lignes qui ne sont pas des produits (ex: adresse du magasin, ville, nom de l'enseigne, "Début Selfscan").
- Résous les abréviations en utilisant les suggestions entre accolades {..}.
- Garde le poids (ex: 1kg, 200g) s'il est présent.
- Donne un nom clair en français (sans modifier la marque si elle est présente en entier).

Règles pour CATEGORIE :
- Tu DOIS choisir la catégorie STRICTEMENT parmi cette liste exacte (en français) :
  ["boissons", "produits-laitiers", "viandes", "charcuteries", "volailles", "poissons", "plats-prepares", "snacks-sucres", "snacks-sales", "biscuits-et-gateaux", "desserts", "fromages", "fruits", "legumes", "cereales-et-derives", "condiments", "sauces", "pains", "epicerie", "surgeles", "pates-a-tartiner", "confiseries"]
- Ne traduis pas ces mots et n'en invente pas d'autres.
- Si le produit ne correspond clairement à aucun de ces mots, réponds "None".

Exemple de sortie :
12 | Sucre blanc 1kg | 1 | NON | epicerie
15 | Sauce Pesto Barilla | 2 | NON | sauces
18 | Banane Antilles 5 | 1 | OUI | fruits
19 | Oignon 1kg | 1 | OUI | legumes
20 | Filet de Poulet | 1 | OUI | volailles
21 | Baguette tradition | 1 | OUI | pains
22 | Yaourt nature | 4 | NON | produits-laitiers
"""

    try:
        t_start = time.time()
        response = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": enhanced_text}
            ],
            temperature=0.1,
            max_tokens=None,
            stream=False
        )
        duration = time.time() - t_start
        print(f"LLM Extraction Timing: {duration:.2f}s", flush=True)
        content = response['choices'][0]['message']['content']
        
        items = []
        lines = content.strip().split('\n')
        for line in lines:
            if '|' not in line: continue
            
            parts = [p.strip() for p in line.split('|')]
            if len(parts) < 2: continue

            # Extract ID from the first part (could be "12" or "[12]")
            try:
                line_id_match = re.search(r'(\d+)', parts[0])
                if not line_id_match: continue
                line_idx = int(line_id_match.group(1))
                
                # Retrieve literal raw line from our cache
                if 0 <= line_idx < len(original_lines):
                    raw_line = original_lines[line_idx].strip()
                else:
                    raw_line = parts[0] # Fallback
            except ValueError:
                continue

            norm_name = parts[1]
            
            # Parse Quantity
            quantity = 1
            if len(parts) >= 3:
                try:
                    qty_str = parts[2].lower().replace('x', '').strip()
                    quantity = int(float(qty_str)) if qty_str and qty_str != "none" else 1
                except:
                    quantity = 1
            
            # Parse IS_BULK
            is_bulk = False
            if len(parts) >= 4:
                is_bulk = "OUI" in parts[3].upper()

            # Parse Category
            category = None
            if len(parts) >= 5:
                cat_str = parts[4].strip()
                if cat_str.lower() not in ["none", "null", ""]:
                    category = cat_str

            items.append(ReceiptItem(
                raw_line=raw_line,
                normalized_name=norm_name,
                brand=None,
                quantity=quantity,
                is_bulk=is_bulk,
                category=category
            ))
            
        return {"items": items}

    except Exception as e:
        print(f"Error in extraction: {e}")
        return {"items": []}


# Known retail chains — extend this list as new stores are supported.
KNOWN_CHAINS = [
    "auchan", "leclerc", "carrefour", "lidl", "intermarche",
    "superu", "biocoop", "monoprix", "match",
]


def extract_info_from_ticket(ticket_text):
    """
    Main pipeline function to be used by the server.
    """
    llm = get_llm()
    if not llm:
        return {"items": []}

    # Cleaning is handled upstream by the clean_ocr node (cleanocr.clean_ocr_text).
    ocr_text = ticket_text

    # Preparation: Line IDs + Abbreviations hints
    enhanced_text, original_lines = enhance_text_with_hints(ocr_text)

    # Detect retail chain (heuristic keyword search)
    chain = "unknown"
    ocr_lower = ocr_text.lower()
    for c in KNOWN_CHAINS:
        if c in ocr_lower:
            chain = c
            break

    # Extraction via Line ID
    final_data = extract_and_normalize_items(llm, enhanced_text, original_lines)

    if isinstance(final_data, dict):
        final_data["chain"] = chain
        return final_data

    return {"chain": chain, "items": []}

def main():
    # Only for testing via CLI
    ticket = """
    ------------------------------
telephone: 03.63.36.74.54  
www.auchan.fr

Vous avez été accueilli par CLAIRE  
Le 14 décembre 2025 à 10:52:33

Caisse : 008  
Ticket : 76832  
Hôte(sse) : 513

---

AUCHAN SUCRE BLANC .. 1,67  
*VERGERS ASTERIX PO.. 5,38  
*QUAKER CRUESLI CHO.. 2,93  
*SUZIWAN SAUCE SOJA.. 2,13  
*BARILLA SAUCE PEST.. 1,94  
*BARILLA COQUILLETT.. 2,00  
*OIGNON 1KG GAMME + 2,99  
*PDT FRITE PURÉE PO.. 2,89  
*TOMATE RONDE EN GR.. 1,17  
*FOURNÉE DORÉE BRIO.. 1,65  
*BANANE ANTILLES 5 .. 2,45  
*AUCHAN WRAPS X6 370G 2*2,35 4,70  
*NATURE VALLEY BARR.. 2,41  
*LONGUE CONSERVATIO.. 2,17  
*BANANE ANTILLES 3 .. 1,50  
*BLANC DE POIREAU 5.. 3,59  
*FLEURY JB SUP CSN .. 2,91  
*FINDUS EPINARDS BR.. 2,99  
*FILET TRANCHE POUL.. 3,47  
*FLEURY JB SUP CSN .. 2,91

---

Articles avec Remise  
*KLEENEX NOUV FAMIL.. 2*3,07 4,30  
BOITE DE MOUCHOIR.. -1,84

TOTAL REMISES -1,84

Total 58,15 €

TVA% TVA Net Brut  
5,50 2,82 51,03 53,85  
20,00 0,72 3,58 4,30  
Brut 3,54 54,61 58,15

Montant total des remises 1,84

Reçu BON DE REDUCTION
------------------------------

--- End Test ---
    """
    data = extract_info_from_ticket(ticket)
    # Convert objects to dict for JSON serialization
    serializable_data = {
        "chain": data.get("chain"),
        "items": [item.to_dict() for item in data.get("items", [])]
    }
    print(json.dumps(serializable_data, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()