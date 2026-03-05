import cleanocr
import re

# Sample OCR text simulating a real receipt
sample_receipt = """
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

print("--- TEXTE ORIGINAL ---")
print(sample_receipt)
print("\n" + "="*30 + "\n")

# Run the cleaning function
cleaned = cleanocr.clean_ocr_text(sample_receipt)

print("--- TEXTE NETTOYÉ ---")
print(cleaned)

# Verification steps
print("\n" + "="*30 + "\n")
print("VERIFICATION DU NETTOYAGE:")

should_remove = ["TOTAL", "TVA", "Ticket", "Caisse", "www.auchan.fr", "REMISE"]
should_keep = ["VERGERS ASTERIX", "QUAKER CRUESLI", "SUZIWAN SAUCE SOJA"]

all_passed = True
for word in should_remove:
    # Check case-insensitive for removed words as cleanocr might leave some if casing differs and regex isn't robust enough, 
    # but our regexes use re.IGNORECASE.
    # We'll check if the word exists significantly in the output.
    if re.search(r'\b' + re.escape(word) + r'\b', cleaned, re.IGNORECASE):
        print(f"[ECHEC] '{word}' aurait dû être supprimé.")
        all_passed = False
    else:
        print(f"[OK] '{word}' a bien été supprimé.")

for word in should_keep:
    if word not in cleaned:
        print(f"[ECHEC] '{word}' aurait dû être conservé.")
        all_passed = False
    else:
        print(f"[OK] '{word}' est bien présent.")

if all_passed:
    print("\nSUCCÈS: Le script de nettoyage fonctionne comme prévu !")
else:
    print("\nECHEC: Certains éléments n'ont pas été traités correctement.")
