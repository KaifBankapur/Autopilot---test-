"""
Create test datasets for AutoPilot-ML Phase 3 testing.
Generates the 5 required datasets for the test suite.
"""
import os
import numpy as np
import pandas as pd
from sklearn.datasets import load_iris, fetch_california_housing
import warnings
warnings.filterwarnings('ignore')

# Create data directory if it doesn't exist
os.makedirs("data", exist_ok=True)

def create_iris_dataset():
    """Create Iris dataset (150 rows, 4 features)."""
    print("Creating Iris dataset...")
    iris = load_iris()
    df = pd.DataFrame(data=iris.data, columns=iris.feature_names)
    df['target'] = iris.target
    df['target_name'] = [iris.target_names[i] for i in iris.target]
    
    # Save to CSV
    iris_path = "data/iris.csv"
    df.to_csv(iris_path, index=False)
    print(f"  Saved to {iris_path} - Shape: {df.shape}")
    return iris_path

def create_boston_housing_dataset():
    """Create Boston Housing-like dataset (500 rows, 13 features)."""
    print("Creating Boston Housing dataset...")
    # Using California housing as substitute (similar regression problem)
    housing = fetch_california_housing()
    X, y = housing.data, housing.target
    
    # Take first 500 samples
    n_samples = 500
    if len(X) > n_samples:
        X = X[:n_samples]
        y = y[:n_samples]
    
    # Create DataFrame
    feature_names = housing.feature_names
    df = pd.DataFrame(data=X, columns=feature_names)
    df['MEDV'] = y  # Median house value (target)
    
    # Add some additional synthetic features to make it 13 features
    # Original has 8 features, need 5 more
    np.random.seed(42)
    for i in range(5):
        df[f'synthetic_feature_{i+1}'] = np.random.randn(n_samples) * 0.5
    
    # Save to CSV
    boston_path = "data/boston_housing.csv"
    df.to_csv(boston_path, index=False)
    print(f"  Saved to {boston_path} - Shape: {df.shape}")
    return boston_path

def create_telco_churn_dataset():
    """Create Telco Churn-like dataset (7,000 rows, 20 features)."""
    print("Creating Telco Churn dataset...")
    n_samples = 7000
    n_features = 20
    
    np.random.seed(42)
    
    # Generate synthetic customer data
    data = {}
    
    # Numeric features
    for i in range(10):
        data[f'num_feature_{i+1}'] = np.random.randn(n_samples) * 10 + 50
    
    # Categorical features
    data['gender'] = np.random.choice(['Male', 'Female'], size=n_samples)
    data['contract'] = np.random.choice(['Month-to-month', 'One year', 'Two year'], size=n_samples)
    data['payment_method'] = np.random.choice(['Electronic check', 'Mailed check', 'Bank transfer', 'Credit card'], size=n_samples)
    data['internet_service'] = np.random.choice(['DSL', 'Fiber optic', 'No'], size=n_samples)
    data['phone_service'] = np.random.choice(['Yes', 'No'], size=n_samples)
    
    # Binary features
    for i in range(5):
        data[f'flag_{i+1}'] = np.random.choice([0, 1], size=n_samples, p=[0.7, 0.3])
    
    # Create target (churn) with some relationship to features
    # Higher monthly charges and lower tenure increase churn probability
    monthly_charges = data['num_feature_1'] / 10  # Use first numeric feature as proxy
    tenure = data['num_feature_2'] / 5 + 10  # Use second numeric feature as proxy
    
    churn_prob = 1 / (1 + np.exp(-(0.02*monthly_charges - 0.05*tenure + np.random.randn(n_samples)*0.5)))
    data['churn'] = (churn_prob > 0.5).astype(int)
    
    # Add some missing values (5%)
    for col in ['num_feature_3', 'num_feature_5', 'payment_method']:
        mask = np.random.rand(n_samples) < 0.05
        if col in data:
            if data[col].dtype == 'object':
                data[col] = data[col].astype('object')
                data[col][mask] = None
            else:
                data[col][mask] = np.nan
    
    df = pd.DataFrame(data)
    
    # Save to CSV
    churn_path = "data/telco_churn.csv"
    df.to_csv(churn_path, index=False)
    print(f"  Saved to {churn_path} - Shape: {df.shape}, Churn rate: {df['churn'].mean():.2%}")
    return churn_path

def create_sales_forecast_dataset():
    """Create synthetic sales dataset (10,000 rows) for forecasting with time series."""
    print("Creating Sales Forecast dataset...")
    n_samples = 10000
    
    np.random.seed(42)
    
    # Generate time series data
    dates = pd.date_range(start='2020-01-01', periods=n_samples, freq='D')
    
    # Generate sales with trend, seasonality, and noise
    trend = np.linspace(100, 500, n_samples)
    seasonality = 50 * np.sin(2 * np.pi * np.arange(n_samples) / 365)  # Yearly seasonality
    weekly_seasonality = 20 * np.sin(2 * np.pi * np.arange(n_samples) / 7)  # Weekly seasonality
    noise = np.random.randn(n_samples) * 30
    
    sales = trend + seasonality + weekly_seasonality + noise
    sales = np.maximum(sales, 0)  # No negative sales
    
    # Generate other features
    data = {
        'date': dates,
        'sales': sales,
        'price': np.random.uniform(10, 100, n_samples),
        'promotion': np.random.choice([0, 1], size=n_samples, p=[0.8, 0.2]),
        'holiday': np.random.choice([0, 1], size=n_samples, p=[0.95, 0.05]),
        'competitor_price': np.random.uniform(8, 120, n_samples),
        'temperature': np.random.uniform(10, 35, n_samples),  # For seasonal effect
        'day_of_week': dates.dayofweek,
        'month': dates.month,
        'year': dates.year,
    }
    
    # Add some lag features for forecasting
    data['sales_lag1'] = np.roll(data['sales'], 1)
    data['sales_lag7'] = np.roll(data['sales'], 7)
    data['sales_lag30'] = np.roll(data['sales'], 30)
    
    # Set first values to NaN for lags
    data['sales_lag1'][:1] = np.nan
    data['sales_lag7'][:7] = np.nan
    data['sales_lag30'][:30] = np.nan
    
    df = pd.DataFrame(data)
    
    # Save to CSV
    sales_path = "data/sales_forecast.csv"
    df.to_csv(sales_path, index=False)
    print(f"  Saved to {sales_path} - Shape: {df.shape}, Date range: {df['date'].min()} to {df['date'].max()}")
    return sales_path

def create_fraud_detection_dataset():
    """Create credit card fraud dataset (284,000 rows, imbalanced)."""
    print("Creating Fraud Detection dataset...")
    n_samples = 284000
    fraud_rate = 0.0017  # Typical fraud rate ~0.17%
    n_fraud = int(n_samples * fraud_rate)
    n_normal = n_samples - n_fraud
    
    np.random.seed(42)
    
    # Generate normal transactions (majority class)
    normal_data = {
        'amount': np.random.exponential(50, n_normal),
        'time': np.random.uniform(0, 24, n_normal),
        'v1': np.random.randn(n_normal) * 0.1 + 0.05,
        'v2': np.random.randn(n_normal) * 0.1 + 0.02,
        'v3': np.random.randn(n_normal) * 0.1 - 0.01,
        'v4': np.random.randn(n_normal) * 0.1 + 0.03,
        'v5': np.random.randn(n_normal) * 0.1 - 0.02,
        'v6': np.random.randn(n_normal) * 0.1 + 0.01,
        'v7': np.random.randn(n_normal) * 0.1 + 0.04,
        'v8': np.random.randn(n_normal) * 0.1 - 0.03,
        'v9': np.random.randn(n_normal) * 0.1 + 0.02,
        'v10': np.random.randn(n_normal) * 0.1 - 0.01,
        'v11': np.random.randn(n_normal) * 0.1 + 0.05,
        'v12': np.random.randn(n_normal) * 0.1 - 0.02,
        'v13': np.random.randn(n_normal) * 0.1 + 0.03,
        'v14': np.random.randn(n_normal) * 0.1 - 0.04,
        'v15': np.random.randn(n_normal) * 0.1 + 0.01,
        'v16': np.random.randn(n_normal) * 0.1 - 0.02,
        'v17': np.random.randn(n_normal) * 0.1 + 0.03,
        'v18': np.random.randn(n_normal) * 0.1 - 0.01,
        'v19': np.random.randn(n_normal) * 0.1 + 0.02,
        'v20': np.random.randn(n_normal) * 0.1 - 0.03,
        'v21': np.random.randn(n_normal) * 0.1 + 0.01,
        'v22': np.random.randn(n_normal) * 0.1 - 0.02,
        'v23': np.random.randn(n_normal) * 0.1 + 0.03,
        'v24': np.random.randn(n_normal) * 0.1 - 0.01,
        'v25': np.random.randn(n_normal) * 0.1 + 0.02,
        'v26': np.random.randn(n_normal) * 0.1 - 0.03,
        'v27': np.random.randn(n_normal) * 0.1 + 0.01,
        'v28': np.random.randn(n_normal) * 0.1 - 0.02,
    }
    
    # Generate fraud transactions (minority class) - different distribution
    fraud_data = {
        'amount': np.random.exponential(200, n_fraud),  # Fraud transactions are larger
        'time': np.random.uniform(2, 6, n_fraud),  # More likely at night
        'v1': np.random.randn(n_fraud) * 0.3 - 0.5,
        'v2': np.random.randn(n_fraud) * 0.3 + 0.8,
        'v3': np.random.randn(n_fraud) * 0.3 - 1.2,
        'v4': np.random.randn(n_fraud) * 0.3 + 0.9,
        'v5': np.random.randn(n_fraud) * 0.3 - 0.7,
        'v6': np.random.randn(n_fraud) * 0.3 + 1.1,
        'v7': np.random.randn(n_fraud) * 0.3 - 0.8,
        'v8': np.random.randn(n_fraud) * 0.3 + 0.6,
        'v9': np.random.randn(n_fraud) * 0.3 - 1.0,
        'v10': np.random.randn(n_fraud) * 0.3 + 0.7,
        'v11': np.random.randn(n_fraud) * 0.3 - 0.9,
        'v12': np.random.randn(n_fraud) * 0.3 + 0.8,
        'v13': np.random.randn(n_fraud) * 0.3 - 1.1,
        'v14': np.random.randn(n_fraud) * 0.3 + 0.9,
        'v15': np.random.randn(n_fraud) * 0.3 - 0.8,
        'v16': np.random.randn(n_fraud) * 0.3 + 0.7,
        'v17': np.random.randn(n_fraud) * 0.3 - 1.2,
        'v18': np.random.randn(n_fraud) * 0.3 + 0.6,
        'v19': np.random.randn(n_fraud) * 0.3 - 0.9,
        'v20': np.random.randn(n_fraud) * 0.3 + 0.8,
        'v21': np.random.randn(n_fraud) * 0.3 - 1.0,
        'v22': np.random.randn(n_fraud) * 0.3 + 0.7,
        'v23': np.random.randn(n_fraud) * 0.3 - 0.8,
        'v24': np.random.randn(n_fraud) * 0.3 + 0.6,
        'v25': np.random.randn(n_fraud) * 0.3 - 0.9,
        'v26': np.random.randn(n_fraud) * 0.3 + 0.7,
        'v27': np.random.randn(n_fraud) * 0.3 - 1.1,
        'v28': np.random.randn(n_fraud) * 0.3 + 0.8,
    }
    
    # Combine datasets
    combined_data = {}
    for key in normal_data:
        combined_data[key] = np.concatenate([normal_data[key], fraud_data[key]])
    
    # Create labels
    labels = np.concatenate([np.zeros(n_normal), np.ones(n_fraud)])
    
    # Shuffle the data
    indices = np.arange(n_samples)
    np.random.shuffle(indices)
    
    for key in combined_data:
        combined_data[key] = combined_data[key][indices]
    labels = labels[indices]
    
    # Create DataFrame
    df = pd.DataFrame(combined_data)
    df['class'] = labels.astype(int)  # 0 = normal, 1 = fraud
    
    # Save to CSV (this will be large, so we might want to compress or sample)
    # For testing, we'll save a sample of 50,000 rows to keep file size manageable
    sample_size = min(50000, n_samples)
    df_sample = df.sample(sample_size, random_state=42)
    
    fraud_path = "data/credit_card_fraud.csv"
    df_sample.to_csv(fraud_path, index=False)
    print(f"  Saved to {fraud_path} - Shape: {df_sample.shape}, Fraud rate: {df_sample['class'].mean():.4%}")
    print(f"  Note: Sampled to {sample_size} rows for manageable file size")
    return fraud_path

def main():
    """Generate all test datasets."""
    print("=" * 60)
    print("Generating test datasets for AutoPilot-ML Phase 3 testing")
    print("=" * 60)
    
    # Create datasets
    datasets = {
        "iris": create_iris_dataset(),
        "boston_housing": create_boston_housing_dataset(),
        "telco_churn": create_telco_churn_dataset(),
        "sales_forecast": create_sales_forecast_dataset(),
        "credit_card_fraud": create_fraud_detection_dataset(),
    }
    
    print("\n" + "=" * 60)
    print("Dataset generation complete!")
    print("=" * 60)
    
    # Create a manifest file with dataset info
    manifest = {
        "datasets": {
            "iris": {
                "path": datasets["iris"],
                "type": "classification",
                "rows": 150,
                "features": 4,
                "target": "target"
            },
            "boston_housing": {
                "path": datasets["boston_housing"],
                "type": "regression",
                "rows": 500,
                "features": 13,
                "target": "MEDV"
            },
            "telco_churn": {
                "path": datasets["telco_churn"],
                "type": "classification",
                "rows": 7000,
                "features": 20,
                "target": "churn"
            },
            "sales_forecast": {
                "path": datasets["sales_forecast"],
                "type": "regression",
                "rows": 10000,
                "features": 12,
                "target": "sales"
            },
            "credit_card_fraud": {
                "path": datasets["credit_card_fraud"],
                "type": "classification",
                "rows": 50000,  # Sampled
                "features": 29,
                "target": "class"
            }
        },
        "test_requests": [
            {
                "id": 1,
                "request": "Build an Iris flower classifier",
                "dataset": "iris",
                "expected_outcome": "Classification model with >90% accuracy"
            },
            {
                "id": 2,
                "request": "Build a house price predictor",
                "dataset": "boston_housing",
                "expected_outcome": "Regression model with R² > 0.7"
            },
            {
                "id": 3,
                "request": "Build a customer churn predictor",
                "dataset": "telco_churn",
                "expected_outcome": "ROC‑AUC > 0.8"
            },
            {
                "id": 4,
                "request": "Build a sales forecaster with a database to store predictions",
                "dataset": "sales_forecast",
                "expected_outcome": "Working FastAPI + SQLite + Gradio"
            },
            {
                "id": 5,
                "request": "Build a fraud detection app",
                "dataset": "credit_card_fraud",
                "expected_outcome": "Model with precision/recall > 0.8"
            }
        ]
    }
    
    # Save manifest as JSON
    import json
    manifest_path = "data/datasets_manifest.json"
    with open(manifest_path, 'w') as f:
        json.dump(manifest, f, indent=2)
    
    print(f"\nManifest saved to {manifest_path}")
    print("\nAll test datasets are ready in the data/ folder!")

if __name__ == "__main__":
    main()