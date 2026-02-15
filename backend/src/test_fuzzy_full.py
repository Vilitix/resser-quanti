import json
from fuzzy_search import fuzzy_search_from_llm

data = {
  "items": [
    {
      "raw_line": "AUCHAN SUCRE BLANC .. 1,67",
      "normalized_name": "Sucre blanc",
      "brand": "Auchan",
      "category": "plant-based-foods",
      "quantity": 1
    },
    {
      "raw_line": "*VERGERS ASTERIX PO.. 5,38",
      "normalized_name": "Pomme/Potage",
      "brand": "Vergers Asterix",
      "category": "plant-based-foods",
      "quantity": 1
    },
    {
      "raw_line": "*QUAKER CRUESLI CHO.. 2,93",
      "normalized_name": "Crunchy Crunch Chocolat",
      "brand": "Quaker",
      "category": "breakfasts",
      "quantity": 1
    },
    {
      "raw_line": "*SUZIWAN SAUCE SOJA.. 2,13",
      "normalized_name": "Sauce soja",
      "brand": "Suziwan",
      "category": "condiments",
      "quantity": 1
    },
    {
      "raw_line": "*BARILLA SAUCE PEST.. 1,94",
      "normalized_name": "Sauce pesto",
      "brand": "Barilla",
      "category": "sauces",
      "quantity": 1
    },
    {
      "raw_line": "*BARILLA COQUILLETT.. 2,00",
      "normalized_name": "Coquillettes",
      "brand": "Barilla",
      "category": "plant-based-foods",
      "quantity": 1
    },
    {
      "raw_line": "*OIGNON 1KG GAMME + 2,99",
      "normalized_name": "Oignon 1 kg",
      "brand": "Auchan",
      "category": "plant-based-foods",
      "quantity": 1
    },
    {
      "raw_line": "*PDT FRITE PURÉE PO.. 2,89",
      "normalized_name": "Pomme de Terre frites/purée",
      "brand": "Auchan",
      "category": "plant-based-foods",
      "quantity": 1
    },
    {
      "raw_line": "*TOMATE RONDE EN GR.. 1,17",
      "normalized_name": "Tomate ronde en grappe",
      "brand": "Auchan",
      "category": "plant-based-foods",
      "quantity": 1
    },
    {
      "raw_line": "*FOURNÉE DORÉE BRIO.. 1,65",
      "normalized_name": "Brioche dorée",
      "brand": "Fournée Dorée",
      "category": "plant-based-foods",
      "quantity": 1
    },
    {
      "raw_line": "*BANANE ANTILLES 5 .. 2,45",
      "normalized_name": "Banane Antilles",
      "brand": "Auchan",
      "category": "plant-based-foods",
      "quantity": 5
    },
    {
      "raw_line": "*AUCHAN WRAPS X6 370G 2*2,35 4,70",
      "normalized_name": "Wraps 370g",
      "brand": "Auchan",
      "category": "plant-based-foods",
      "quantity": 2
    },
    {
      "raw_line": "*NATURE VALLEY BARR.. 2,41",
      "normalized_name": "Barre Nature Valley",
      "brand": "Nature Valley",
      "category": "snacks",
      "quantity": 1
    },
    {
      "raw_line": "*LONGUE CONSERVATIO.. 2,17",
      "normalized_name": "Conserves longues",
      "brand": "Auchan",
      "category": "conserves",
      "quantity": 1
    },
    {
      "raw_line": "*BANANE ANTILLES 3 .. 1,50",
      "normalized_name": "Banane Antilles",
      "brand": "Auchan",
      "category": "plant-based-foods",
      "quantity": 3
    },
    {
      "raw_line": "*BLANC DE POIREAU 5.. 3,59",
      "normalized_name": "Blanc de poireau",
      "brand": "Auchan",
      "category": "plant-based-foods",
      "quantity": 5
    },
    {
      "raw_line": "*FLEURY JB SUP CSN .. 2,91",
      "normalized_name": "Jambon supérieur",
      "brand": "Fleury Michon",
      "category": "meats-and-their-products",
      "quantity": 1
    },
    {
      "raw_line": "*FINDUS EPINARDS BR.. 2,99",
      "normalized_name": "Épinards",
      "brand": "Findus",
      "category": "plant-based-foods",
      "quantity": 1
    },
    {
      "raw_line": "*FILET TRANCHE POUL.. 3,47",
      "normalized_name": "Filet de poulet tranché",
      "brand": "Auchan",
      "category": "viandes",
      "quantity": 1
    },
    {
      "raw_line": "*KLEENEX NOUV FAMIL.. 2*3,07 4,30",
      "normalized_name": "Mouchoirs",
      "brand": "Kleenex",
      "category": None,
      "quantity": 2
    }
  ],
  "chain": "auchan"
}

def run_test():
    print(f"Running Fuzzy Search Test on {len(data['items'])} items...\n")
    
    found_count = 0
    
    for item in data["items"]:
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
        
    print(f"\nTest Complete. Found {found_count}/{len(data['items'])} items.")

if __name__ == "__main__":
    run_test()
