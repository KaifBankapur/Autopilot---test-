import json
from typing import List, Dict, Any, Literal, Optional
from pydantic import BaseModel

class ColumnPlan(BaseModel):
    name: str
    role: Literal["numeric", "categorical", "datetime", "id_drop", "target", "high_cardinality_drop"]
    impute_strategy: Optional[Literal["mean", "median", "mode", "constant"]] = None
    encoding: Optional[Literal["onehot", "ordinal", "target_encode"]] = None

class PipelinePlan(BaseModel):
    columns: List[ColumnPlan]
    target_column: str
    is_classification: bool
    model_choice: str = "RandomForest"

def generate_pipeline_code(plan: PipelinePlan, dataset_path: str) -> str:
    numeric_cols = [c.name for c in plan.columns if c.role == "numeric" and c.name != plan.target_column]
    cat_cols = [c.name for c in plan.columns if c.role == "categorical" and c.name != plan.target_column]
    drop_cols = [c.name for c in plan.columns if c.role in ["id_drop", "high_cardinality_drop"] and c.name != plan.target_column]
    
    code = f'''import pandas as pd
import numpy as np
import joblib
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler, OneHotEncoder, LabelEncoder
from sklearn.model_selection import train_test_split
import json
import os

# 1. Load data
print("Loading data from {dataset_path}...")
df = pd.read_csv("{dataset_path}")

# 2. Drop columns
drop_cols = {drop_cols}
if drop_cols:
    df = df.drop(columns=[c for c in drop_cols if c in df.columns])
    
# 3. Setup Target
target_col = "{plan.target_column}"
if target_col not in df.columns:
    raise ValueError(f"Target column {{target_col}} not found in dataset.")

X = df.drop(columns=[target_col])
y = df[target_col]
'''
    if plan.is_classification:
        code += '''
print("Encoding target...")
le = LabelEncoder()
y = le.fit_transform(y)
'''
    code += f'''
# 4. Build Pipeline
numeric_features = {numeric_cols}
categorical_features = {cat_cols}

numeric_transformer = Pipeline(steps=[
    ('imputer', SimpleImputer(strategy='median')),
    ('scaler', StandardScaler())
])

categorical_transformer = Pipeline(steps=[
    ('imputer', SimpleImputer(strategy='most_frequent')),
    ('onehot', OneHotEncoder(handle_unknown='ignore', max_categories=30, sparse_output=False))
])

preprocessor = ColumnTransformer(
    transformers=[
        ('num', numeric_transformer, [c for c in numeric_features if c in X.columns]),
        ('cat', categorical_transformer, [c for c in categorical_features if c in X.columns])
    ],
    remainder='drop'
)

# Phase 2 Step 4: Fail Fast Mechanism
print("Executing Fail-Fast validation on 100-row sample...")
try:
    sample_X = X.head(100)
    preprocessor.fit_transform(sample_X)
    print("Fail-Fast validation passed.")
except Exception as e:
    raise RuntimeError(f"Fail-Fast preprocessing failed: {{str(e)}}")

'''
    if plan.is_classification:
        code += '''
from sklearn.ensemble import RandomForestClassifier
model = RandomForestClassifier(n_estimators=100, random_state=42)
'''
    else:
        code += '''
from sklearn.ensemble import RandomForestRegressor
model = RandomForestRegressor(n_estimators=100, random_state=42)
'''

    code += '''
pipeline = Pipeline(steps=[
    ('preprocessor', preprocessor),
    ('model', model)
])

# 5. Split and Train
print("Splitting data...")
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

print("Training model...")
pipeline.fit(X_train, y_train)

# 6. Evaluate
print("Evaluating model...")
'''
    if plan.is_classification:
        code += '''
from sklearn.metrics import accuracy_score, f1_score
y_pred = pipeline.predict(X_test)
acc = accuracy_score(y_test, y_pred)
print(f"ACCURACY: {acc:.4f}")
print(f"F1_SCORE: {f1_score(y_test, y_pred, average='weighted'):.4f}")
'''
    else:
        code += '''
from sklearn.metrics import r2_score, mean_squared_error
y_pred = pipeline.predict(X_test)
r2 = r2_score(y_test, y_pred)
print(f"R2_SCORE: {r2:.4f}")
print(f"RMSE: {np.sqrt(mean_squared_error(y_test, y_pred)):.4f}")
'''
        
    code += '''
# 7. Save and Validate Output (Phase 2 Step 5)
output_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "models"))
os.makedirs(output_dir, exist_ok=True)
model_path = os.path.join(output_dir, "model.pkl")

print(f"Saving model to {model_path}...")
joblib.dump({
    'model': pipeline.named_steps['model'],
    'preprocessor': pipeline.named_steps['preprocessor'],
    'feature_columns': X.columns.tolist()
}, model_path)

print("Validating saved model...")
if not os.path.exists(model_path):
    raise FileNotFoundError("Model file was not created.")
    
# Test loadability
try:
    loaded = joblib.load(model_path)
    if 'model' not in loaded or 'preprocessor' not in loaded:
        raise ValueError("Model file missing required keys.")
except Exception as e:
    raise RuntimeError(f"Model validation failed: {str(e)}")

print("Done.")
'''
    return code
