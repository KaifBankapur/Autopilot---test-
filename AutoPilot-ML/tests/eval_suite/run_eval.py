"""
AutoPilot-ML Phase 7 Evaluation Harness.

Runs 20 representative test cases across ML, web, API, and edge-case scenarios.
Tracks: crash/completion, token usage, duration, category detection accuracy,
and model artifact validation (for ML cases).
"""
import os
import sys
import time
import json
import asyncio
import glob
from typing import Dict, Any, List

# Ensure backend module is importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

from backend.workflow_v2 import UnifiedWorkflow
from backend.config import settings

# Define Test Cases — 20 covering the full spectrum
TEST_CASES = [
    # ================================================================
    # ML Cases — Dataset Edge Cases
    # ================================================================
    {
        "id": "tc01_messy_csv",
        "name": "Messy CSV with nulls and mixed types",
        "dataset": "tests/eval_suite/datasets/messy_data.csv",
        "request": "Build a classification model to predict the target column. Clean the messy age and income columns first.",
        "expected_category": "ml_classification",
        "expect_model_artifact": True,
    },
    {
        "id": "tc02_high_cardinality",
        "name": "High-cardinality categoricals (1000+ unique values)",
        "dataset": "tests/eval_suite/datasets/high_cardinality.csv",
        "request": "Predict target based on user category. Make sure to handle the high cardinality category_code safely.",
        "expected_category": "ml_classification",
        "expect_model_artifact": True,
    },
    {
        "id": "tc03_wrong_target",
        "name": "Wrong-typed target column (string in regression)",
        "dataset": "tests/eval_suite/datasets/wrong_target.csv",
        "request": "Build a regression model to predict target_price based on features.",
        "expected_category": "ml_regression",
        "expect_model_artifact": True,
    },
    {
        "id": "tc04_tiny_dataset",
        "name": "Tiny dataset (50 rows)",
        "dataset": "tests/eval_suite/datasets/tiny_data.csv",
        "request": "Train a model on this tiny dataset.",
        "expected_category": "ml_classification",
        "expect_model_artifact": True,
    },
    {
        "id": "tc05_imbalanced",
        "name": "Severely imbalanced target (98% majority class)",
        "dataset": "tests/eval_suite/datasets/imbalanced.csv",
        "request": "Build a fraud detection model. Handle the class imbalance appropriately.",
        "expected_category": "ml_classification",
        "expect_model_artifact": True,
    },
    {
        "id": "tc06_null_target",
        "name": "All-null target column",
        "dataset": "tests/eval_suite/datasets/null_target.csv",
        "request": "Train a model to predict the target column.",
        "expected_category": "ml_classification",
        "expect_model_artifact": False,  # Should fail gracefully
    },
    {
        "id": "tc07_single_value_target",
        "name": "Single-value target (zero variance)",
        "dataset": "tests/eval_suite/datasets/single_value_target.csv",
        "request": "Build a classifier for the target column.",
        "expected_category": "ml_classification",
        "expect_model_artifact": False,  # Should fail gracefully
    },
    {
        "id": "tc08_multiclass",
        "name": "Multi-class classification (10 classes)",
        "dataset": "tests/eval_suite/datasets/multiclass.csv",
        "request": "Build a multi-class classifier to predict class_label from the features.",
        "expected_category": "ml_classification",
        "expect_model_artifact": True,
    },
    {
        "id": "tc09_wide_data",
        "name": "Wide dataset (200 columns)",
        "dataset": "tests/eval_suite/datasets/wide_data.csv",
        "request": "Train a model. There are 200 feature columns and a binary target.",
        "expected_category": "ml_classification",
        "expect_model_artifact": True,
    },
    {
        "id": "tc10_ambiguous_cols",
        "name": "Ambiguous column names and mixed types",
        "dataset": "tests/eval_suite/datasets/ambiguous_columns.csv",
        "request": "Predict the 'result' column from the other features. Some columns have mixed types.",
        "expected_category": "ml_classification",
        "expect_model_artifact": True,
    },
    {
        "id": "tc11_outliers_regression",
        "name": "Regression with extreme outliers",
        "dataset": "tests/eval_suite/datasets/outliers.csv",
        "request": "Build a regression model to predict price. Handle outliers appropriately.",
        "expected_category": "ml_regression",
        "expect_model_artifact": True,
    },
    # ================================================================
    # ML Cases — No Dataset (Synthetic)
    # ================================================================
    {
        "id": "tc12_no_dataset",
        "name": "No dataset at all (synthetic fallback)",
        "dataset": None,
        "request": "Build a churn prediction model. I don't have a dataset, so please generate a realistic synthetic dataset for customer churn.",
        "expected_category": "ml_classification",
        "expect_model_artifact": True,
    },
    # ================================================================
    # Web / App / API Cases
    # ================================================================
    {
        "id": "tc13_vague_request",
        "name": "Vague one-line request",
        "dataset": None,
        "request": "build me an app",
        "expected_category": "unknown",
        "expect_model_artifact": False,
    },
    {
        "id": "tc14_detailed_dashboard",
        "name": "Highly detailed multi-paragraph dashboard request",
        "dataset": None,
        "request": "I need a comprehensive dashboard for monitoring server metrics. It should have a React frontend using Recharts for visualizing CPU, RAM, and Disk I/O. The backend should be a FastAPI server with endpoints for /api/cpu, /api/ram, and /api/disk, returning mock time-series data. Please use dark mode UI.",
        "expected_category": "dashboard",
        "expect_model_artifact": False,
    },
    {
        "id": "tc15_pure_frontend",
        "name": "Pure frontend request (no ML, no backend)",
        "dataset": None,
        "request": "Create a landing page for a SaaS startup using React and Tailwind. It should have a hero section, pricing, and a contact form. Do not build a backend.",
        "expected_category": "web_app",
        "expect_model_artifact": False,
    },
    {
        "id": "tc16_pure_api",
        "name": "Pure API request (no frontend)",
        "dataset": None,
        "request": "Build a REST API using FastAPI that manages a simple to-do list. Include endpoints for GET, POST, PUT, and DELETE. Use an in-memory dictionary for storage. Do not build a frontend.",
        "expected_category": "api",
        "expect_model_artifact": False,
    },
    {
        "id": "tc17_fullstack",
        "name": "Full-stack web app (frontend + backend)",
        "dataset": None,
        "request": "Build a full-stack blog app. FastAPI backend with endpoints for creating and listing blog posts (in-memory storage). React frontend with a form to submit posts and a list to display them.",
        "expected_category": "web_app",
        "expect_model_artifact": False,
    },
    {
        "id": "tc18_3d_visualization",
        "name": "3D visualization request",
        "dataset": None,
        "request": "Create a 3D interactive solar system visualization using Three.js. Each planet should orbit the sun at different speeds. Include zoom and rotation controls.",
        "expected_category": "web_app",
        "expect_model_artifact": False,
    },
    {
        "id": "tc19_ambiguous_ml_or_app",
        "name": "Ambiguous request — could be ML or app",
        "dataset": None,
        "request": "I want to predict house prices.",
        "expected_category": "ml_regression",
        "expect_model_artifact": True,
    },
    {
        "id": "tc20_timeout_stress",
        "name": "Stress test — extremely long prompt",
        "dataset": None,
        "request": (
            "Build a comprehensive enterprise resource planning system with the following modules: "
            "1. User authentication with JWT tokens and role-based access control. "
            "2. Inventory management with CRUD operations and stock level alerts. "
            "3. Order processing pipeline with status tracking. "
            "4. Real-time analytics dashboard with charts for revenue, orders, and inventory. "
            "5. Email notification system for order confirmations. "
            "Use FastAPI for backend, React for frontend, and PostgreSQL for database. "
            "Include comprehensive error handling, input validation, and API documentation."
        ),
        "expected_category": "web_app",
        "expect_model_artifact": False,
    },
]


def _validate_model_artifact() -> bool:
    """Check if a trained model artifact (.pkl, .joblib) exists and is loadable."""
    model_patterns = [
        "generated_apps/models/*.pkl",
        "generated_apps/models/*.joblib",
        "generated_apps/ml_pipeline/*.pkl",
        "generated_apps/ml_pipeline/*.joblib",
    ]
    for pattern in model_patterns:
        files = glob.glob(pattern)
        for f in files:
            try:
                import joblib
                model = joblib.load(f)
                # Verify it has a predict method (sklearn-compatible)
                if hasattr(model, 'predict'):
                    return True
            except Exception:
                try:
                    import pickle
                    with open(f, 'rb') as fh:
                        model = pickle.load(fh)
                    if hasattr(model, 'predict'):
                        return True
                except Exception:
                    continue
    return False


def _cleanup_generated():
    """Remove generated_apps between test cases for isolation."""
    import shutil
    gen_dir = "generated_apps"
    if os.path.exists(gen_dir):
        shutil.rmtree(gen_dir, ignore_errors=True)


async def run_evaluation():
    print("=" * 70)
    print("  AutoPilot-ML Phase 7 Evaluation Harness")
    print(f"  Model: {settings.CODING_MODEL}")
    print(f"  Agentic Mode: {settings.AGENTIC_MODE}")
    print(f"  Test Cases: {len(TEST_CASES)}")
    print("=" * 70)
    
    # Generate test data if missing
    import generate_test_data
    generate_test_data.generate_datasets()
    
    workflow = UnifiedWorkflow(enable_checkpointing=False)
    results = []
    
    for idx, tc in enumerate(TEST_CASES):
        print(f"\n{'-' * 60}")
        print(f"[{idx+1}/{len(TEST_CASES)}] {tc['name']}")
        print(f"  Request: {tc['request'][:80]}...")
        print(f"{'-' * 60}")
        
        # Clean up between cases for isolation
        _cleanup_generated()
        
        start_time = time.time()
        
        try:
            # Run the workflow
            final_state = await workflow.run_async(
                user_request=tc["request"],
                dataset_path=tc["dataset"],
                mode="agent"
            )
            
            duration = time.time() - start_time
            
            # Extract Metrics
            success = final_state.status in ("completed", "partial_success", "completed_with_skipped")
            tokens_used = final_state.workflow_metrics.get("total_tokens", 0)
            
            # Model artifact validation (for ML cases)
            model_valid = None
            if tc.get("expect_model_artifact"):
                model_valid = _validate_model_artifact()
            
            # Category detection accuracy
            category_match = (
                final_state.app_category == tc["expected_category"]
                if tc["expected_category"] != "unknown"
                else True  # Don't penalize vague requests
            )
            
            # Collect quality warnings from data resolution
            quality_warnings = []
            if hasattr(final_state, 'artifacts') and final_state.artifacts:
                quality_warnings = final_state.artifacts.get("data_quality_warnings", [])
            
            result = {
                "id": tc["id"],
                "name": tc["name"],
                "success": success,
                "status": final_state.status,
                "duration_seconds": round(duration, 2),
                "tokens_used": tokens_used,
                "error": final_state.error,
                "category_detected": final_state.app_category,
                "category_expected": tc["expected_category"],
                "category_match": category_match,
                "model_artifact_valid": model_valid,
                "quality_warnings": quality_warnings,
                "execution_summary": final_state.get_execution_summary(),
            }
            
            status_icon = "✅" if success else "❌"
            model_icon = ""
            if model_valid is not None:
                model_icon = " | Model: " + ("✅" if model_valid else "❌")
            cat_icon = "✅" if category_match else "⚠️"
            
            print(f"  {status_icon} {result['status']} ({duration:.1f}s, {tokens_used} tokens) | Category: {cat_icon}{model_icon}")
            if not success:
                print(f"  Error: {final_state.error}")
                
        except Exception as e:
            duration = time.time() - start_time
            result = {
                "id": tc["id"],
                "name": tc["name"],
                "success": False,
                "status": "crash",
                "duration_seconds": round(duration, 2),
                "tokens_used": 0,
                "error": str(e)[:500],
                "category_detected": "unknown",
                "category_expected": tc["expected_category"],
                "category_match": False,
                "model_artifact_valid": None,
                "quality_warnings": [],
                "execution_summary": {},
            }
            print(f"  💥 CRASHED: {str(e)[:200]}")
            
        results.append(result)
        
    # Save Report
    report_path = "tests/eval_suite/eval_report.json"
    os.makedirs("tests/eval_suite", exist_ok=True)
    with open(report_path, "w") as f:
        json.dump(results, f, indent=4, default=str)
        
    # ================================================================
    # Summary
    # ================================================================
    print(f"\n{'=' * 70}")
    print("  EVALUATION SUMMARY")
    print(f"{'=' * 70}")
    
    passes = sum(1 for r in results if r["success"])
    crashes = sum(1 for r in results if r["status"] == "crash")
    category_matches = sum(1 for r in results if r["category_match"])
    model_checks = [r for r in results if r["model_artifact_valid"] is not None]
    model_passes = sum(1 for r in model_checks if r["model_artifact_valid"])
    total_duration = sum(r["duration_seconds"] for r in results)
    total_tokens = sum(r["tokens_used"] for r in results)
    
    print(f"  Pass Rate:      {passes}/{len(TEST_CASES)} ({passes/len(TEST_CASES)*100:.0f}%)")
    print(f"  Crashes:        {crashes}/{len(TEST_CASES)}")
    print(f"  Category Match: {category_matches}/{len(TEST_CASES)} ({category_matches/len(TEST_CASES)*100:.0f}%)")
    if model_checks:
        print(f"  Model Artifact: {model_passes}/{len(model_checks)} ({model_passes/len(model_checks)*100:.0f}%)")
    print(f"  Total Duration: {total_duration:.1f}s")
    print(f"  Total Tokens:   {total_tokens:,}")
    print(f"\n  Report saved to: {report_path}")
    print(f"{'=' * 70}")

if __name__ == "__main__":
    asyncio.run(run_evaluation())
