"""
Supervisor Workflow for AutoPilot-ML Phase 3.

Implements the dynamic supervisor orchestration using LangGraph.
This workflow coordinates all agents and integrates memory storage.
"""
from typing import Dict, Any, TypedDict, List
from langgraph.graph import StateGraph, END
from .shared_state import SharedState
from .agents.supervisor import SupervisorAgent
from .memory.vector_memory import VectorMemory
from .memory.error_pattern_memory import ErrorPatternMemory


class SupervisorState(TypedDict):
    """State for the Supervisor workflow."""
    shared_state: SharedState
    memory_id: str
    error_patterns_learned: List[str]


class SupervisorWorkflow:
    """Workflow that orchestrates the Supervisor and all specialized agents."""
    
    def __init__(self, memory: VectorMemory = None, error_memory: ErrorPatternMemory = None):
        """
        Initialize the Supervisor workflow.
        
        Args:
            memory: VectorMemory instance for project memory.
            error_memory: ErrorPatternMemory instance for error patterns.
        """
        self.memory = memory or VectorMemory()
        self.error_memory = error_memory or ErrorPatternMemory()
        self.supervisor = SupervisorAgent(self.memory)
        self.graph = self._build_graph()
    
    def _build_graph(self):
        """Build the LangGraph graph for supervisor orchestration."""
        # Create a new graph
        workflow = StateGraph(SupervisorState)
        
        # Add nodes for each phase
        workflow.add_node("initialize", self._initialize_node)
        workflow.add_node("create_plan", self._create_plan_node)
        workflow.add_node("execute_plan", self._execute_plan_node)
        workflow.add_node("store_in_memory", self._store_in_memory_node)
        workflow.add_node("learn_from_execution", self._learn_from_execution_node)
        workflow.add_node("finalize", self._finalize_node)
        
        # Add edges to define workflow
        workflow.set_entry_point("initialize")
        workflow.add_edge("initialize", "create_plan")
        workflow.add_edge("create_plan", "execute_plan")
        workflow.add_edge("execute_plan", "store_in_memory")
        workflow.add_edge("store_in_memory", "learn_from_execution")
        workflow.add_edge("learn_from_execution", "finalize")
        workflow.add_edge("finalize", END)
        
        # Add conditional edges for error handling
        workflow.add_conditional_edges(
            "execute_plan",
            self._check_execution_success,
            {
                "success": "store_in_memory",
                "partial_success": "store_in_memory",
                "failed": "finalize"
            }
        )
        
        return workflow.compile()
    
    def _initialize_node(self, state: SupervisorState) -> SupervisorState:
        """Node that initializes the workflow."""
        shared_state = state["shared_state"]
        print("=" * 60)
        print("Supervisor Workflow: Initializing")
        print(f"User request: {shared_state.user_request}")
        print("=" * 60)
        
        # Initialize error pattern memory in integration agent
        if hasattr(self.supervisor, 'integration_agent'):
            self.supervisor.integration_agent.error_memory = self.error_memory
        
        # If dataset path is provided, add dataset_available artifact
        if shared_state.dataset_path:
            import os
            if os.path.exists(shared_state.dataset_path):
                shared_state.artifacts["dataset_available"] = True
                shared_state.outputs["dataset_available"] = True
                print(f"Dataset available at: {shared_state.dataset_path}")
            else:
                print(f"Warning: Dataset path {shared_state.dataset_path} does not exist")
                # Still add it but with False value
                shared_state.artifacts["dataset_available"] = False
                shared_state.outputs["dataset_available"] = False
        else:
            print("No dataset path provided")
            # Still add dataset_available as False for dependency checking
            shared_state.artifacts["dataset_available"] = False
            shared_state.outputs["dataset_available"] = False
        
        return {"shared_state": shared_state, "memory_id": "", "error_patterns_learned": []}
    
    def _create_plan_node(self, state: SupervisorState) -> SupervisorState:
        """Node that creates the enhanced plan using memory."""
        shared_state = state["shared_state"]
        print("\nSupervisor Workflow: Creating enhanced plan")
        
        # Create enhanced plan with memory retrieval
        shared_state.plan = self.supervisor.create_enhanced_plan(shared_state)
        
        # Improve plan based on execution history
        shared_state.plan = self.supervisor.improve_plan_based_on_history(shared_state.plan)
        
        print(f"Created plan with {len(shared_state.plan)} steps")
        for i, step in enumerate(shared_state.plan):
            print(f"  {i+1}. {step.get('name')} - {step.get('agent')}")
        
        return {"shared_state": shared_state, "memory_id": state["memory_id"], 
                "error_patterns_learned": state["error_patterns_learned"]}
    
    def _execute_plan_node(self, state: SupervisorState) -> SupervisorState:
        """Node that executes the plan using supervisor."""
        shared_state = state["shared_state"]
        print("\nSupervisor Workflow: Executing plan")
        
        # Execute the plan
        shared_state = self.supervisor.execute_plan(shared_state)
        
        return {"shared_state": shared_state, "memory_id": state["memory_id"], 
                "error_patterns_learned": state["error_patterns_learned"]}
    
    def _check_execution_success(self, state: SupervisorState) -> str:
        """Check if execution was successful."""
        shared_state = state["shared_state"]
        
        if shared_state.status == "completed":
            return "success"
        elif shared_state.status == "partial_success" or shared_state.status == "completed_with_skipped":
            return "partial_success"
        else:
            return "failed"
    
    def _store_in_memory_node(self, state: SupervisorState) -> SupervisorState:
        """Node that stores the completed project in vector memory."""
        shared_state = state["shared_state"]
        print("\nSupervisor Workflow: Storing project in memory")
        
        # Only store successful or partially successful projects
        if shared_state.status in ["completed", "partial_success", "completed_with_skipped"]:
            memory_id = self.supervisor.store_project_in_memory(shared_state)
            return {"shared_state": shared_state, "memory_id": memory_id, 
                    "error_patterns_learned": state["error_patterns_learned"]}
        else:
            print("Project not stored in memory due to failure")
            return {"shared_state": shared_state, "memory_id": "", 
                    "error_patterns_learned": state["error_patterns_learned"]}
    
    def _learn_from_execution_node(self, state: SupervisorState) -> SupervisorState:
        """Node that learns from execution and updates error patterns."""
        shared_state = state["shared_state"]
        print("\nSupervisor Workflow: Learning from execution")
        
        # Learn from execution (performance analysis)
        self.supervisor.learn_from_execution(shared_state)
        
        # Extract error patterns from execution history
        error_patterns_learned = []
        for entry in self.supervisor.execution_history:
            if not entry.get("success", False) and "error" in entry:
                error_msg = entry["error"]
                # Check if error pattern already exists
                pattern_data = self.error_memory.get_pattern_for_error(error_msg)
                if not pattern_data:
                    # Learn new error pattern (simplified - in real implementation would need fix)
                    error_sig = error_msg.split('\n')[0].strip()
                    fix_info = {
                        "fix_type": "unknown",
                        "description": f"Auto-learned fix for: {error_sig[:50]}",
                        "learned_from": "supervisor_workflow"
                    }
                    pattern_id = self.error_memory.add_pattern(error_sig, fix_info)
                    error_patterns_learned.append(pattern_id)
        
        print(f"Learned {len(error_patterns_learned)} new error patterns")
        
        return {"shared_state": shared_state, "memory_id": state["memory_id"], 
                "error_patterns_learned": error_patterns_learned}
    
    def _finalize_node(self, state: SupervisorState) -> SupervisorState:
        """Node that finalizes the workflow and prepares output."""
        shared_state = state["shared_state"]
        print("\nSupervisor Workflow: Finalizing")
        
        # Add workflow metadata
        shared_state.metadata["workflow_completed"] = True
        shared_state.metadata["memory_id"] = state["memory_id"]
        shared_state.metadata["error_patterns_learned"] = state["error_patterns_learned"]
        shared_state.metadata["supervisor_version"] = "phase3"
        
        # Print summary
        print("=" * 60)
        print("Supervisor Workflow: Complete")
        print(f"Status: {shared_state.status}")
        print(f"Memory ID: {state['memory_id']}")
        print(f"Error patterns learned: {len(state['error_patterns_learned'])}")
        print("=" * 60)
        
        return {"shared_state": shared_state, "memory_id": state["memory_id"], 
                "error_patterns_learned": state["error_patterns_learned"]}
    
    def run(self, user_request: str, dataset_path: str = None) -> SharedState:
        """
        Run the supervisor workflow on a user request.
        
        Args:
            user_request: The user's request in plain English.
            dataset_path: Optional path to dataset file.
            
        Returns:
            The final shared state with all artifacts.
        """
        # Initialize shared state
        initial_state = SharedState(user_request=user_request)
        if dataset_path:
            initial_state.dataset_path = dataset_path
        
        # Run the graph
        result = self.graph.invoke({
            "shared_state": initial_state,
            "memory_id": "",
            "error_patterns_learned": []
        })
        
        return result["shared_state"]


# Simplified version for direct use
def create_supervisor_workflow(memory=None, error_memory=None):
    """Factory function to create a Supervisor workflow."""
    return SupervisorWorkflow(memory, error_memory)