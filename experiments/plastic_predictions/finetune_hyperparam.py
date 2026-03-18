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

from sklearn.model_selection import RandomizedSearchCV,GridSearchCV

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

MONGO_URI_OVERRIDE = sys.argv[1] if len(sys.argv) > 1 else MONGO_URI
MAX_DOCS = int(sys.argv[2]) if len(sys.argv) > 2 else None  # e.g. 500 for fast runs

TARGET = "plastic_weight_g"

REGRESSOR = RandomForestRegressor( random_state=42)

CV = KFold(n_splits=5, shuffle=True, random_state=42)

SAVED_MODELS_DIR = os.path.join(os.path.dirname(__file__), "saved_models")


X, y, df, preprocessor = load_dataset(
        target=TARGET,
        mongo_uri=MONGO_URI_OVERRIDE,
        max_docs=MAX_DOCS,
        balance=False,
    )
n_total = len(y)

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
print(f"  min    = {y.min():.2f} g   max = {y.max():.2f} g\n")\


indices =np.arange(len(y))
idx_train,idx_test = train_test_split(indices,test_size=0.2,random_state=42)

X_train, X_test = X[idx_train], X[idx_test]
y_train, y_test = y[idx_train], y[idx_test]
df_test = df.iloc[idx_test]


param_distributions = {
    'n_estimators': np.arange(50, 300, 50),
    'max_depth': [None, 10, 20, 30],
    'min_samples_split': [2, 5, 10],
    'min_samples_leaf': [1, 2, 4],
    'bootstrap': [True, False],
    'criterion': ['absolute_error', 'squared_error', 'poisson', 'friedman_mse']
}

random_search = RandomizedSearchCV(
    estimator=REGRESSOR,
    cv=CV,
    param_distributions=param_distributions,
    n_jobs=-1,
    verbose=1,
    n_iter=50

)

random_search.fit(X_train, y_train)

print("Best Parameters:", random_search.best_params_)
best_model = random_search.best_estimator_
accuracy = best_model.score(X_test, y_test)
print("Test Set Accuracy:", accuracy)