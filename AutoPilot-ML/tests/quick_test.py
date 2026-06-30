"""
Quick test for AutoPilot-ML Phase 1 without external dependencies.
Uests mocks for chromadb and sentence-transformers.
"""
import sys
import os
import json
from unittest.mock import MagicMock, patch

# Mock chromadb before importing our modules
sys.modules['chromadb'] = MagicMock()
sys.modules['chromadb.config'] = MagicMock()
sys.modules['chromadb.config.Settings'] = MagicMock()
sys.modules['sentence_transformers'] = MagicMock()
sys.modules['sentence_transformers.SentenceTransformer'] = MagicMock()

# Now import our modules
from backend.shared_state import SharedState
from backend.agents.project_manager import ProjectManagerAgent


def test_shared_state():
    """Test shared state creation."""
    state = SharedState(user_request="Test request")
    assert state.user_request == "Test request"
    assert state.status == "pending"
    print("✓ SharedState test passed")
    return True


def test_project_manager_analysis():
    """Test analysis without memory."""
    with patch('backend.agents.project_manager.VectorMemory') as MockVectorMemory:
        mock_memory = MockVectorMemory.return_value
        mock_memory.retrieve_similar.return_value = []
        agent = ProjectManagerAgent(memory=mock_memory)
        
        analysis = agent.analyze_request("Build a house price predictor")
        assert "problem_type" in analysis
        assert analysis["problem_type"] == "regression"
        print("✓ Project Manager analysis test passed")
        return True


def test_project_manager_plan():
    """Test plan generation."""
    with patch('backend.agents.project_manager.VectorMemory') as MockVectorMemory:
        mock_memory = MockVectorMemory.return_value
        mock_memory.retrieve_similar.return_value = []
        agent = ProjectManagerAgent(memory=mock_memory)
        
        analysis = agent.analyze_request("Build a house price predictor")
        plan = agent.create_plan("Build a house price predictor", analysis, [])
        assert isinstance(plan, list)
        assert len(plan) > 0
        print(f"✓ Plan generation test passed (generated {len(plan)} steps)")
        return True


def test_workflow_mocked():
    """Test workflow with mocked dependencies."""
    with patch('backend.workflow.VectorMemory') as MockVectorMemory:
        mock_memory = MockVectorMemory.return_value
        mock_memory.retrieve_similar.return_value = []
        
        from backend.workflow import create_project_manager_workflow
        workflow = create_project_manager_workflow(mock_memory)
        
        shared_state = workflow.run("Build a car price classifier")
        assert shared_state.status == "plan_created"
        assert shared_state.plan is not None
        print("✓ Workflow test passed")
        return True


def main():
    """Run all quick tests."""
    print("Running quick tests (mocked dependencies)...")
    try:
        test_shared_state()
        test_project_manager_analysis()
        test_project_manager_plan()
        test_workflow_mocked()
        print("\nAll quick tests passed! ✅")
        return 0
    except Exception as e:
        print(f"\nTest failed with error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())