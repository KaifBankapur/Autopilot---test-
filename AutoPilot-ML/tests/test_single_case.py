"""
Test a single test case (Iris classifier) to verify the full pipeline.
"""
import os
import sys
import time
import json
from datetime import datetime

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

try:
    from backend.workflow_supervisor import create_supervisor_workflow
    from backend.shared_state import SharedState
    print("Imported using backend package")
except ImportError:
    from workflow_supervisor import create_supervisor_workflow
    from shared_state import SharedState
    print("Imported using direct module access")

def test_iris_classifier():
    """Test the Iris flower classifier pipeline."""
    print("="*80)
    print("Testing: Build an Iris flower classifier")
    print("="*80)
    
    # Test case details
    request = "Build an Iris flower classifier"
    dataset_path = "data/iris.csv"
    
    if not os.path.exists(dataset_path):
        print(f"ERROR: Dataset not found at {dataset_path}")
        print("Please run create_test_datasets.py first")
        return False
    
    print(f"Request: {request}")
    print(f"Dataset: {dataset_path}")
    print(f"Dataset exists: {os.path.exists(dataset_path)}")
    
    start_time = time.time()
    
    try:
        # Create workflow with fresh memory
        print("\n1. Creating supervisor workflow...")
        workflow = create_supervisor_workflow()
        
        print("2. Running workflow...")
        print("   This may take several minutes as it will:")
        print("   - Plan the project")
        print("   - Train ML model")
        print("   - Generate API code")
        print("   - Create frontend")
        print("   - Test and package the app")
        
        # Run the workflow (with timeout protection)
        state = workflow.run(
            user_request=request,
            dataset_path=dataset_path
        )
        
        build_time = time.time() - start_time
        
        print(f"\n3. Workflow completed in {build_time/60:.2f} minutes")
        print(f"   Status: {state.status}")
        print(f"   Artifacts: {list(state.artifacts.keys()) if state.artifacts else 'None'}")
        
        if state.status == "completed" and state.artifacts:
            print("\n[SUCCESS] Pipeline completed successfully!")
            
            # Check for model metrics
            if "model_metrics" in state.metadata:
                metrics = state.metadata["model_metrics"]
                print(f"   Model accuracy: {metrics.get('accuracy', 'N/A')}")
            
            # Check for generated app
            if "app_zip_path" in state.artifacts:
                print(f"   App packaged at: {state.artifacts['app_zip_path']}")
            
            return True
        else:
            print("\n[FAILURE] Pipeline did not complete successfully")
            print(f"   Error details: {state.metadata.get('error', 'No error details')}")
            return False
            
    except Exception as e:
        print(f"\n[EXCEPTION] Error during workflow execution: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("AutoPilot-ML Single Test Case Verification")
    print(f"Start time: {datetime.now().isoformat()}")
    print()
    
    success = test_iris_classifier()
    
    print("\n" + "="*80)
    if success:
        print("TEST PASSED: The backend system can successfully process a simple ML task.")
        print("This indicates the five-agent pipeline is functional.")
    else:
        print("TEST FAILED: There are issues with the backend system.")
        print("Check the error messages above for details.")
    
    print("="*80)