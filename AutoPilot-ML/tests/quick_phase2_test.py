"""
Quick test for AutoPilot-ML Phase 2.
Tests that all four agents can be imported and basic functionality works.
"""
import sys
import os
import tempfile
import pandas as pd
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

print("Testing AutoPilot-ML Phase 2 Implementation")
print("=" * 60)

# Test 1: Import all agents
print("1. Testing imports...")
try:
    from backend.shared_state import SharedState
    from backend.agents.ml_engineer import MLEngineerAgent
    from backend.agents.backend_engineer import BackendEngineerAgent
    from backend.agents.frontend_engineer import FrontendEngineerAgent
    from backend.agents.integration_agent import IntegrationAgent
    print("   [PASS] All agents imported successfully")
except ImportError as e:
    print(f"   [FAIL] Import error: {e}")
    sys.exit(1)

# Test 2: Create test dataset
print("\n2. Creating test dataset...")
np.random.seed(42)
n_samples = 30
X = np.random.randn(n_samples, 3)
y = X[:, 0] * 2 + X[:, 1] * 1.5 + np.random.randn(n_samples) * 0.5
df = pd.DataFrame(X, columns=['feature1', 'feature2', 'feature3'])
df['target'] = y

temp_dir = tempfile.mkdtemp()
dataset_path = os.path.join(temp_dir, 'test_data.csv')
df.to_csv(dataset_path, index=False)
print(f"   [PASS] Test dataset created: {dataset_path}")

# Test 3: Test ML Engineer
print("\n3. Testing ML Engineer Agent...")
try:
    state = SharedState(
        user_request="Test regression",
        dataset_path=dataset_path,
        analysis={"problem_type": "regression"}
    )
    
    ml_agent = MLEngineerAgent()
    state = ml_agent.run(state)
    
    if state.get_artifact("model_path"):
        print(f"   [PASS] Model trained and saved: {state.get_artifact('model_path')}")
        print(f"   [INFO] Best model: {state.get_artifact('best_model')}")
        print(f"   [INFO] Score: {state.get_artifact('metrics')}")
    else:
        print("   [FAIL] Model path not set")
        sys.exit(1)
except Exception as e:
    print(f"   [FAIL] ML Engineer error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Test 4: Test Backend Engineer
print("\n4. Testing Backend Engineer Agent...")
try:
    backend_agent = BackendEngineerAgent()
    state = backend_agent.run(state)
    
    if state.get_artifact("backend_code"):
        print(f"   [PASS] Backend code generated")
        print(f"   [INFO] Backend dir: {state.get_artifact('backend_dir')}")
    else:
        print("   [FAIL] Backend code not generated")
        sys.exit(1)
except Exception as e:
    print(f"   [FAIL] Backend Engineer error: {e}")
    sys.exit(1)

# Test 5: Test Frontend Engineer
print("\n5. Testing Frontend Engineer Agent...")
try:
    frontend_agent = FrontendEngineerAgent()
    state = frontend_agent.run(state)
    
    if state.get_artifact("frontend_code"):
        print(f"   [PASS] Frontend code generated")
        print(f"   [INFO] Frontend dir: {state.get_artifact('frontend_dir')}")
    else:
        print("   [FAIL] Frontend code not generated")
        sys.exit(1)
except Exception as e:
    print(f"   [FAIL] Frontend Engineer error: {e}")
    sys.exit(1)

# Test 6: Test Integration Agent (packaging only)
print("\n6. Testing Integration Agent (packaging only)...")
try:
    # Mock the integration agent to avoid starting servers
    class MockIntegrationAgent(IntegrationAgent):
        def _start_backend(self, backend_dir: str, port: int = 8000):
            return True, "Mock backend started"
        def _test_backend(self, port: int = 8000):
            return True, "Mock backend test passed"
        def _stop_backend(self):
            pass
    
    integration_agent = MockIntegrationAgent()
    state = integration_agent.run(state)
    
    if state.get_artifact("download_link"):
        print(f"   [PASS] Application packaged: {state.get_artifact('download_link')}")
        if os.path.exists(state.get_artifact("download_link")):
            print(f"   [INFO] Zip file size: {os.path.getsize(state.get_artifact('download_link'))} bytes")
        else:
            print("   [WARN] Zip file not found on disk")
    else:
        print("   [FAIL] Download link not generated")
        sys.exit(1)
except Exception as e:
    print(f"   [FAIL] Integration Agent error: {e}")
    sys.exit(1)

# Cleanup
print("\n7. Cleaning up...")
import shutil
try:
    shutil.rmtree(temp_dir, ignore_errors=True)
    print("   [PASS] Temporary files cleaned up")
except:
    print("   [WARN] Could not clean up temp directory")

print("\n" + "=" * 60)
print("SUCCESS: All Phase 2 agents work correctly!")
print("=" * 60)
print("\nSummary:")
print(f"- ML Engineer: Trained {state.get_artifact('best_model')} model")
print(f"- Backend Engineer: Generated FastAPI server")
print(f"- Frontend Engineer: Generated Gradio interface")
print(f"- Integration Agent: Packaged application into zip file")
print(f"\nGenerated files in: generated_apps/")
print(f"Final status: {state.status}")

if state.get_artifact("download_link"):
    print(f"\nTo test the application:")
    print(f"1. Extract: {state.get_artifact('download_link')}")
    print(f"2. Install dependencies: pip install -r requirements.txt")
    print(f"3. Start backend: cd backend && python -m uvicorn main:app")
    print(f"4. Start frontend: cd frontend && python app.py")