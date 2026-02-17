import json
from fuzzy_searchv2 import fuzzy_search_from_llm

data = {
  "items": [
    {
      "raw_line": "AUCHAN SUCRE BLANC .. 1,67",
      "normalized_name": "Sucre blanc",
      "brand": "Auchan",
      "quantity": 1
    },
    {
      "raw_line": "*VERGERS ASTERIX PO.. 5,38",
      "normalized_name": "Pomme/Potage",
      "brand": "Vergers Asterix",
      "quantity": 1
    },
    {
      "raw_line": "*QUAKER CRUESLI CHO.. 2,93",
      "normalized_name": "Crunchy Crunch Chocolat",
      "brand": "Quaker",
      "quantity": 1
    },
    {
      "raw_line": "*SUZIWAN SAUCE SOJA.. 2,13",
      "normalized_name": "Sauce soja",
      "brand": "Suziwan",
      "quantity": 1
    },
    {
      "raw_line": "*BARILLA SAUCE PEST.. 1,94",
      "normalized_name": "Sauce pesto",
      "brand": "Barilla",
      "quantity": 1
    },
    {
      "raw_line": "*BARILLA COQUILLETT.. 2,00",
      "normalized_name": "Coquillettes",
      "brand": "Barilla",
      "quantity": 1
    },
    {
      "raw_line": "*OIGNON 1KG GAMME + 2,99",
      "normalized_name": "Oignon 1 kg",
      "brand": "Auchan",
      "quantity": 1
    },
    {
      "raw_line": "*PDT FRITE PURÉE PO.. 2,89",
      "normalized_name": "Pomme de Terre frites/purée",
      "brand": "Auchan",
      "quantity": 1
    },
    {
      "raw_line": "*TOMATE RONDE EN GR.. 1,17",
      "normalized_name": "Tomate ronde en grappe",
      "brand": "Auchan",
      "quantity": 1
    },
    {
      "raw_line": "*FOURNÉE DORÉE BRIO.. 1,65",
      "normalized_name": "Brioche dorée",
      "brand": "Fournée Dorée",
      "quantity": 1
    },
    {
      "raw_line": "*BANANE ANTILLES 5 .. 2,45",
      "normalized_name": "Banane Antilles",
      "brand": "Auchan",
      "quantity": 5
    },
    {
      "raw_line": "*AUCHAN WRAPS X6 370G 2*2,35 4,70",
      "normalized_name": "Wraps 370g",
      "brand": "Auchan",
      "quantity": 2
    },
    {
      "raw_line": "*NATURE VALLEY BARR.. 2,41",
      "normalized_name": "Barre Nature Valley",
      "brand": "Nature Valley",
      "quantity": 1
    },
    {
      "raw_line": "*LONGUE CONSERVATIO.. 2,17",
      "normalized_name": "Conserves longues",
      "brand": "Auchan",
      "quantity": 1
    },
    {
      "raw_line": "*BANANE ANTILLES 3 .. 1,50",
      "normalized_name": "Banane Antilles",
      "brand": "Auchan",
      "quantity": 3
    },
    {
      "raw_line": "*BLANC DE POIREAU 5.. 3,59",
      "normalized_name": "Blanc de poireau",
      "brand": "Auchan",
      "quantity": 5
    },
    {
      "raw_line": "*FLEURY JB SUP CSN .. 2,91",
      "normalized_name": "Jambon supérieur",
      "brand": "Fleury Michon",
      "quantity": 1
    },
    {
      "raw_line": "*FINDUS EPINARDS BR.. 2,99",
      "normalized_name": "Épinards",
      "brand": "Findus",
      "quantity": 1
    },
    {
      "raw_line": "*FILET TRANCHE POUL.. 3,47",
      "normalized_name": "Filet de poulet tranché",
      "brand": "Auchan",
      "quantity": 1
    },
    {
      "raw_line": "*KLEENEX NOUV FAMIL.. 2*3,07 4,30",
      "normalized_name": "Mouchoirs",
      "brand": "Kleenex",
      "quantity": 2
    }
  ],
  "chain": "auchan"
}

data2= {
  "items": [
    {
      "raw_line": "ALPINA SAVOIE, CROZETS NAT, 400G",
      "normalized_name": "Crozets nature",
      "brand": "Alpina",
      "quantity": 2
    },
    {
      "raw_line": "BARILLA, FUSILLI, 500G",
      "normalized_name": "Fusilli",
      "brand": "Barilla",
      "quantity": 1
    },
    {
      "raw_line": "BARILLA, SCE PESTO ROSSO, 200G",
      "normalized_name": "Sauce pesto rouge",
      "brand": "Barilla",
      "quantity": 2
    },
    {
      "raw_line": "E.D'OR, PAIN SPE SAND.7C, 550G",
      "normalized_name": "Pain spécial sandwich",
      "brand": "E. D'Or",
      "quantity": 1
    },
    {
      "raw_line": "COUNTRY CRISP, 3 BAIES, 550G",
      "normalized_name": "Crisp aux 3 baies",
      "brand": "Country Crisp",
      "quantity": 1
    },
    {
      "raw_line": "BEURRE DOUX MONTFLEURI PLQ 250G",
      "normalized_name": "Beurre doux Montfleuri",
      "brand": "null",
      "quantity": 2
    },
    {
      "raw_line": "DELILIGHT FR.BLC NAT., 1KG",
      "normalized_name": "Fromage blanc nature",
      "brand": "Delilight",
      "quantity": 1
    },
    {
      "raw_line": "DEL., YRT PV NATURE, 4X125G",
      "normalized_name": "Yaourt nature",
      "brand": "Delilight",
      "quantity": 1
    },
    {
      "raw_line": "GU CHEESECAKE FRAISE 2X87G",
      "normalized_name": "Cheesecake fraise",
      "brand": "null",
      "quantity": 2
    },
    {
      "raw_line": "REBLOCHON SAVOIE FRUITIER AOP",
      "normalized_name": "Reblochon fruité AOP",
      "brand": "null",
      "quantity": 1
    },
    {
      "raw_line": "BAGUETTE SESAME",
      "normalized_name": "Baguette aux graines de sésame",
      "brand": "null",
      "quantity": 1
    },
    {
      "raw_line": "* BANANE",
      "normalized_name": "Banane",
      "brand": "null",
      "quantity": 1
    },
    {
      "raw_line": "LANNE",
      "normalized_name": "Lanne (poireau)",
      "brand": "null",
      "quantity": 1
    },
    {
      "raw_line": "* POIREAU",
      "normalized_name": "Poireau",
      "brand": "null",
      "quantity": 1
    },
    {
      "raw_line": "* POMME PINK LADY",
      "normalized_name": "Pomme Pink Lady",
      "brand": "null",
      "quantity": 1
    },
    {
      "raw_line": "* TOMATE GRAPPE",
      "normalized_name": "Tomate cerise",
      "brand": "null",
      "quantity": 1
    },
    {
      "raw_line": "* POMME DE TERRE GRENAILLE JAZZY",
      "normalized_name": "Pomme de terre grenaille Jazzy",
      "brand": "null",
      "quantity": 1
    },
    {
      "raw_line": "* PDT VAPEUR PDF 2KG",
      "normalized_name": "Pomme de terre vapeur",
      "brand": "null",
      "quantity": 1
    },
    {
      "raw_line": "* COURGE BUTTERNUT BIO VILLAGE",
      "normalized_name": "Courge butternut biologique",
      "brand": "null",
      "quantity": 1
    },
    {
      "raw_line": "HERTA, LARDONS-25% SEL,150G",
      "normalized_name": "Lardons 25% sel",
      "brand": "Herta",
      "quantity": 2
    },
    {
      "raw_line": "T.BLANC PATE FEUILLETEE 230G",
      "normalized_name": "Pâte feuilletée",
      "brand": "T.Blanc",
      "quantity": 1
    },
    {
      "raw_line": "DODU CORDON BLEU POULET 400G",
      "normalized_name": "Poulet cordon bleu",
      "brand": "Dodu",
      "quantity": 1
    },
    {
      "raw_line": "ALPINA SAVOIE, CROZETS NAT, (X2) 1.44",
      "normalized_name": "Crozets nature",
      "brand": "Alpina",
      "quantity": 2
    },
    {
      "raw_line": "Lot LOT BRII 2M60PCT DESSERT GU 1.72",
      "normalized_name": "Dessert gourmand",
      "brand": "null",
      "quantity": 1
    },
    {
      "raw_line": "GU CHEESECAKE FRAISE 2X8 (X2)",
      "normalized_name": "Cheesecake fraise",
      "brand": "null",
      "quantity": 4
    }
  ],
  "chain": "leclerc"
}

def run_test():
    print(f"Running Fuzzy Search Test on {len(data2['items'])} items...\n")
    
    found_count = 0
    
    for item in data2["items"]:
        print(f"Input: Name='{item['normalized_name']}', Brand='{item['brand']}'")
        
        matches = fuzzy_search_from_llm(item, limit=1)
        
        if matches:
            m = matches[0]
            print(f"Match: [{m['score']}] {m['product_name_fr'] or m['product_name']} ({m['brands']})")
            # print(f"Details: {m['match_details']}")
            found_count += 1
        else:
            print("No match found")
        print("-" * 40)
        
    print(f"\nTest Complete. Found {found_count}/{len(data2['items'])} items.")

if __name__ == "__main__":
    run_test()
