import re

def clean_ocr_text(ocr_text: str) -> str:
    """
    Cleans OCR text to accelerate LLM process by removing noise lines:
    - Lines with no space (noise or single codes).
    - Lines with at least two non-number words that are at least 50% lowercase (sentences).
    - Lines containing the word 'merci'.
    - Removes HTML-style tags <...>.
    """
    if not ocr_text: 
        return ""
    
    # 0. Delete all shortest pairs of '<' and '>' and what is in it
    ocr_text = re.sub(r'<.*?>', '', ocr_text)
    
    cleaned_lines = []
    lines = ocr_text.split('\n')
    
    for line in lines:
        line_stripped = line.strip()
        if not line_stripped:
            continue
            
        # 1. Take out lines with no space that are not only line skips
        if ' ' not in line_stripped and line_stripped != "\n":
            continue
            
        # 2. Take out lines with 'merci'
        if 'merci' in line_stripped.lower():
            continue
        if 'montant' in line_stripped.lower():
            continue
        if 'conserver' in line_stripped.lower():
            continue
        if 'ticket' in line_stripped.lower():
            continue
        if 'total' in line_stripped.lower():
            continue
            
        # 3. Take out lines with at least two words (not number) with at least half lowercase
        # (This typically removes sentences/paragraphs that aren't product names)
        words = line_stripped.split()
        non_number_words = [w for w in words if not re.match(r'^[0-9.,€$xX*%-]+$', w)]
        
        if len(non_number_words) >= 2:
            alpha_chars = [c for c in line_stripped if c.isalpha()]
            lower_chars = [c for c in alpha_chars if c.islower()]
            if len(alpha_chars) > 0 and (len(lower_chars) >= (len(alpha_chars) / 2)):
                continue
                
        cleaned_lines.append(line_stripped)
        
    return "\n".join(cleaned_lines)

if __name__ == "__main__":
    test_text = """
     VANDOEUVRE

03.03.50.80.00

Caisse 017-0108 23 janvier 2026 11:15

23/01/26 0 0HTS 04L00

9900312542602300HTS04L00

>> EPICERIE SALE

PUGET, HUILE OLIVE, 75CL 9.73

C.GRAIN, RIZ ROND RISOTTO,500G

3 X 1.42€ 4.26

N.JARDIN, LENTILLES CORAIL,500G 1.72

N.JARDIN, LENTILLES VERTES, 1KG 2.76

BARILLA, ORECHIETTE,500G 1.69

COLLEZIONE, TROFIE,500G 1.55

>> EPICERIE SUCREE

NESTLE, LE CHOCOLAT,500G 4.55

T.D'OR, CHOC.DESS.PATIS.,200G 0.69

2 X 1.79€ 3.58

E.D'OR, PAIN SPE SAND.7C,550G 1.19

T.D'OR, CHOCO.PATISS.LT,170G 2 X 1.99€ 3.98

TEVA, SUCR.PDRE BEC VE,1KG 1.52

GRAINTE, PINT.CER.CHOC.LT,550G 2.58

COUNTRY CRISP, 3 BAIES,550G 3.80

>> CREMERIE LS

PETITE FRANCE, CF FL.30%,50CL 2.79

CROISES PARM.RAPE,RAVIL,100G

2 X 1.50€ 3.00

DELILIGHT FR.BLC NAT., 1KG 1.79

10 OEUV FRATS MOYEN BIO/VILLAGE 3.41

>> SAURISSERIE

CABILLAUD OLIVE BASILIC SACHET 2.30

>> FRUITS/LEGUMES

* PATATE DOUCE 3.57

* BANANE 1.77

* CAROTTE 1.12

* POMME PINK LADY 4.19

* MACHE FLORETTE 125G 1.84

* OIGNON JAUNE AGRI CONDIMENTS FI 3.99

* OIGNON JAUNE AGRI CONDIMENTS FI 3.99

>> CHARCUTERIE LS

HERTA LARDONS FUMES S/NIT.150G 1.83

NRT SAUCINDRES MONTBELIARD 500G 5.99

>> TRAITEUR LS

T.BLANC PATE FEUILLETE 230G 0.74

>> VOLAILLE/GIBIER

ETILOTE DOULET CERTETTE 3NE V? 4.86

BO. OPTIC  
OUVERTURE DANS VOTRE GALERIE  
LECLERC VANDOEUVRE  

Nouveau magasin BO.OPTIC: profitez  
d'offres exclusives jusqu'au 31/03/26  

-100€ sur équipement unifocaux  
-200€ sur équipement progressifs  
Verres Essilor, Mégaoptic, Novacel  
Fabrication française certifiée  

---

BONS DE REDUCTION  

CABILLAUD OLIVE BASILIC SACHET  0.78  

---

Grâce à votre Carte,  
vous cumulez des Tickets E.Leclerc  

Détail des avantages obtenus :  
Catégorie FRUITS ET LEGUMES  1.86 euros  

Vous venez d'obtenir : 1.86 €  
CUMUL DISPONIBLE AU 24/01/26 : 8.70 €  

Ce solde disponible est à valoir sur  
vos prochains achats dans tous les  
magasins E.LECLERC participant à  
l'opération et sur présentation de  
votre carte E.LECLERC. Modalités, durée  
de validité à l'accueil.  

Depuis le début de l'année,  
vous avez obtenu 5.49 €  

---

FILETS POULET CERTIFIE JNE X2  4.86  
Total 35 articles  90.78  
Bon immediat  0.78  
Reste à payer  90.00  
CB  90.00  

Solde précédent : 55 POINTS  
Vous venez d'obtenir : 30 POINTS  
Solde actuel : 85 POINTS  

MERCI DE VOTRE  
VISITE.A BIENTOT  

VANDOEUVRE  
03.83.50.80.00  

CARTE BANCAIRE  
SANS CONTACT  
BANQUE POPULAIRE ALSACE L  
ORRAINE CHAMPAGNE  
A0000000031010  
Visa Debit  
le 23/01/26 a 11:17:28  
VANDIS HYPER  

54 VANDOEUVRE L  
5421097  50760857800021  
14707  
XXXXXXXXXXXX4860  
324F70CE1DBFE304  
017  001  000627  
C  @  

MONTANT = 90,00 EUR  
DEBIT  

TICKET CLIENT  
A CONSERVER  
MERCI ET A BIENTOT
    """
    print("--- Original ---")
    print(test_text)
    print("--- Cleaned ---")
    print(clean_ocr_text(test_text))