"""
Test script for AutoPilot-ML Phase 1 components.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.memory.vector_memory import VectorMemory
from backend.agents.project_manager import ProjectManagerAgent
from backend.workflow import create_project_manager_workflow
from backend.shared_state import SharedState


def test_vector_memory():
    """Test vector memory store and retrieve."""
    print("Testing Vector Memory...")
    memory = VectorMemory(persist_directory="./memory_data_test")
    memory.clear_memory()
    
    # Store a dummy project
    dummy_plan = [
        {"name": "data_prep", "agent": "ml", "description": "Prepare data"}
    ]
    doc_id = memory.store_project(
        user_request="Build a house price predictor",
        plan=dummy_plan,
        generated_code="print('hello')",
        metadata={"problem_type": "regression"}
    )
    print(f"  Stored project with ID: {doc_id}")
    
    # Retrieve similar
    similar = memory.retrieve_similar("Predict house prices", n_results=1)
    print(f"  Retrieved {len(similar)} similar projects")
    if similar:
        print(f"  First similar request: {similar[0]['user_request']}")
    
    # Clean up
    memory.clear_memory()
    print("  Vector memory test passed.\n")
    return True


def test_project_manager_agent():
    """Test Project Manager Agent analysis and planning."""
    print("Testing Project Manager Agent...")
    agent = ProjectManagerAgent()
    
    # Test analysis
    analysis = agent.analyze_request("Build a house price predictor with a web form")
    print(f"  Analysis: {analysis}")
    
    # Test memory query (empty memory)
    similar = agent.query_memory("Build a house price predictor")
    print(f"  Memory results (empty): {len(similar)}")
    
    # Test plan creation
    plan = agent.create_plan(
        "Build a house price predictor",
        analysis,
        []
    )
    print(f"  Generated plan with {len(plan)} steps")
    for step in plan:
        print(f"    - {step['name']}: {step['description']}")
    
    print("  Project Manager Agent test passed.\n")
    return True


def test_workflow():
    """Test the LangGraph workflow."""
    print("Testing Workflow...")
    workflow = create_project_manager_workflow()
    
    shared_state = workflow.run("Build a car price classifier")
    print(f"  Final status: {shared_state.status}")
    print(f"  Plan steps: {len(shared_state.plan)}")
    print(f"  Analysis problem_type: {shared_state.analysis.get('problem_type')}")
    
    print("  Workflow test passed.\n")
    return True


def test_shared_state():
    """Test shared state serialization."""
    print("Testing Shared State...")
    state = SharedState(user_request="Test request")
    state.analysis = {"problem_type": "classification"}
    state.plan = [{"name": "test", "agent": "ml"}]
    
    # Convert to dict
    state_dict = state.model_dump()
    print(f"  State dict keys: {list(state_dict.keys())}")
    
    # Recreate from dict
    state2 = SharedState(**state_dict)
    assert state2.user_request == "Test request"
    print("  Shared state test passed.\n")
    return True


def main():
    """Run all tests."""
    print("=" * 60)
    print("AutoPilot-ML Phase 1 Tests")
    print("=" * 60)
    
    try:
        test_vector_memory()
        test_project_manager_agent()
        test_shared_state()
        test_workflow()
        
        print("All tests passed! ✅")
        return 0
    except Exception as e:
        print(f"Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())