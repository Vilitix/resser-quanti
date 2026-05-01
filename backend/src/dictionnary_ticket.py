"""Simple CSV-backed mapping between (item_name, food_chain) and barcode.

The table is stored in `backend/data/table_db.csv` with rows:
`item_name,food_chain,barcode`.

This module provides helpers to save/load the table and perform simple
case-insensitive lookups and updates.
"""

import csv
import os
import tempfile

# Default location for the production mapping table
# This finds the 'data' folder relative to this file's location (src/ -> ../data/)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "data", "table_db.csv")

def save_to_csv(table, filename=DEFAULT_DB_PATH):
    """
    Saves the dictionary to a CSV file.
    The table keys are tuples: (item_name, food_chain).
    """
    # Ensure directory exists
    os.makedirs(os.path.dirname(os.path.abspath(filename)), exist_ok=True)
    
    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        for (item_name, food_chain), barcode in table.items():
            # Store in lowercase as requested
            writer.writerow([item_name.lower(), food_chain.lower(), barcode])

def load_from_csv(filename=DEFAULT_DB_PATH):
    """
    Loads the dictionary from a CSV file.
    Returns a dictionary with (item_name, food_chain) as keys.
    """
    table = {}
    if not os.path.exists(filename):
        return table
    
    with open(filename, "r", newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            if len(row) == 3:
                item_name, food_chain, barcode = row
                # We store them in lowercase for consistency
                table[(item_name.lower(), food_chain.lower())] = barcode
    return table

def add_to_table(table, item_name, food_chain, barcode):
    """
    Adds/Updates an item in the table with its food chain and barcode.
    """
    table[(item_name.lower(), food_chain.lower())] = barcode

def delete_from_table(table, item_name, food_chain):
    """
    Deletes an item from the table based on its name and food chain.
    """
    key = (item_name.lower(), food_chain.lower())
    if key in table:
        del table[key]

def is_in_table(table, item_name, food_chain):
    """
    Checks if an item is in the table and returns its barcode if found.
    """
    return table.get((item_name.lower(), food_chain.lower()))

if __name__ == "__main__":
    # --- TEST SECTION ---
    print("--- Starting Isolation Tests for dictionnary_ticket.py (Lowercase) ---")
    
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
        test_file_path = tmp.name
    
    try:
        test_table = {}
        
        # 1. Test Adding (with case insensitivity check -> lowercase)
        print("Testing add_to_table...")
        add_to_table(test_table, "Pain de Mie", "Auchan", "123456789")
        add_to_table(test_table, "LAIT ENTIER", "leclerc", "987654321")
        
        # Verify normalization to lowercase
        assert ("pain de mie", "auchan") in test_table
        assert ("lait entier", "leclerc") in test_table
        
        # 2. Test lookup
        print("Testing is_in_table...")
        barcode = is_in_table(test_table, "PAIN DE MIE", "AUCHAN")
        assert barcode == "123456789"
        
        # 3. Test Save/Load
        print(f"Testing save/load using isolated path: {test_file_path}")
        save_to_csv(test_table, test_file_path)
        
        loaded_table = load_from_csv(test_file_path)
        assert loaded_table == test_table
        print("Save/Load cycle successful.")
        
        print("\n[SUCCESS] All lowercase tests passed.")
        
    finally:
        if os.path.exists(test_file_path):
            os.remove(test_file_path)

    print("--- End of Tests ---")