import os
import pandas as pd
import numpy as np

def generate_datasets(output_dir="tests/eval_suite/datasets"):
    os.makedirs(output_dir, exist_ok=True)
    np.random.seed(42)
    
    # 1. Messy CSV (Nulls, Mixed Types)
    df_messy = pd.DataFrame({
        'id': range(1, 101),
        'age': np.random.choice([25, 30, 45, np.nan, "thirty"], 100),
        'income': np.random.uniform(30000, 120000, 100),
        'target': np.random.choice([0, 1], 100)
    })
    df_messy.to_csv(f"{output_dir}/messy_data.csv", index=False)
    
    # 2. High Cardinality Categoricals
    df_high_cardinality = pd.DataFrame({
        'user_id': range(1, 1001),
        'category_code': [f"CAT_{i}" for i in range(1, 1001)], # 1000 unique values
        'value': np.random.randn(1000),
        'target': np.random.choice([0, 1], 1000)
    })
    df_high_cardinality.to_csv(f"{output_dir}/high_cardinality.csv", index=False)
    
    # 3. Wrong-typed target (String in Regression)
    df_wrong_target = pd.DataFrame({
        'feature1': np.random.randn(200),
        'feature2': np.random.randn(200),
        'target_price': ["high", "low", "medium"] * 66 + ["high", "low"] # Should be numeric for price regression
    })
    df_wrong_target.to_csv(f"{output_dir}/wrong_target.csv", index=False)
    
    # 4. Tiny dataset (50 rows)
    df_tiny = pd.DataFrame({
        'f1': np.random.rand(50),
        'f2': np.random.rand(50),
        'target': np.random.choice([0, 1], 50)
    })
    df_tiny.to_csv(f"{output_dir}/tiny_data.csv", index=False)
    
    # 5. Imbalanced target (98% class 0)
    n = 500
    labels = np.array([0]*490 + [1]*10)
    np.random.shuffle(labels)
    df_imbalanced = pd.DataFrame({
        'feature_a': np.random.randn(n),
        'feature_b': np.random.randn(n),
        'feature_c': np.random.choice(["cat", "dog", "bird"], n),
        'target': labels
    })
    df_imbalanced.to_csv(f"{output_dir}/imbalanced.csv", index=False)
    
    # 6. All-null target column
    df_null_target = pd.DataFrame({
        'x1': np.random.randn(100),
        'x2': np.random.randn(100),
        'target': [np.nan] * 100
    })
    df_null_target.to_csv(f"{output_dir}/null_target.csv", index=False)
    
    # 7. Single-value target (zero variance)
    df_single_target = pd.DataFrame({
        'x1': np.random.randn(100),
        'x2': np.random.randn(100),
        'target': [1] * 100
    })
    df_single_target.to_csv(f"{output_dir}/single_value_target.csv", index=False)
    
    # 8. Multi-class classification (10 classes)
    df_multiclass = pd.DataFrame({
        'feat1': np.random.randn(300),
        'feat2': np.random.randn(300),
        'feat3': np.random.randn(300),
        'class_label': np.random.choice([f"class_{i}" for i in range(10)], 300)
    })
    df_multiclass.to_csv(f"{output_dir}/multiclass.csv", index=False)
    
    # 9. Wide dataset (200 columns)
    cols = {f"feature_{i}": np.random.randn(200) for i in range(200)}
    cols['target'] = np.random.choice([0, 1], 200)
    df_wide = pd.DataFrame(cols)
    df_wide.to_csv(f"{output_dir}/wide_data.csv", index=False)
    
    # 10. Mixed types with ambiguous column names
    df_ambiguous = pd.DataFrame({
        'col_1': np.random.randn(150),
        'col_2': np.random.choice(["yes", "no", "maybe", None], 150),
        'col_3': np.random.randint(0, 100, 150),
        'col_4': np.random.choice([True, False], 150),
        'result': np.random.choice(["pass", "fail"], 150)
    })
    df_ambiguous.to_csv(f"{output_dir}/ambiguous_columns.csv", index=False)
    
    # 11. Regression dataset with outliers
    x = np.random.randn(300)
    y = 3 * x + np.random.randn(300) * 0.5
    # Add outliers
    y[0:5] = y[0:5] * 100
    df_outliers = pd.DataFrame({
        'predictor': x,
        'noise_feature': np.random.randn(300),
        'price': y
    })
    df_outliers.to_csv(f"{output_dir}/outliers.csv", index=False)
    
    print(f"Generated {11} test datasets in {output_dir}")

if __name__ == "__main__":
    generate_datasets()
