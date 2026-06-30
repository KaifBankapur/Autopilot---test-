"""
Simple test script for AutoPilot-ML Phase 2 components.
Tests the four specialized agents without the langgraph workflow.
"""
import sys
import os
import tempfile
import pandas as pd
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.shared_state import SharedState
from backend.agents.ml_engineer import MLEngineerAgent
from backend.agents.backend_engineer import BackendEngineerAgent
from backend.agents.frontend_engineer import FrontendEngineerAgent


def create_test_dataset():
    """Create a test dataset for ML training."""
    # Create a simple regression dataset
    np.random.seed(42)
    n_samples = 50
    X = np.random.randn(n_samples, 3) * 10 + 5
    y = X[:, 0] * 2 + X[:, 1] * 1.5 + X[:, 2] * 0.5 + np.random.randn(n_samples) * 2
    
    df = pd.DataFrame(X, columns=['feature1', 'feature2', 'feature3'])
    df['target'] = y
    
    # Save to temporary file
    temp_dir = tempfile.mkdtemp()
    dataset_path = os.path.join(temp_dir, 'test_data.csv')
    df.to_csv(dataset_path, index=False)
    
    return dataset_path, temp_dir


def test_ml_engineer_simple():
    """Test ML Engineer Agent."""
    print("Testing ML Engineer Agent...")
    
    # Create test dataset
    dataset_path, temp_dir = create_test_dataset()
    
    try:
        # Create state
        state = SharedState(
            user_request="Test regression model",
            dataset_path=dataset_path,
            analysis={"problem_type": "regression"}
        )
        
        # Run ML Engineer
        agent = MLEngineerAgent()
        state = agent.run(state)
        
        # Check artifacts
        assert state.get_artifact("model_path") is not None, "Model path should be set"
        assert state.get_artifact("input_columns") is not None, "Input columns should be set"
        assert state.get_artifact("target_column") == "target", f"Target column should be 'target', got {state.get_artifact('target_column')}"
        assert state.get_artifact("metrics") is not None, "Metrics should be set"
        
        print(f"  [OK] Model trained: {state.get_artifact('model_path')}")
        print(f"  [OK] Input columns: {state.get_artifact('input_columns')}")
        print(f"  [OK] Metrics: {state.get_artifact('metrics')}")
        
        return state
        
    finally:
        # Clean up
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)


def test_backend_engineer_simple():
    """Test Backend Engineer Agent."""
    print("\nTesting Backend Engineer Agent...")
    
    # First run ML Engineer to get a model
    ml_state = test_ml_engineer_simple()
    
    try:
        # Run Backend Engineer
        agent = BackendEngineerAgent()
        state = agent.run(ml_state)
        
        # Check artifacts
        assert state.get_artifact("backend_code") is not None, "Backend code should be generated"
        assert state.get_artifact("backend_dir") is not None, "Backend directory should be set"
        assert os.path.exists(state.get_artifact("backend_dir")), "Backend directory should exist"
        
        # Check generated files
        backend_dir = state.get_artifact("backend_dir")
        assert os.path.exists(os.path.join(backend_dir, "main.py")), "main.py should exist"
        assert os.path.exists(os.path.join(backend_dir, "requirements.txt")), "requirements.txt should exist"
        
        print(f"  [OK] Backend generated in: {backend_dir}")
        
        # Read and check the generated code
        with open(os.path.join(backend_dir, "main.py"), 'r') as f:
            code = f.read()
            assert "FastAPI" in code, "Generated code should contain FastAPI"
            assert "/predict" in code, "Generated code should have /predict endpoint"
        
        print(f"  [OK] FastAPI code generated correctly")
        
        return state
        
    except Exception as e:
        print(f"  [ERROR] Backend Engineer test failed: {e}")
        raise


def test_frontend_engineer_simple():
    """Test Frontend Engineer Agent."""
    print("\nTesting Frontend Engineer Agent...")
    
    # First run Backend Engineer
    backend_state = test_backend_engineer_simple()
    
    try:
        # Run Frontend Engineer
        agent = FrontendEngineerAgent()
        state = agent.run(backend_state)
        
        # Check artifacts
        assert state.get_artifact("frontend_code") is not None, "Frontend code should be generated"
        assert state.get_artifact("frontend_dir") is not None, "Frontend directory should be set"
        assert os.path.exists(state.get_artifact("frontend_dir")), "Frontend directory should exist"
        
        # Check generated files
        frontend_dir = state.get_artifact("frontend_dir")
        assert os.path.exists(os.path.join(frontend_dir, "app.py")), "app.py should exist"
        assert os.path.exists(os.path.join(frontend_dir, "requirements.txt")), "requirements.txt should exist"
        
        print(f"  ✓ Frontend generated in: {frontend_dir}")
        
        # Read and check the generated code
        with open(os.path.join(frontend_dir, "app.py"), 'r') as f:
            code = f.read()
            assert "gradio" in code.lower(), "Generated code should contain gradio"
            assert "predict" in code.lower(), "Generated code should have predict function"
        
        print(f"  ✓ Gradio code generated correctly")
        
        return state
        
    except Exception as e:
        print(f"  ✗ Frontend Engineer test failed: {e}")
        raise


def test_integration_agent_simple():
    """Test Integration Agent (packaging only, no server start)."""
    print("\nTesting Integration Agent (packaging only)...")
    
    # First run Frontend Engineer
    frontend_state = test_frontend_engineer_simple()
    
    try:
        # Import here to avoid circular imports
        from backend.agents.integration_agent import IntegrationAgent
        
        # Create a mock integration agent that doesn't start servers
        class MockIntegrationAgent(IntegrationAgent):
            def _start_backend(self, backend_dir: str, port: int = 8000):
                # Don't actually start backend for testing
                return True, "Mock backend started"
            
            def _test_backend(self, port: int = 8000):
                # Don't actually test backend for testing
                return True, "Mock backend test passed"
            
            def _stop_backend(self):
                # Nothing to stop
                pass
        
        # Run Integration Agent
        agent = MockIntegrationAgent()
        state = agent.run(frontend_state)
        
        # Check artifacts
        assert state.get_artifact("download_link") is not None, "Download link should be generated"
        assert state.get_artifact("download_link").endswith(".zip"), "Download link should be a zip file"
        
        print(f"  ✓ Application packaged: {state.get_artifact('download_link')}")
        
        # Check if zip file exists
        zip_path = state.get_artifact("download_link")
        assert os.path.exists(zip_path), f"Zip file should exist at {zip_path}"
        
        print(f"  ✓ Zip file created successfully")
        
        return state
        
    except Exception as e:
        print(f"  ✗ Integration Agent test failed: {e}")
        raise


def run_simple_tests():
    """Run all simple Phase 2 tests."""
    print("=" * 60)
    print("AutoPilot-ML Phase 2 Simple Tests")
    print("=" * 60)
    print("Testing agents without langgraph workflow...")
    
    try:
        # Test all agents in sequence
        test_ml_engineer_simple()
        print("\n✓ ML Engineer test passed")
        
        test_backend_engineer_simple()
        print("\n✓ Backend Engineer test passed")
        
        test_frontend_engineer_simple()
        print("\n✓ Frontend Engineer test passed")
        
        test_integration_agent_simple()
        print("\n✓ Integration Agent test passed")
        
        print("\n" + "=" * 60)
        print("All Phase 2 simple tests passed! ✅")
        print("=" * 60)
        
        # Clean up generated files
        print("\nCleaning up generated files...")
        import shutil
        if os.path.exists("generated_apps"):
            shutil.rmtree("generated_apps", ignore_errors=True)
            print("Cleaned up generated_apps directory")
        
        return True
        
    except Exception as e:
        print(f"\n✗ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = run_simple_tests()
    sys.exit(0 if success else 1)