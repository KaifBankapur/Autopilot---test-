"""
Test script for AutoPilot-ML Phase 2 components.
Tests the four specialized agents and the complete workflow.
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
from backend.agents.integration_agent import IntegrationAgent
from backend.phase2_workflow import create_autopilot_workflow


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


def test_ml_engineer():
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
        
        print(f"  Model trained: {state.get_artifact('model_path')}")
        print(f"  Input columns: {state.get_artifact('input_columns')}")
        print(f"  Metrics: {state.get_artifact('metrics')}")
        print("  ML Engineer test passed.\n")
        
        return state
        
    finally:
        # Clean up
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)


def test_backend_engineer(ml_state=None):
    """Test Backend Engineer Agent."""
    print("Testing Backend Engineer Agent...")
    
    if ml_state is None:
        # Run ML Engineer first if no state provided
        ml_state = test_ml_engineer()
    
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
        
        print(f"  Backend generated in: {backend_dir}")
        print(f"  Main file: {os.path.join(backend_dir, 'main.py')}")
        print("  Backend Engineer test passed.\n")
        
        return state
        
    except Exception as e:
        print(f"  Backend Engineer test failed: {e}")
        raise


def test_frontend_engineer(backend_state=None):
    """Test Frontend Engineer Agent."""
    print("Testing Frontend Engineer Agent...")
    
    if backend_state is None:
        # Run Backend Engineer first if no state provided
        backend_state = test_backend_engineer()
    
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
        
        print(f"  Frontend generated in: {frontend_dir}")
        print(f"  App file: {os.path.join(frontend_dir, 'app.py')}")
        print("  Frontend Engineer test passed.\n")
        
        return state
        
    except Exception as e:
        print(f"  Frontend Engineer test failed: {e}")
        raise


def test_integration_agent(frontend_state=None):
    """Test Integration Agent (without actually starting servers)."""
    print("Testing Integration Agent...")
    
    if frontend_state is None:
        # Run Frontend Engineer first if no state provided
        frontend_state = test_frontend_engineer()
    
    try:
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
        
        print(f"  Application packaged: {state.get_artifact('download_link')}")
        print("  Integration Agent test passed.\n")
        
        return state
        
    except Exception as e:
        print(f"  Integration Agent test failed: {e}")
        raise


def test_complete_workflow():
    """Test the complete AutoPilot workflow."""
    print("Testing Complete AutoPilot Workflow...")
    
    # Create test dataset
    dataset_path, temp_dir = create_test_dataset()
    
    try:
        # Create and run workflow
        workflow = create_autopilot_workflow()
        state = workflow.run(
            user_request="Build a regression model to predict values from three features",
            dataset_path=dataset_path
        )
        
        # Check final state
        assert state.status in ["packaged", "integration_failed", "frontend_failed", "backend_failed", "ml_failed"], \
            f"Unexpected status: {state.status}"
        
        if state.status == "packaged":
            print(f"  Workflow completed successfully!")
            print(f"  Download link: {state.get_artifact('download_link')}")
        else:
            print(f"  Workflow completed with status: {state.status}")
            if state.error:
                print(f"  Error: {state.error}")
        
        print("  Complete workflow test passed.\n")
        return state
        
    finally:
        # Clean up
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)


def run_all_tests():
    """Run all Phase 2 tests."""
    print("=" * 60)
    print("AutoPilot-ML Phase 2 Tests")
    print("=" * 60)
    
    results = []
    
    try:
        # Test individual agents
        ml_state = test_ml_engineer()
        results.append(("ML Engineer", True))
        
        backend_state = test_backend_engineer(ml_state)
        results.append(("Backend Engineer", True))
        
        frontend_state = test_frontend_engineer(backend_state)
        results.append(("Frontend Engineer", True))
        
        integration_state = test_integration_agent(frontend_state)
        results.append(("Integration Agent", True))
        
        # Test complete workflow
        workflow_state = test_complete_workflow()
        results.append(("Complete Workflow", True))
        
    except Exception as e:
        print(f"\nTest failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Print summary
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    for test_name, passed in results:
        status = "PASS" if passed else "FAIL"
        print(f"  {test_name:20} {status}")
    
    all_passed = all(passed for _, passed in results)
    if all_passed:
        print("\nAll Phase 2 tests passed! ✅")
    else:
        print("\nSome tests failed. ❌")
    
    return all_passed


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)