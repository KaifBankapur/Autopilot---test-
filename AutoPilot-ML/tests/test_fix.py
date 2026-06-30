#!/usr/bin/env python3
"""
Quick test to verify dataset_available dependency fix and ML agent accuracy.
"""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

# Try different import strategies
try:
    # First try: import as module from backend package
    from backend.workflow_supervisor import create_supervisor_workflow
    from backend.shared_state import SharedState
    from backend.memory.vector_memory import VectorMemory
    from backend.memory.error_pattern_memory import ErrorPatternMemory
    print("Imported using backend package")
except ImportError:
    # Fallback: import directly (for when backend is not a package)
    from workflow_supervisor import create_supervisor_workflow
    from shared_state import SharedState
    from memory.vector_memory import VectorMemory
    from memory.error_pattern_memory import ErrorPatternMemory
    print("Imported using direct module access")

def test_iris():
    print("Testing Iris flower classifier...")
    # Create fresh memory
    memory = VectorMemory(persist_directory="./memory_data/test_fix")
    error_memory = ErrorPatternMemory(persist_directory="./memory_data/error_patterns_test_fix")
    workflow = create_supervisor_workflow(memory, error_memory)
    
    # Run workflow
    state = workflow.run(
        user_request="Build an Iris flower classifier",
        dataset_path="data/iris.csv"
    )
    
    print(f"Workflow status: {state.status}")
    print(f"Artifacts keys: {list(state.artifacts.keys())}")
    if 'metrics' in state.artifacts:
        print(f"Model metrics: {state.artifacts['metrics']}")
    if 'dataset_available' in state.artifacts:
        print(f"Dataset available: {state.artifacts['dataset_available']}")
    
    # Check if model trained
    if 'model_path' in state.artifacts:
        print(f"Model saved at: {state.artifacts['model_path']}")
        # Load and evaluate accuracy
        import pickle
        with open(state.artifacts['model_path'], 'rb') as f:
            data = pickle.load(f)
            print(f"Model type: {type(data['model'])}")
            print(f"Problem type: {data['problem_type']}")
    
    # Determine success
    if state.status == 'completed' and 'model_path' in state.artifacts:
        print("SUCCESS: ML agent trained a model.")
        # Check accuracy
        if 'metrics' in state.artifacts:
            acc = state.artifacts['metrics'].get('accuracy', 0)
            if acc >= 0.95:
                print(f"✓ Accuracy {acc:.2%} meets target >95%")
                return True
            else:
                print(f"✗ Accuracy {acc:.2%} below target >95%")
                return False
        else:
            print("? No metrics found")
            return False
    else:
        print(f"FAILED: status {state.status}, artifacts {state.artifacts}")
        return False

if __name__ == '__main__':
    success = test_iris()
    sys.exit(0 if success else 1)