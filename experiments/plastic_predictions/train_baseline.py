"""
train_baseline.py
=================
Quick baseline experiment: train and evaluate a few scikit-learn classifiers
on the `is_plastic` prediction task using the packagings_with_weights dataset.

Run from the project root:
    python experiments/plastic_predictions/train_baseline.py

Or with a custom Mongo URI / target:
    python experiments/plastic_predictions/train_baseline.py \
        mongodb://localhost:27017/ is_plastic
"""

import sys
import os
from datetime import datetime

# Allow importing load_dataset from the same folder
sys.path.insert(0, os.path.dirname(__file__))

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.model_selection import cross_val_score, StratifiedKFold, train_test_split
from sklearn.metrics import classification_report, f1_score
from sklearn.dummy import DummyClassifier

from load_dataset import load_dataset, MONGO_URI, NUMERIC_COLS

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

MONGO_URI_OVERRIDE = sys.argv[1] if len(sys.argv) > 1 else MONGO_URI
TARGET = sys.argv[2] if len(sys.argv) > 2 else "is_plastic"
MAX_DOCS = int(sys.argv[3]) if len(sys.argv) > 3 else None   # set to e.g. 500 for faster iteration

CLASSIFIERS = {
    "Dummy (most_frequent)": DummyClassifier(strategy="most_frequent"),
    "Logistic Regression":   LogisticRegression(max_iter=1000, class_weight="balanced"),
    "Random Forest":         RandomForestClassifier(n_estimators=100, n_jobs=-1,
                                                    class_weight="balanced", random_state=42),
    "Gradient Boosting":     GradientBoostingClassifier(n_estimators=100, random_state=42),
    "Linear SVC":            LinearSVC(class_weight="balanced", max_iter=2000),
}

CV = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

SAVED_MODELS_DIR = os.path.join(os.path.dirname(__file__), "saved_models")

# ---------------------------------------------------------------------------
# Save best model
# ---------------------------------------------------------------------------

def save_best_model(
    model,
    preprocessor,
    numeric_cols: list,
    model_name: str,
    target: str,
    cv_scores: np.ndarray,
    y_test: np.ndarray,
    y_test_pred: np.ndarray,
    output_dir: str = SAVED_MODELS_DIR,
) -> str:
    """
    Persist the best trained model along with metadata.

    Saves a `.joblib` file containing:
      - model        : the fitted scikit-learn estimator
      - model_name   : human-readable name  (e.g. "Random Forest")
      - target       : prediction target     (e.g. "is_plastic")
      - cv_f1_mean   : mean cross-val F1 (weighted)
      - cv_f1_std    : std  cross-val F1
      - test_f1      : F1 (weighted) on the held-out test set
      - saved_at     : ISO-8601 timestamp

    Parameters
    ----------
    model : estimator
        Already-fitted scikit-learn classifier.
    model_name : str
        Descriptive label for the model.
    target : str
        Target column the model was trained on.
    cv_scores : np.ndarray
        Array of cross-validation F1 scores.
    y_test : np.ndarray
        True labels of the test set.
    y_test_pred : np.ndarray
        Predicted labels on the test set.
    output_dir : str
        Directory where the model file will be written.

    Returns
    -------
    str
        Absolute path to the saved model file.
    """
    os.makedirs(output_dir, exist_ok=True)

    test_f1 = f1_score(y_test, y_test_pred, average="weighted")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"best_model_{target}_{timestamp}.joblib"
    filepath = os.path.join(output_dir, filename)

    payload = {
        "model": model,
        "preprocessor": preprocessor,
        "numeric_cols": numeric_cols,
        "model_name": model_name,
        "target": target,
        "cv_f1_mean": float(cv_scores.mean()),
        "cv_f1_std": float(cv_scores.std()),
        "test_f1": float(test_f1),
        "saved_at": datetime.now().isoformat(),
    }

    joblib.dump(payload, filepath)
    print(f"\n✅ Best model saved → {filepath}")
    print(f"   Model      : {model_name}")
    print(f"   CV F1      : {cv_scores.mean():.3f} ± {cv_scores.std():.3f}")
    print(f"   Test F1    : {test_f1:.3f}")

    return filepath


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print(f"\n{'='*60}")
    print(f"  Plastic Prediction — Baseline Experiment")
    print(f"  Target  : {TARGET}")
    print(f"  Max docs: {MAX_DOCS or 'all'}")
    print(f"{'='*60}\n")

    X, y, df, preprocessor = load_dataset(
        target=TARGET,
        mongo_uri=MONGO_URI_OVERRIDE,
        max_docs=MAX_DOCS,
    )

    if X.size == 0:
        print("[!] Empty dataset — verify MongoDB and collection name.")
        sys.exit(1)

    # 1. Split into Train/Test sets
    # We use indices so we can retrieve the original product names from `df` for display
    print("Splitting data into 80% train / 20% test...")
    indices = np.arange(len(y))
    stratify = y if TARGET == "is_plastic" else None
    idx_train, idx_test = train_test_split(indices, test_size=0.2, random_state=42, stratify=stratify)

    X_train, X_test = X[idx_train], X[idx_test]
    y_train, y_test = y[idx_train], y[idx_test]
    df_test = df.iloc[idx_test]

    print(f"Training on {X_train.shape[0]} samples, testing on {X_test.shape[0]} samples.")
    print(f"Class distribution (train):\n{np.unique(y_train, return_counts=True)}")

    # 2. Cross-validation on Train set
    results = {}
    print("\nRunning Cross-Validation (5-fold) on Train set...")
    for name, clf in CLASSIFIERS.items():
        scores = cross_val_score(clf, X_train, y_train, cv=CV, scoring="f1_weighted", n_jobs=-1)
        results[name] = scores
        print(f"  {name:<30}  F1 (weighted) = {scores.mean():.3f} ± {scores.std():.3f}")

    # 3. Best model performance on Test set
    best_name = max(results, key=lambda k: results[k].mean())
    print(f"\n→ Best model found: {best_name}")
    
    best_clf = CLASSIFIERS[best_name]
    best_clf.fit(X_train, y_train)
    
    y_test_pred = best_clf.predict(X_test)
    print("\n=== FINAL TEST SET EVALUATION ===")
    print(classification_report(y_test, y_test_pred))

    # 3b. Save the best model to disk
    save_best_model(
        model=best_clf,
        preprocessor=preprocessor,
        numeric_cols=NUMERIC_COLS,
        model_name=best_name,
        target=TARGET,
        cv_scores=results[best_name],
        y_test=y_test,
        y_test_pred=y_test_pred,
    )

    # 4. Show 10 Example Predictions
    print("\n=== 10 EXAMPLE PREDICTIONS (FROM TEST SET) ===")
    print(f"{'PRODUCT NAME':<40} | {'PREDICTED':<10} | {'EXPECTED':<10}")
    print("-" * 65)

    # Take 10 samples from the test set
    n_examples = min(10, len(idx_test))
    sample_indices = np.random.choice(len(idx_test), n_examples, replace=False)

    for i in sample_indices:
        product_name = df_test.iloc[i].get("product_name_fr") or df_test.iloc[i].get("product_name") or "Unknown"
        pred = y_test_pred[i]
        true = y_test[i]
        
        # Truncate long names
        display_name = (product_name[:37] + '...') if len(product_name) > 37 else product_name
        
        print(f"{display_name:<40} | {str(pred):<10} | {str(true):<10}")


if __name__ == "__main__":
    main()
