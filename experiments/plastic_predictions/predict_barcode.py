"""
predict_barcode.py
==================
Predict the plastic status of a product given its barcode.
Fetches product data from MongoDB and utilizes the best saved model.

Usage:
    python predict_barcode.py <barcode> [--model <model_path>] [--uri <mongo_uri>]

Example:
    python predict_barcode.py 0011210115224
"""

import sys
import os
import glob
import joblib
import pandas as pd
import numpy as np
import pymongo
from scipy.sparse import hstack, csr_matrix

# Allow importing load_dataset from the same folder
sys.path.insert(0, os.path.dirname(__file__))
from load_dataset import extract_features, MONGO_URI, DB_NAME

def get_latest_model(models_dir):
    """Find the most recently saved model in the directory."""
    files = glob.glob(os.path.join(models_dir, "best_model_*.joblib"))
    if not files:
        return None
    return max(files, key=os.path.getctime)

def predict(barcode, model_path=None, mongo_uri=MONGO_URI):
    # 1. Load Model
    if model_path is None:
        models_dir = os.path.join(os.path.dirname(__file__), "saved_models")
        model_path = get_latest_model(models_dir)
        if not model_path:
            print(f"[!] No models found in {models_dir}")
            return

    print(f"--- Loading model from: {os.path.basename(model_path)} ---")
    payload = joblib.load(model_path)
    model = payload["model"]
    preprocessor = payload["preprocessor"]
    numeric_cols = payload["numeric_cols"]
    target_name = payload.get("target", "is_plastic")

    # 2. Fetch Data from MongoDB
    client = pymongo.MongoClient(mongo_uri)
    db = client[DB_NAME]
    # Check both collections just in case
    product = db["products"].find_one({"_id": barcode}) or \
              db["packagings_with_weights"].find_one({"_id": barcode}) or \
              db["products"].find_one({"code": barcode})
    
    if not product:
        print(f"[!] Product with barcode {barcode} not found in MongoDB.")
        return

    print(f"Product found: {product.get('product_name_fr') or product.get('product_name') or 'Unknown'}")
    print(f"Brand: {product.get('brands', 'Unknown')}")

    # 3. Preprocess
    df = pd.DataFrame([product])
    df = extract_features(df)
    
    X_text = preprocessor.transform(df)
    
    # Numeric features
    numeric_data = df[numeric_cols].values.astype(float)
    X_numeric = csr_matrix(numeric_data)
    
    X = hstack([X_text, X_numeric])

    # 4. Predict
    pred = model.predict(X)[0]
    
    # If model has predict_proba, show confidence
    try:
        proba = model.predict_proba(X)[0]
        confidence = proba[int(pred)]
        print(f"\nPrediction: {'PLASTIC' if pred == 1 else 'NON-PLASTIC'} (Confidence: {confidence:.2%})")
    except (AttributeError, NotImplementedError):
        print(f"\nPrediction: {'PLASTIC' if pred == 1 else 'NON-PLASTIC'}")

    print(f"Target variable: {target_name}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python predict_barcode.py <barcode> [--model <model_path>]")
        sys.exit(1)

    barcode = sys.argv[1]
    model_arg = None
    if "--model" in sys.argv:
        model_arg = sys.argv[sys.argv.index("--model") + 1]

    predict(barcode, model_path=model_arg)
