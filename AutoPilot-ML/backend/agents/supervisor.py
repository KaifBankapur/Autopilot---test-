"""
Supervisor Agent for AutoPilot-ML v2.

Orchestrates the dynamic workflow with:
- Typed step results recorded in SharedState
- Full message history via conversation ledger
- Telemetry-aware execution tracking
- Improved retry logic using config settings
"""
import time
from typing import Dict, Any, List, Optional, Tuple
from ..shared_state import SharedState
from ..schemas.agent_outputs import StepStatus
from .project_manager import ProjectManagerAgent
from .ml_engineer import MLEngineerAgent
from .backend_engineer import BackendEngineerAgent
from .frontend_engineer import FrontendEngineerAgent
from .integration_agent import IntegrationAgent
from .reviewer_agent import ReviewerAgent
from .prompt_engineer import PromptEngineerAgent
from .data_resolution import DataResolutionAgent
from ..memory.vector_memory import VectorMemory
from ..config import settings
from ..logging_config import get_logger

logger = get_logger(__name__)


class SupervisorAgent:
    """Supervisor Agent that dynamically orchestrates the workflow."""
    
    def __init__(self, memory: VectorMemory = None):
        """
        Initialize the Supervisor Agent with all specialized agents.
        
        Args:
            memory: VectorMemory instance for retrieving similar projects.
        """
        self.memory = memory or VectorMemory()
        self.project_manager = ProjectManagerAgent(memory)
        self.ml_engineer = MLEngineerAgent()
        self.backend_engineer = BackendEngineerAgent()
        self.frontend_engineer = FrontendEngineerAgent()
        self.integration_agent = IntegrationAgent()
        
        # Agent registry for dynamic dispatch
        self.agent_registry = {
            "project_manager": self.project_manager,
            "ml": self.ml_engineer,
            "ml_engineer": self.ml_engineer,
            "backend": self.backend_engineer,
            "backend_engineer": self.backend_engineer,
            "frontend": self.frontend_engineer,
            "frontend_engineer": self.frontend_engineer,
            "integration": self.integration_agent,
            "integration_agent": self.integration_agent,
            "reviewer": ReviewerAgent(),
            "reviewer_agent": ReviewerAgent(),
            "prompt_engineer": PromptEngineerAgent(),
            "data_resolution": DataResolutionAgent(),
        }
        
        # Step execution history for learning
        self.execution_history = []
    
    def create_enhanced_plan(self, state: SharedState) -> List[Dict[str, Any]]:
        """
        Create an enhanced plan using memory and LLM intelligence.
        
        Args:
            state: Current shared state.
            
        Returns:
            Enhanced plan with dependencies and optional steps.
        """
        # Get similar past projects from memory
        similar_projects = self.memory.retrieve_similar(state.user_request, n_results=3)
        
        # Start with basic plan from Project Manager
        base_plan = self.project_manager.create_plan(
            state.user_request,
            state.analysis or {},
            similar_projects
        )
        
        # Enhance plan with dependencies and retry logic
        enhanced_plan = self._add_dependencies(base_plan)
        enhanced_plan = self._add_retry_logic(enhanced_plan)
        
        # Ensure integration and review are appended
        has_integration = any(s.get("agent") in ["integration", "integration_agent"] for s in enhanced_plan)
        if not has_integration:
            enhanced_plan.append({"name": "integration", "agent": "integration_agent", "description": "Package the application", "dependencies": [], "optional": False, "max_retries": 1})
            
        has_review = any(s.get("agent") in ["reviewer", "reviewer_agent"] for s in enhanced_plan)
        if not has_review:
            enhanced_plan.append({"name": "review", "agent": "reviewer", "description": "Review generated application", "dependencies": [], "optional": False, "max_retries": 1})
            
        # Ensure data_resolution runs first before any ML step
        has_ml = any(s.get("agent") in ["ml", "ml_engineer"] for s in enhanced_plan)
        has_dr = any(s.get("agent") == "data_resolution" for s in enhanced_plan)
        if has_ml and not has_dr:
            enhanced_plan.insert(0, {"name": "data_resolution", "agent": "data_resolution", "description": "Resolve and validate dataset", "dependencies": [], "optional": False, "max_retries": 1})
        
        return enhanced_plan
    
    def _add_dependencies(self, plan: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Add dependency information to plan steps."""
        enhanced = []
        for i, step in enumerate(plan):
            enhanced_step = step.copy()
            step_agent = step.get("agent", "")
            
            if step_agent in ["ml", "ml_engineer"]:
                enhanced_step["dependencies"] = ["dataset_available"] # Bug 1.2 Fixed
                enhanced_step["optional"] = False
            elif step_agent in ["backend", "backend_engineer"]:
                enhanced_step["dependencies"] = ["model_trained"]
                enhanced_step["optional"] = False
            elif step_agent in ["frontend", "frontend_engineer"]:
                enhanced_step["dependencies"] = ["backend_generated"]
                enhanced_step["optional"] = False
            elif step_agent in ["integration", "integration_agent"]:
                enhanced_step["dependencies"] = ["model_trained", "backend_generated", "frontend_generated"]
                enhanced_step["optional"] = False
            else:
                enhanced_step["dependencies"] = []
                enhanced_step["optional"] = step.get("optional", True)
            
            enhanced_step["max_retries"] = settings.MAX_EXECUTION_RETRIES
            enhanced_step["retry_delay"] = 2
            
            enhanced.append(enhanced_step)
        
        return enhanced
    
    def _add_retry_logic(self, plan: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Add retry logic and alternative steps to plan."""
        enhanced = []
        for step in plan:
            enhanced_step = step.copy()
            step_agent = step.get("agent", "")
            
            if step_agent in ["ml", "ml_engineer"]:
                enhanced_step["alternatives"] = [
                    {"agent": "ml_engineer", "description": "Try different algorithm"},
                    {"agent": "ml_engineer", "description": "Simplify preprocessing"}
                ]
            elif step_agent in ["backend", "backend_engineer"]:
                enhanced_step["alternatives"] = [
                    {"agent": "backend_engineer", "description": "Use different port"},
                    {"agent": "backend_engineer", "description": "Simplify API"}
                ]
            
            enhanced.append(enhanced_step)
        
        return enhanced
    
    def execute_step(self, step: Dict[str, Any], state: SharedState) -> Tuple[bool, str, SharedState]:
        """
        Execute a single step using the appropriate agent.
        Records results in SharedState.
        """
        agent_name = step.get("agent", "")
        step_name = step.get("name", "unknown")
        step_description = step.get("description", "")
        max_retries = step.get("max_retries", settings.MAX_EXECUTION_RETRIES)
        retry_delay = step.get("retry_delay", 2)
        
        state.add_message(
            "supervisor",
            f"Dispatching step '{step_name}' to agent '{agent_name}': {step_description[:100]}",
            "info"
        )
        logger.info(f"Executing step '{step_description}' with agent '{agent_name}'")
        
        # Get the agent
        agent = self.agent_registry.get(agent_name)
        if not agent:
            state.record_step_result(step_name, agent_name, StepStatus.FAILED, error=f"Unknown agent: {agent_name}")
            return False, f"Unknown agent: {agent_name}", state
        
        # Check dependencies
        dependencies = step.get("dependencies", [])
        for dep in dependencies:
            if dep not in state.artifacts and dep not in state.outputs:
                state.record_step_result(step_name, agent_name, StepStatus.SKIPPED, error=f"Dependency not met: {dep}")
                return False, f"Dependency not met: {dep}", state
        
        # Execute with retries
        start_time = time.time()
        for attempt in range(1, max_retries + 1):
            try:
                state.status = f"executing_{agent_name}"
                state.current_step_index = next(
                    (i for i, s in enumerate(state.plan or []) if s.get("name") == step_name),
                    state.current_step_index
                )
                
                state = agent.run(state)
                
                duration = time.time() - start_time
                state.record_step_result(
                    step_name, agent_name, StepStatus.SUCCESS,
                    message=f"Completed on attempt {attempt}",
                    attempt_count=attempt,
                    duration_seconds=round(duration, 2)
                )
                
                self.execution_history.append({
                    "step": step, "agent": agent_name,
                    "attempt": attempt, "success": True,
                    "timestamp": time.time()
                })
                
                return True, f"Step completed successfully on attempt {attempt}", state
                
            except Exception as e:
                error_msg = str(e)
                logger.warning(f"Attempt {attempt} failed: {error_msg[:200]}")
                state.add_message(
                    "supervisor",
                    f"Step '{step_name}' attempt {attempt} failed: {error_msg[:200]}",
                    "error"
                )
                
                self.execution_history.append({
                    "step": step, "agent": agent_name,
                    "attempt": attempt, "success": False,
                    "error": error_msg, "timestamp": time.time()
                })
                
                if attempt < max_retries:
                    time.sleep(retry_delay)
                    logger.info(f"Retrying in {retry_delay} seconds...")
                else:
                    duration = time.time() - start_time
                    state.record_step_result(
                        step_name, agent_name, StepStatus.FAILED,
                        error=error_msg[:500],
                        attempt_count=attempt,
                        duration_seconds=round(duration, 2)
                    )
                    return False, f"Failed after {max_retries} attempts: {error_msg[:200]}", state
        
        return False, "Max retries exceeded", state
    
    def execute_plan(self, state: SharedState) -> SharedState:
        """Execute the entire plan dynamically."""
        state.add_message("supervisor", "Starting plan execution", "info")
        logger.info("Starting dynamic plan execution")
        
        if not state.plan:
            state.plan = self.create_enhanced_plan(state)
        
        completed_steps = []
        skipped_steps = []
        failed_steps = []
        
        for i, step in enumerate(state.plan):
            step_name = step.get("name", f"step_{i}")
            
            state.add_message("supervisor", f"Step {i+1}/{len(state.plan)}: {step_name}", "info")
            
            # Check optional step dependencies
            if step.get("optional", False):
                dependencies = step.get("dependencies", [])
                unmet_deps = [dep for dep in dependencies 
                            if dep not in state.artifacts and dep not in state.outputs]
                if unmet_deps:
                    state.add_message("supervisor", f"Skipping optional step '{step_name}' (unmet: {unmet_deps})", "info")
                    skipped_steps.append(step)
                    continue
            
            success, message, state = self.execute_step(step, state)
            
            if success:
                completed_steps.append(step)
            else:
                failed_steps.append(step)
                
                # Try alternatives
                alternatives = step.get("alternatives", [])
                if alternatives:
                    state.add_message("supervisor", f"Trying {len(alternatives)} alternatives for '{step_name}'...", "info")
                    for alt in alternatives:
                        alt_step = step.copy()
                        alt_step.update(alt)
                        alt_step["name"] = f"{step_name}_alt"
                        
                        success, message, state = self.execute_step(alt_step, state)
                        if success:
                            completed_steps.append(alt_step)
                            break
                
                if step.get("optional", False) and not success:
                    skipped_steps.append(step)
                elif not success:
                    state.error = f"Critical step failed: {step_name} - {message}"
                    state.status = "failed"
                    break
        
        # Update final state
        state.metadata["execution_summary"] = {
            "total_steps": len(state.plan),
            "completed": len(completed_steps),
            "skipped": len(skipped_steps),
            "failed": len(failed_steps),
        }
        
        if failed_steps and state.status != "failed":
            state.status = "partial_success"
        elif len(completed_steps) == len(state.plan):
            state.status = "completed"
        elif state.status != "failed":
            state.status = "completed_with_skipped"
        
        state.add_message(
            "supervisor",
            f"Plan execution complete: {len(completed_steps)}/{len(state.plan)} steps completed, "
            f"{len(failed_steps)} failed, {len(skipped_steps)} skipped. Status: {state.status}",
            "info"
        )
        
        return state
    
    def store_project_in_memory(self, state: SharedState) -> str:
        """Store the completed project in vector memory."""
        if not state.user_request:
            return ""
        
        metadata = {
            "problem_type": state.analysis.get("problem_type", "unknown") if state.analysis else "unknown",
            "status": state.status,
            "model_metrics": state.get_artifact("metrics", {}),
            "timestamp": time.time(),
            "execution_summary": state.get_execution_summary()
        }
        
        generated_code = ""
        if state.get_artifact("backend_code"):
            generated_code += f"Backend:\n{state.get_artifact('backend_code')[:500]}...\n\n"
        if state.get_artifact("frontend_code"):
            generated_code += f"Frontend:\n{state.get_artifact('frontend_code')[:500]}..."
        
        memory_id = self.memory.store_project(
            user_request=state.user_request,
            plan=state.plan or [],
            generated_code=generated_code,
            metadata=metadata
        )
        
        logger.info(f"Stored project in memory with ID: {memory_id}")
        return memory_id
    
    def analyze_execution_performance(self) -> Dict[str, Any]:
        """Analyze execution history to identify patterns."""
        if not self.execution_history:
            return {"message": "No execution history available"}
        
        total = len(self.execution_history)
        successful = sum(1 for e in self.execution_history if e.get("success", False))
        
        agent_stats = {}
        for entry in self.execution_history:
            agent = entry.get("agent", "unknown")
            if agent not in agent_stats:
                agent_stats[agent] = {"total": 0, "success": 0, "failures": 0, "attempts": []}
            agent_stats[agent]["total"] += 1
            if entry.get("success"):
                agent_stats[agent]["success"] += 1
            else:
                agent_stats[agent]["failures"] += 1
            agent_stats[agent]["attempts"].append(entry.get("attempt", 1))
        
        for stats in agent_stats.values():
            stats["avg_attempts"] = sum(stats["attempts"]) / len(stats["attempts"]) if stats["attempts"] else 0
            del stats["attempts"]
        
        return {
            "total_executions": total,
            "success_rate": successful / total if total > 0 else 0,
            "agent_statistics": agent_stats,
        }
    
    def improve_plan_based_on_history(self, plan: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Improve a plan based on execution history analysis."""
        if not self.execution_history:
            return plan
        
        analysis = self.analyze_execution_performance()
        improved = []
        
        for step in plan:
            improved_step = step.copy()
            agent = step.get("agent", "")
            
            if agent in analysis.get("agent_statistics", {}):
                stats = analysis["agent_statistics"][agent]
                if stats["avg_attempts"] > 1.5:
                    improved_step["max_retries"] = min(5, int(stats["avg_attempts"] * 2))
                    improved_step["retry_delay"] = 3
            
            improved.append(improved_step)
        
        return improved
    
    def learn_from_execution(self, state: SharedState):
        """Learn from the current execution and log insights."""
        analysis = self.analyze_execution_performance()
        state.metadata["performance_analysis"] = analysis
        
        state.add_message(
            "supervisor",
            f"Execution analysis: success_rate={analysis.get('success_rate', 0):.1%}, "
            f"total_executions={analysis.get('total_executions', 0)}",
            "info"
        )
        
        logger.info("Learning complete", analysis=analysis)