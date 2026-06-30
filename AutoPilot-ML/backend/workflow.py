"""
Workflow definition using LangGraph for AutoPilot-ML.
"""
import asyncio
from langgraph.graph import StateGraph, START, END
from .shared_state import SharedState
from .agents.project_manager import (
    analyze_request,
    query_memory,
    create_plan,
    handle_error
)
from .agents.prompt_engineer import enhance_prompt
from .logging_config import get_logger

logger = get_logger(__name__)

def build_workflow() -> StateGraph:
    """Build the LangGraph workflow for the planning phase."""
    workflow = StateGraph(SharedState)
    
    # Add nodes
    workflow.add_node("prompt_engineer", enhance_prompt)
    workflow.add_node("analyze", analyze_request)
    workflow.add_node("memory", query_memory)
    workflow.add_node("plan", create_plan)
    workflow.add_node("error_handler", handle_error)
    
    # Define edges
    workflow.add_edge(START, "prompt_engineer")
    workflow.add_edge("prompt_engineer", "analyze")
    workflow.add_edge("analyze", "memory")
    workflow.add_edge("memory", "plan")
    
    # In a fully error-routed graph, we might route based on state.error
    # For this linear resilience phase, handle_error runs at the end to ensure 
    # required fields are present if any previous node caught an exception but didn't fill them.
    workflow.add_edge("plan", "error_handler")
    workflow.add_edge("error_handler", END)
    
    return workflow.compile()

async def run_planning_workflow(user_request: str) -> SharedState:
    """Run the planning workflow asynchronously."""
    logger.info("Starting planning workflow", request=user_request[:50])
    app = build_workflow()
    initial_state = SharedState(user_request=user_request)
    
    # Run graph (in a thread to prevent blocking asyncio event loop, 
    # since nodes have sync code)
    final_state_dict = await asyncio.to_thread(app.invoke, initial_state)
    
    # If using Pydantic BaseModel as state, LangGraph might return a dict or the model
    if isinstance(final_state_dict, dict):
        return SharedState(**final_state_dict)
    return final_state_dict

# === Legacy Compatibility ===

class ProjectManagerWorkflow:
    """Legacy Project Manager Workflow class."""
    def __init__(self):
        self.app = build_workflow()
        
    def run(self, user_request: str) -> SharedState:
        initial_state = SharedState(user_request=user_request)
        final_state = self.app.invoke(initial_state)
        if isinstance(final_state, dict):
            return SharedState(**final_state)
        return final_state