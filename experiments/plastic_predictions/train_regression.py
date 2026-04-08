"""
train_regression.py
===================
Baseline regression experiment: predict the total mass of plastic (in grams)
in a product's packaging.

Target: `plastic_weight_g`  (sum of measured plastic component weights in the
         product)

Same dataset and feature engineering as train_baseline.py — only the models
and evaluation metrics change (RMSE, MAE, R²).

Run from the project root:
    python experiments/plastic_predictions/train_regression.py

Or with custom args:
    python experiments/plastic_predictions/train_regression.py \\
        mongodb://localhost:27017/ 500
        ^^^^                      ^^^
        mongo_uri                 max_docs (optional, for fast iteration)
"""

import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))

import joblib
import numpy as np
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import Ridge, Lasso
from sklearn.dummy import DummyRegressor
from sklearn.model_selection import cross_val_score, KFold, train_test_split
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score

from load_dataset import load_dataset, MONGO_URI, NUMERIC_COLS

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

MONGO_URI_OVERRIDE = sys.argv[1] if len(sys.argv) > 1 else MONGO_URI
MAX_DOCS = int(sys.argv[2]) if len(sys.argv) > 2 else None  # e.g. 500 for fast runs

TARGET = "plastic_weight_g"

REGRESSORS = {
    "Dummy (mean)":        DummyRegressor(strategy="mean"),
    "Ridge":               Ridge(alpha=1.0),
    "Lasso":               Lasso(alpha=0.01, max_iter=2000),
    "Random Forest":       RandomForestRegressor(n_estimators=100, n_jobs=-1, random_state=42),
    "Gradient Boosting":   GradientBoostingRegressor(n_estimators=100, random_state=42),
}

CV = KFold(n_splits=5, shuffle=True, random_state=42)

SAVED_MODELS_DIR = os.path.join(os.path.dirname(__file__), "saved_models")

# ---------------------------------------------------------------------------
# Save best model
# ---------------------------------------------------------------------------

def save_best_model(
    model,
    preprocessor,
    numeric_cols: list,
    model_name: str,
    cv_scores: np.ndarray,
    y_test: np.ndarray,
    y_test_pred: np.ndarray,
    output_dir: str = SAVED_MODELS_DIR,
) -> str:
    """
    Persist the best regression model along with metadata.

    Saves a `.joblib` file containing:
      - model        : the fitted scikit-learn estimator
      - preprocessor : the fitted ColumnTransformer
      - numeric_cols : list of numeric column names
      - model_name   : human-readable label  (e.g. "Random Forest")
      - target       : prediction target     ("plastic_weight_g")
      - cv_rmse_mean : mean cross-val RMSE
      - cv_rmse_std  : std  cross-val RMSE
      - test_rmse    : RMSE on held-out test set
      - test_mae     : MAE  on held-out test set
      - test_r2      : R²   on held-out test set
      - saved_at     : ISO-8601 timestamp

    Returns
    -------
    str
        Absolute path to the saved model file.
    """
    os.makedirs(output_dir, exist_ok=True)

    test_rmse = np.sqrt(mean_squared_error(y_test, y_test_pred))
    test_mae  = mean_absolute_error(y_test, y_test_pred)
    test_r2   = r2_score(y_test, y_test_pred)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename  = f"best_model_{TARGET}_{timestamp}.joblib"
    filepath  = os.path.join(output_dir, filename)

    payload = {
        "model":         model,
        "preprocessor":  preprocessor,
        "numeric_cols":  numeric_cols,
        "model_name":    model_name,
        "target":        TARGET,
        "cv_rmse_mean":  float(-cv_scores.mean()),   # scores are negated RMSE
        "cv_rmse_std":   float(cv_scores.std()),
        "test_rmse":     float(test_rmse),
        "test_mae":      float(test_mae),
        "test_r2":       float(test_r2),
        "saved_at":      datetime.now().isoformat(),
    }

    joblib.dump(payload, filepath)
    print(f"\n✅ Best model saved → {filepath}")
    print(f"   Model     : {model_name}")
    print(f"   CV RMSE   : {-cv_scores.mean():.3f} ± {cv_scores.std():.3f} g")
    print(f"   Test RMSE : {test_rmse:.3f} g")
    print(f"   Test MAE  : {test_mae:.3f} g")
    print(f"   Test R²   : {test_r2:.4f}")

    return filepath


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print(f"\n{'='*60}")
    print(f"  Plastic Mass Prediction — Regression Baseline")
    print(f"  Target  : {TARGET}  (grams)")
    print(f"  Max docs: {MAX_DOCS or 'all'}")
    print(f"{'='*60}\n")
    print("[note] plastic_weight_g now sums measured plastic component weights; number_of_units remains a feature.")

    # balance=False: undersampling makes no sense for regression
    X, y, df, preprocessor = load_dataset(
        target=TARGET,
        mongo_uri=MONGO_URI_OVERRIDE,
        max_docs=MAX_DOCS,
        balance=False,
    )

    if X.size == 0:
        print("[!] Empty dataset — verify MongoDB and collection name.")
        sys.exit(1)

    n_total = len(y)

    # --- Data cleaning for regression ---
    # 1. Keep only products that actually have plastic
    has_plastic = df["is_plastic"].values.astype(bool)
    mask = has_plastic
    print(f"[filter] Keeping only plastic-containing products: "
          f"{mask.sum()}/{n_total} ({100*mask.sum()/n_total:.1f}%)")
    X, y, df = X[mask], y[mask], df[mask].reset_index(drop=True)

    # 2. Drop rows where plastic weight = 0 (unweighed, no useful target)
    mask_weighed = y > 0
    dropped_zero = (~mask_weighed).sum()
    print(f"[filter] Dropping {dropped_zero} unweighed rows (weight=0) "
          f"→ {mask_weighed.sum()} remain")
    X, y, df = X[mask_weighed], y[mask_weighed], df[mask_weighed].reset_index(drop=True)

    # 3. Remove extreme outliers (above 99th percentile)
    p99 = np.percentile(y, 99)
    mask_outlier = y <= p99
    n_outliers = (~mask_outlier).sum()
    print(f"[filter] Capping outliers above P99={p99:.1f}g : "
          f"dropping {n_outliers} extreme rows")
    X, y, df = X[mask_outlier], y[mask_outlier], df[mask_outlier].reset_index(drop=True)

    print(f"\nFinal dataset:  {X.shape[0]} samples")
    print(f"Target stats:")
    print(f"  mean   = {y.mean():.2f} g")
    print(f"  median = {np.median(y):.2f} g")
    print(f"  std    = {y.std():.2f} g")
    print(f"  min    = {y.min():.2f} g   max = {y.max():.2f} g\n")

    # 1. Train / Test split
    print("Splitting 80% train / 20% test...")
    indices = np.arange(len(y))
    idx_train, idx_test = train_test_split(indices, test_size=0.2, random_state=42)

    X_train, X_test = X[idx_train], X[idx_test]
    y_train, y_test = y[idx_train], y[idx_test]
    df_test = df.iloc[idx_test]

    print(f"Training: {X_train.shape[0]} samples   Test: {X_test.shape[0]} samples")

    # 2. Cross-validation on Train set  (neg_root_mean_squared_error → lower = better)
    results = {}
    print("\nRunning Cross-Validation (5-fold) on Train set...")
    print(f"  {'Model':<28}  {'CV RMSE (g)':>14}")
    print("  " + "-" * 44)
    for name, reg in REGRESSORS.items():
        scores = cross_val_score(
            reg, X_train, y_train,
            cv=CV,
            scoring="neg_root_mean_squared_error",
            n_jobs=-1,
        )
        results[name] = scores
        print(f"  {name:<28}  {-scores.mean():>8.3f} ± {scores.std():.3f}")

    # 3. Best model on Test set  (best = lowest RMSE = highest neg_RMSE)
    best_name = max(results, key=lambda k: results[k].mean())
    print(f"\n→ Best model: {best_name}")

    best_reg = REGRESSORS[best_name]
    best_reg.fit(X_train, y_train)
    y_test_pred = best_reg.predict(X_test)

    rmse = np.sqrt(mean_squared_error(y_test, y_test_pred))
    mae  = mean_absolute_error(y_test, y_test_pred)
    r2   = r2_score(y_test, y_test_pred)

    print("\n=== FINAL TEST SET EVALUATION ===")
    print(f"  RMSE : {rmse:.3f} g")
    print(f"  MAE  : {mae:.3f} g")
    print(f"  R²   : {r2:.4f}")

    # 4. Save best model
    save_best_model(
        model=best_reg,
        preprocessor=preprocessor,
        numeric_cols=NUMERIC_COLS,
        model_name=best_name,
        cv_scores=results[best_name],
        y_test=y_test,
        y_test_pred=y_test_pred,
    )

    # 5. 10 example predictions
    print("\n=== 10 EXAMPLE PREDICTIONS (FROM TEST SET) ===")
    print(f"{'PRODUCT NAME':<40} | {'PREDICTED (g)':>13} | {'ACTUAL (g)':>10}")
    print("-" * 72)

    n_examples = min(10, len(idx_test))
    sample_indices = np.random.default_rng(0).choice(len(idx_test), n_examples, replace=False)

    for i in sample_indices:
        product_name = (
            df_test.iloc[i].get("product_name_fr")
            or df_test.iloc[i].get("product_name")
            or "Unknown"
        )
        pred_val = y_test_pred[i]
        true_val = y_test[i]
        display_name = (product_name[:37] + "...") if len(product_name) > 37 else product_name
        print(f"{display_name:<40} | {pred_val:>13.2f} | {true_val:>10.2f}")


if __name__ == "__main__":
    main()
