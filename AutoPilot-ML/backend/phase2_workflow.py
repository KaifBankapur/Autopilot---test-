"""
Phase 2 Workflow for AutoPilot-ML.

Orchestrates the execution of all four specialized agents asynchronously.
"""
import asyncio
from typing import Dict, Any, TypedDict
from langgraph.graph import StateGraph, END
from .shared_state import SharedState
from .agents.project_manager import ProjectManagerAgent
from .agents.ml_engineer import MLEngineerAgent
from .agents.backend_engineer import BackendEngineerAgent
from .agents.frontend_engineer import FrontendEngineerAgent
from .agents.integration_agent import IntegrationAgent
from .logging_config import get_logger

logger = get_logger(__name__)

class AutoPilotState(TypedDict):
    """State for the complete AutoPilot-ML workflow."""
    shared_state: SharedState

class AutoPilotWorkflow:
    """Complete asynchronous workflow that orchestrates all execution agents."""
    
    def __init__(self, memory=None):
        self.project_manager = ProjectManagerAgent(memory)
        self.ml_engineer = MLEngineerAgent()
        self.backend_engineer = BackendEngineerAgent()
        self.frontend_engineer = FrontendEngineerAgent()
        self.integration_agent = IntegrationAgent()
        self.graph = self._build_graph()
    
    def _build_graph(self):
        """Build the LangGraph graph for the complete workflow."""
        workflow = StateGraph(AutoPilotState)
        
        # Add nodes
        workflow.add_node("project_manager", self._project_manager_node)
        workflow.add_node("ml_engineer", self._ml_engineer_node)
        workflow.add_node("backend_engineer", self._backend_engineer_node)
        workflow.add_node("frontend_engineer", self._frontend_engineer_node)
        workflow.add_node("integration_agent", self._integration_agent_node)
        
        workflow.add_edge("project_manager", "ml_engineer")
        workflow.add_edge("ml_engineer", "backend_engineer")
        workflow.add_edge("backend_engineer", "frontend_engineer")
        workflow.add_edge("frontend_engineer", "integration_agent")
        workflow.add_edge("integration_agent", END)
        
        workflow.set_entry_point("project_manager")
        return workflow.compile()
    
    async def _project_manager_node(self, state: AutoPilotState) -> AutoPilotState:
        logger.info("Executing Phase 1: Project Manager")
        shared_state = state["shared_state"]
        shared_state = await asyncio.to_thread(self.project_manager.run, shared_state)
        return {"shared_state": shared_state}
    
    async def _ml_engineer_node(self, state: AutoPilotState) -> AutoPilotState:
        logger.info("Executing Phase 2: ML Engineer")
        shared_state = state["shared_state"]
        
        plan = shared_state.plan or []
        ml_steps = [step for step in plan if step.get("agent") in ["ml", "ml_engineer"]]
        
        if not ml_steps:
            logger.info("No ML steps in plan, skipping.")
            return {"shared_state": shared_state}
        
        try:
            shared_state = await asyncio.to_thread(self.ml_engineer.run, shared_state)
        except Exception as e:
            shared_state.error = f"ML Engineer failed: {str(e)}"
            shared_state.status = "ml_failed"
            logger.error("ML Engineer error", error=str(e))
        
        return {"shared_state": shared_state}
    
    async def _backend_engineer_node(self, state: AutoPilotState) -> AutoPilotState:
        logger.info("Executing Phase 3: Backend Engineer")
        shared_state = state["shared_state"]
        
        plan = shared_state.plan or []
        backend_steps = [step for step in plan if step.get("agent") in ["backend", "backend_engineer"]]
        
        if not backend_steps:
            logger.info("No backend steps in plan, skipping.")
            return {"shared_state": shared_state}
            
        try:
            shared_state = await asyncio.to_thread(self.backend_engineer.run, shared_state)
        except Exception as e:
            shared_state.error = f"Backend Engineer failed: {str(e)}"
            shared_state.status = "backend_failed"
            logger.error("Backend Engineer error", error=str(e))
            
        return {"shared_state": shared_state}
    
    async def _frontend_engineer_node(self, state: AutoPilotState) -> AutoPilotState:
        logger.info("Executing Phase 4: Frontend Engineer")
        shared_state = state["shared_state"]
        
        plan = shared_state.plan or []
        frontend_steps = [step for step in plan if step.get("agent") in ["frontend", "frontend_engineer"]]
        
        if not frontend_steps:
            logger.info("No frontend steps in plan, skipping.")
            return {"shared_state": shared_state}
            
        try:
            shared_state = await asyncio.to_thread(self.frontend_engineer.run, shared_state)
        except Exception as e:
            shared_state.error = f"Frontend Engineer failed: {str(e)}"
            shared_state.status = "frontend_failed"
            logger.error("Frontend Engineer error", error=str(e))
            
        return {"shared_state": shared_state}
    
    async def _integration_agent_node(self, state: AutoPilotState) -> AutoPilotState:
        logger.info("Executing Phase 5: Integration Agent")
        shared_state = state["shared_state"]
        
        plan = shared_state.plan or []
        integration_steps = [step for step in plan if step.get("agent") in ["integration", "integration_agent"]]
        
        if not integration_steps:
            logger.info("No integration steps in plan, skipping.")
            return {"shared_state": shared_state}
            
        try:
            shared_state = await asyncio.to_thread(self.integration_agent.run, shared_state)
        except Exception as e:
            shared_state.error = f"Integration Agent failed: {str(e)}"
            shared_state.status = "integration_failed"
            logger.error("Integration Agent error", error=str(e))
            
        return {"shared_state": shared_state}
    
    async def run_async(self, user_request: str, dataset_path: str = None) -> SharedState:
        """Run the complete workflow asynchronously."""
        logger.info("Starting complete AutoPilot-ML workflow", request=user_request[:50])
        
        initial_state = SharedState(user_request=user_request)
        if dataset_path:
            initial_state.dataset_path = dataset_path
            
        result = await self.graph.ainvoke({"shared_state": initial_state})
        final_state = result["shared_state"]
        
        if final_state.error:
            logger.error("Workflow completed with error", error=final_state.error)
        else:
            logger.info("Workflow completed successfully", status=final_state.status)
            
        return final_state

# Factory
def create_autopilot_workflow(memory=None):
    return AutoPilotWorkflow(memory)