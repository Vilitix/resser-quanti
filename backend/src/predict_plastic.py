# predict plastic from barcode using trained ML model and database information

import os
import sys
import joblib
import pandas as pd
from typing import Dict, Any, Union
from scipy.sparse import hstack, csr_matrix

# Add experiments folder to path to import load_dataset components
# In a real production environment, this logic would be in a shared package.
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EXPERIMENTS_PATH = os.path.join(PROJECT_ROOT, "experiments", "plastic_predictions")
if EXPERIMENTS_PATH not in sys.path:
    sys.path.append(EXPERIMENTS_PATH)

try:
    from load_dataset import extract_features, NUMERIC_COLS, _get_collection, MONGO_URI
except ImportError:
    # Fallback to local import if needed or handle the error
    print("Warning: Could not import extract_features from load_dataset.py. Ensure the path is correct.")

def predict_is_plastic(model_payload: Dict[str, Any], barcode: str, mongo_uri: str = None) -> bool:
    """
    Predict if a product is plastic or not using a trained ML model and its barcode.

    Parameters
    ----------
    model_payload : Dict[str, Any]
        The dictionary loaded from a .joblib file containing:
        - 'model': The trained scikit-learn classifier.
        - 'preprocessor': The fitted ColumnTransformer.
    barcode : str
        The product barcode (EAN, UPC, etc.).
    mongo_uri : str, optional
        Custom MongoDB URI. If not provided, uses common defaults.

    Returns
    -------
    bool
        True if the model predicts the product is plastic, False otherwise.
        Returns False (with a warning) if the product is not found.
    """
    # 1. Fetch product data from MongoDB
    uri = mongo_uri or os.getenv("MONGO_URI", "mongodb://localhost:27017/")
    collection = _get_collection(uri)
    
    # Try finding in the packagings_with_weights collection first (likely to have better data)
    doc = collection.find_one({"code": barcode})
    
    # If not found, try the main products collection
    if not doc:
        db = collection.database
        doc = db["products"].find_one({"code": barcode})
    
    if not doc:
        print(f"Warning: Product with barcode {barcode} not found in database.")
        return False
    
    # 2. Extract features using the same logic as during training
    # We wrap the document in a list to create a one-row DataFrame
    df = pd.DataFrame([doc])
    df = extract_features(df)
    
    # 3. Apply the fitted preprocessor
    preprocessor = model_payload.get("preprocessor")
    if preprocessor is None:
        raise ValueError("Model payload is missing the 'preprocessor' key. "
                         "Ensure the model was saved using the updated train_baseline.py.")
        
    X_text = preprocessor.transform(df)
    
    # 4. Prepare numeric features
    numeric_cols = model_payload.get("numeric_cols") or NUMERIC_COLS
    numeric_data = df[numeric_cols].values.astype(float)
    X_numeric = csr_matrix(numeric_data)
    
    # Combine text and numeric features (must match the order in load_dataset.py)
    X = hstack([X_text, X_numeric])
    
    # 5. Run prediction
    model = model_payload.get("model")
    if model is None:
        raise ValueError("Model payload is missing the 'model' key.")
        
    prediction = model.predict(X)
    
    # Return boolean (0/1 -> False/True)
    return bool(prediction[0])

def predict_plastic_weight(model_payload: Dict[str, Any], barcode: str, mongo_uri: str = None) -> Union[float, None]:
    """
    Predict the plastic weight of a product using a regression model.
    """
    # 1. Fetch product data from MongoDB
    uri = mongo_uri or os.getenv("MONGO_URI", "mongodb://localhost:27017/")
    collection = _get_collection(uri)
    
    # Try finding in the packagings_with_weights collection first (likely to have better data)
    doc = collection.find_one({"code": barcode})
    
    # If not found, try the main products collection
    if not doc:
        db = collection.database
        doc = db["products"].find_one({"code": barcode})
    
    if not doc:
        print(f"Warning: Product with barcode {barcode} not found in database.")
        return None
    
    # 2. Extract features using the same logic as during training
    df = pd.DataFrame([doc])
    df = extract_features(df)
    
    # 3. Apply the fitted preprocessor
    preprocessor = model_payload.get("preprocessor")
    if preprocessor is None:
        raise ValueError("Model payload is missing the 'preprocessor' key.")
        
    X_text = preprocessor.transform(df)
    
    # 4. Prepare numeric features
    numeric_cols = model_payload.get("numeric_cols") or NUMERIC_COLS
    numeric_data = df[numeric_cols].values.astype(float)
    X_numeric = csr_matrix(numeric_data)
    
    X = hstack([X_text, X_numeric])
    
    # 5. Run prediction
    model = model_payload.get("model")
    if model is None:
        raise ValueError("Model payload is missing the 'model' key.")
        
    prediction = model.predict(X)
    
    return float(prediction[0])


if __name__ == "__main__":
    # Example usage:
    # if os.path.exists("best_model.joblib"):
    #     payload = joblib.load("best_model.joblib")
    #     result = predict_is_plastic(payload, "3274080005003")
    #     print(f"Barcode 3274080005003 is plastic? {result}")
    pass
