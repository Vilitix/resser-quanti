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
from dataclasses import dataclass, asdict
from typing import List, Optional, Dict, Any
from abbreviations import ABBREVIATIONS

# --- Configuration Parameters (Override via ENV for Docker) ---
MODEL_PATH = os.getenv("LLM_MODEL_PATH", "/home/arthur/models/Ministral-3-8B-Instruct-2512-Q4_K_M.gguf")
CONTEXT_WINDOW = int(os.getenv("LLM_CONTEXT_WINDOW", "10000"))
TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.9"))
N_GPU_LAYERS = int(os.getenv("LLM_N_GPU_LAYERS", "-1"))  # -1 to offload all layers to GPU
# --------------------------------

@dataclass
class ReceiptItem:
    raw_line: str
    normalized_name: str
    brand: Optional[str] = None
    quantity: int = 1
    
    # Enrichment fields
    barcode: Optional[str] = None
    db_name: Optional[str] = None
    source: Optional[str] = None  # "mapping" or "fuzzy"
    plastic_info: Optional[Dict[str, Any]] = None

    def to_dict(self):
        return asdict(self)

    def to_frontend_dict(self):
        """Returns the shape expected by the React frontend (ReceiptDetails.jsx)."""
        return {
            "raw_line": self.raw_line,
            "ocr_name": self.normalized_name,
            "brand": self.brand,
            "quantity": self.quantity,
            "code": self.barcode,
            "db_name": self.db_name,
            "plastic_info": self.plastic_info,
            "source": self.source or ("mapping" if self.barcode else "fuzzy")
        }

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


def enhance_text_with_hints(text):
    """
    Scans the text, finds abbreviations, and appends them to the end of each line
    so the LLM has them as context in a single prompt.
    """
    lines = text.split('\n')
    enhanced_lines = []
    
    for line in lines:
        if not line.strip():
            continue
            
        hints = find_abbreviation_hints(line)
        if hints:
            # Append hints in a structured way that the LLM can parse
            enhanced_lines.append(f"{line}  {{Suggestions: {hints}}}")
        else:
            enhanced_lines.append(line)
            
    return "\n".join(enhanced_lines)


def extract_and_normalize_items(llm, enhanced_text):
    """
    Single Combined Prompt: Extract items and normalize them using the embedded hints.
    Output is compact text (pipe-separated) to save tokens, then parsed into JSON.
    """
    system_prompt = """
Tu es un expert en extraction et normalisation de tickets de caisse.
Je vais te fournir le texte brut d'un ticket.
Certaines lignes contiennent des "Suggestions" (ex: {Suggestions: PDT -> Pomme de Terre}) à la fin. CE NE SONT PAS DES ARTICLES, MAIS DES AIDES POUR TOI.

TA TACHE :
1. Identifie TOUTES les lignes correspondant à des achats de produits.
   - INCLUS les articles listés dans les sections "Articles avec Remice", "Promotions" ou similaires.
   - Ignore les dates, les totaux globaux (Total, TVA), les paiements et les vendeurs.
2. Pour chaque produit, génère UNE SEULE ligne de sortie avec les informations suivantes séparées par des pipes '|' :
   RAW_LINE | NORMALIZED_NAME | BRAND | QUANTITY

   - RAW_LINE : Le texte original de la ligne (sans les suggestions).
   - NORMALIZED_NAME : Le nom du produit normalisé avec les abréviations résolues (laisse le poids/quantité).
     * UTILISE les suggestions pour résoudre les abréviations.
     * Supprime la marque du nom.
   - BRAND : La marque du produit (ou 'None' si inconnue).
   - QUANTITY : La quantité (nombre int, défaut 1).

Exemple de sortie :
AUCHAN SUCRE BLANC .. 1,67 | Sucre blanc | Auchan | 1
*BARILLA COQUILLETT.. | Coquillettes | Barilla | 1
*KLEENEX NOUV FAMIL.. | Mouchoirs | Kleenex | 2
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
        print(f"LLM Extraction & Normalization Timing: {duration:.2f}s", flush=True)
        content = response['choices'][0]['message']['content']
        
        items = []
        lines = content.strip().split('\n')
        for line in lines:
            line = line.strip()
            if not line or '|' not in line:
                continue
            
            parts = [p.strip() for p in line.split('|')]
            
            # Ensure we have enough parts, fill with safe defaults if truncated
            while len(parts) < 4:
                parts.append("None")
            
            raw_line = parts[0]
            norm_name = parts[1]
            brand = parts[2] if parts[2].lower() not in ["none", "null", ""] else None
            
            # Parse Quantity
            try:
                qty_str = parts[3].lower().replace('x', '').strip()
                quantity = int(float(qty_str)) if qty_str and qty_str != "none" else 1
            except ValueError:
                quantity = 1
                
            items.append(ReceiptItem(
                raw_line=raw_line,
                normalized_name=norm_name,
                brand=brand,
                quantity=quantity
            ))
            
        return {"items": items}

    except Exception as e:
        print(f"Error in extract_and_normalize_items: {e}")
        return {"items": []}


def extract_info_from_ticket(ticket_text):
    """
    Main pipeline function to be used by the server.
    """
    llm = get_llm()
    
    # 1. Cleaning
    cleaned_text = clean_ocr_text(ticket_text)
    
    # 2. Add Hints (Pre-computation)
    enhanced_text = enhance_text_with_hints(cleaned_text)
    
    # 3. Detect retail chain (heuristic)
    chain = "unknown"
    ocr_lower = ticket_text.lower()
    known_chains = ["auchan", "leclerc", "carrefour", "lidl", "intermarche", "superu", "biocoop", "monoprix", "match"]
    for c in known_chains:
        if c in ocr_lower:
            chain = c
            break

    # 4. Single Pass Extraction & Normalization
    final_data = extract_and_normalize_items(llm, enhanced_text)
    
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
    print(json.dumps(data, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()