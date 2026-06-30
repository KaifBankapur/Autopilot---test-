"""
Test script for AutoPilot-ML Phase 3 features.

Tests the enhanced capabilities:
1. Supervisor orchestration
2. Persistent vector memory
3. Error pattern database
4. Self-improvement loop
5. Complex ML capabilities
"""
import os
import sys
import json
import time
from pathlib import Path

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from memory.vector_memory import VectorMemory
from memory.error_pattern_memory import ErrorPatternMemory
from agents.supervisor import SupervisorAgent
from workflow_supervisor import create_supervisor_workflow
from shared_state import SharedState


def test_vector_memory():
    """Test persistent vector memory."""
    print("\n" + "="*60)
    print("Test 1: Vector Memory")
    print("="*60)
    
    # Create memory instance
    memory = VectorMemory(persist_directory="./memory_data/test")
    
    # Store a test project
    test_request = "Build a house price predictor"
    test_plan = [
        {"name": "analyze", "agent": "project_manager", "description": "Analyze request"},
        {"name": "train", "agent": "ml_engineer", "description": "Train model"}
    ]
    test_metadata = {"problem_type": "regression", "accuracy": 0.85}
    
    memory_id = memory.store_project(
        user_request=test_request,
        plan=test_plan,
        generated_code="print('Hello World')",
        metadata=test_metadata
    )
    
    print(f"Stored project with ID: {memory_id}")
    
    # Retrieve similar projects
    similar = memory.retrieve_similar("Predict car prices", n_results=2)
    print(f"Retrieved {len(similar)} similar projects")
    
    # Print memory statistics
    print(f"Memory collection count: {memory.collection.count()}")
    
    return True


def test_error_pattern_memory():
    """Test error pattern memory with learning."""
    print("\n" + "="*60)
    print("Test 2: Error Pattern Memory")
    print("="*60)
    
    # Create error memory
    error_memory = ErrorPatternMemory(persist_directory="./memory_data/error_patterns_test")
    
    # Test getting pattern for known error
    error_msg = "ModuleNotFoundError: No module named 'fastapi'"
    pattern = error_memory.get_pattern_for_error(error_msg)
    
    if pattern:
        print(f"Found pattern: {pattern.get('description')}")
        print(f"Success count: {pattern.get('success_count')}")
    else:
        print("Pattern not found (unexpected)")
    
    # Add a new error pattern
    new_error = "ConnectionError: Failed to connect to database"
    new_fix = {
        "fix_type": "wait_retry",
        "description": "Wait and retry database connection",
        "service": "database"
    }
    
    pattern_id = error_memory.add_pattern(new_error, new_fix)
    print(f"Added new pattern with ID: {pattern_id}")
    
    # Test retrieval of new pattern
    pattern = error_memory.get_pattern_for_error(new_error)
    if pattern:
        print(f"Retrieved new pattern: {pattern.get('description')}")
    
    # Get statistics
    stats = error_memory.get_statistics()
    print(f"Total patterns: {stats['total_patterns']}")
    print(f"LLM calls saved: {stats['llm_calls_saved']}")
    
    return True


def test_supervisor_agent():
    """Test supervisor agent capabilities."""
    print("\n" + "="*60)
    print("Test 3: Supervisor Agent")
    print("="*60)
    
    # Create supervisor with memory
    memory = VectorMemory()
    supervisor = SupervisorAgent(memory)
    
    # Create a test state
    state = SharedState(user_request="Test regression model")
    state.dataset_path = "test_data.csv"  # Will generate synthetic
    
    # Test plan creation
    plan = supervisor.create_enhanced_plan(state)
    print(f"Created plan with {len(plan)} steps")
    
    # Test plan improvement
    improved_plan = supervisor.improve_plan_based_on_history(plan)
    print(f"Improved plan still has {len(improved_plan)} steps")
    
    # Test execution history analysis (empty at first)
    analysis = supervisor.analyze_execution_performance()
    print(f"Execution analysis: {analysis.get('message', 'No history')}")
    
    return True


def test_supervisor_workflow():
    """Test the complete supervisor workflow."""
    print("\n" + "="*60)
    print("Test 4: Supervisor Workflow")
    print("="*60)
    
    # Create workflow
    workflow = create_supervisor_workflow()
    
    # Run with a simple request
    print("Running workflow with simple request...")
    try:
        state = workflow.run(
            user_request="Build a simple regression model for testing",
            dataset_path=None  # Will generate synthetic data
        )
        
        print(f"Workflow completed with status: {state.status}")
        print(f"Artifacts created: {list(state.artifacts.keys())}")
        
        if "model_path" in state.artifacts:
            print(f"Model saved at: {state.artifacts['model_path']}")
        
        return True
    except Exception as e:
        print(f"Workflow failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_complex_ml_capabilities():
    """Test ML engineer agent with complex dataset simulation."""
    print("\n" + "="*60)
    print("Test 5: Complex ML Capabilities")
    print("="*60)
    
    from agents.ml_engineer import MLEngineerAgent
    
    # Create ML engineer
    ml_agent = MLEngineerAgent()
    
    # Create a test state
    state = SharedState(user_request="Complex regression with hyperparameter tuning")
    
    # Generate a larger synthetic dataset
    import pandas as pd
    import numpy as np
    
    np.random.seed(42)
    n_samples = 5000
    n_features = 20
    
    # Create dataset with missing values and mixed types
    X = np.random.randn(n_samples, n_features) * 10 + 5
    
    # Add missing values (5%)
    mask = np.random.rand(*X.shape) < 0.05
    X[mask] = np.nan
    
    # Create target
    coefficients = np.random.randn(n_features)
    y = X.dot(coefficients) + np.random.randn(n_samples) * 2
    
    # Create DataFrame with feature names
    feature_cols = [f'feature_{i+1}' for i in range(n_features)]
    df = pd.DataFrame(X, columns=feature_cols)
    df['target'] = y
    
    # Add categorical column
    df['category'] = np.random.choice(['A', 'B', 'C', 'D'], size=n_samples)
    
    # Save to CSV
    dataset_path = "test_complex_data.csv"
    df.to_csv(dataset_path, index=False)
    
    print(f"Created complex dataset: {dataset_path}")
    print(f"Shape: {df.shape}, Missing values: {df.isnull().sum().sum()}")
    print(f"Columns: {list(df.columns)}")
    
    # Test ML engineer with this dataset
    state.dataset_path = dataset_path
    state.analysis = {"problem_type": "regression"}
    
    try:
        # This would normally be called by supervisor
        print("Testing ML engineer with complex dataset...")
        
        # Load dataset
        df_loaded = ml_agent._load_dataset(dataset_path)
        print(f"Loaded dataset shape: {df_loaded.shape}")
        
        # Inspect data
        insights = ml_agent._inspect_data(df_loaded)
        print(f"Data insights - Numeric columns: {len(insights['numeric_columns'])}, "
              f"Categorical columns: {len(insights['categorical_columns'])}")
        
        # Clean up
        os.remove(dataset_path)
        print("Test dataset cleaned up")
        
        return True
    except Exception as e:
        print(f"Complex ML test failed: {e}")
        import traceback
        traceback.print_exc()
        
        # Clean up on error
        if os.path.exists(dataset_path):
            os.remove(dataset_path)
        
        return False


def test_self_improvement():
    """Test self-improvement loop."""
    print("\n" + "="*60)
    print("Test 6: Self-Improvement Loop")
    print("="*60)
    
    from agents.supervisor import SupervisorAgent
    
    supervisor = SupervisorAgent()
    
    # Simulate some execution history
    supervisor.execution_history = [
        {"agent": "ml_engineer", "success": True, "attempt": 1},
        {"agent": "ml_engineer", "success": False, "attempt": 2, "error": "MemoryError"},
        {"agent": "backend_engineer", "success": True, "attempt": 1},
        {"agent": "backend_engineer", "success": False, "attempt": 1, "error": "Port in use"},
    ]
    
    # Analyze performance
    analysis = supervisor.analyze_execution_performance()
    
    print(f"Total executions: {analysis['total_executions']}")
    print(f"Success rate: {analysis['success_rate']:.1%}")
    
    if 'agent_statistics' in analysis:
        for agent, stats in analysis['agent_statistics'].items():
            print(f"  {agent}: {stats['success']}/{stats['total']} successes")
    
    if 'improvement_suggestions' in analysis and analysis['improvement_suggestions']:
        print("\nImprovement suggestions:")
        for suggestion in analysis['improvement_suggestions']:
            print(f"  • {suggestion}")
    
    # Test plan improvement
    test_plan = [
        {"agent": "ml_engineer", "name": "train_model", "max_retries": 3},
        {"agent": "backend_engineer", "name": "create_api", "max_retries": 2},
    ]
    
    improved_plan = supervisor.improve_plan_based_on_history(test_plan)
    print(f"\nOriginal plan retries: {test_plan[0]['max_retries']}, {test_plan[1]['max_retries']}")
    print(f"Improved plan retries: {improved_plan[0]['max_retries']}, {improved_plan[1]['max_retries']}")
    
    return True


def main():
    """Run all Phase 3 tests."""
    print("AutoPilot-ML Phase 3 Test Suite")
    print("="*60)
    
    tests = [
        ("Vector Memory", test_vector_memory),
        ("Error Pattern Memory", test_error_pattern_memory),
        ("Supervisor Agent", test_supervisor_agent),
        ("Supervisor Workflow", test_supervisor_workflow),
        ("Complex ML Capabilities", test_complex_ml_capabilities),
        ("Self-Improvement Loop", test_self_improvement),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            print(f"\nRunning: {test_name}")
            success = test_func()
            results.append((test_name, success))
            print(f"✓ {test_name}: {'PASSED' if success else 'FAILED'}")
        except Exception as e:
            print(f"✗ {test_name}: ERROR - {e}")
            import traceback
            traceback.print_exc()
            results.append((test_name, False))
    
    # Print summary
    print("\n" + "="*60)
    print("Test Summary")
    print("="*60)
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for test_name, success in results:
        status = "✓ PASS" if success else "✗ FAIL"
        print(f"{status}: {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed ({passed/total*100:.0f}%)")
    
    # Clean up test directories
    import shutil
    test_dirs = ["./memory_data/test", "./memory_data/error_patterns_test"]
    for dir_path in test_dirs:
        if os.path.exists(dir_path):
            shutil.rmtree(dir_path, ignore_errors=True)
    
    return passed == total


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)