import csv

filename="receiptToBarCode.csv"
dico={}

def init():
    try:
        with open(filename, 'r', newline='', encoding='utf-8') as f:
            reader = csv.reader(f, delimiter=';')
            for row in reader:
                if len(row) >= 2:
                    dico[row[0]] = row[1]
    except Exception as e:
        print(f"Erreur lors de la lecture du fichier {filename}: {e}")
    return dico

def addLine(string, barCode):
    if dico.get(string) is not None:
        print(f"Ligne déjà existante pour {string}, pas d'ajout de ligne au csv")
    try:
        with open(filename, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f, delimiter=';')
            writer.writerow([string, barCode])
        dico[string] = barCode
    except Exception as e:
        print(f"Erreur lors de l'ajout de la ligne dans {filename}: {e}")

def AlreadyAsked(string):
    """
    Renvoie None si n'a jamais été traité auparavant
    Renvoie le code barre associé sinon
    """
    return dico.get(string)