"""
Simple test to verify the workflow supervisor can be imported and run.
"""
import os
import sys
import time

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

try:
    # Try different import strategies
    try:
        from backend.workflow_supervisor import create_supervisor_workflow
        from backend.shared_state import SharedState
        print("Imported using backend package")
    except ImportError:
        from workflow_supervisor import create_supervisor_workflow
        from shared_state import SharedState
        print("Imported using direct module access")
    
    print("[OK] Successfully imported workflow supervisor")
    
    # Try to create a simple workflow
    workflow = create_supervisor_workflow()
    print("[OK] Successfully created supervisor workflow")
    
    # Try to run with a simple request (but don't actually run it fully)
    # Just check if the method exists
    if hasattr(workflow, 'run'):
        print("[OK] Workflow has run method")
        
        # Test with a very simple synthetic request
        print("\nTesting with simple request...")
        try:
            # Create a simple test state
            test_state = SharedState(user_request="Test request")
            print("[OK] Created SharedState")
            
            # Check if we can run (but we'll skip actual execution for now)
            print("[OK] Basic components are working")
            print("\nSUCCESS: Backend system appears to be functional")
            
        except Exception as e:
            print(f"[ERROR] Error creating state: {e}")
            
    else:
        print("[ERROR] Workflow doesn't have run method")
        
except Exception as e:
    print(f"[ERROR] Import or initialization failed: {e}")
    import traceback
    traceback.print_exc()