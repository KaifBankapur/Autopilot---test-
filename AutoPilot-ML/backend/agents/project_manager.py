"""
Project Manager Agent for AutoPilot-ML v2.

Orchestrates the planning phase using structured LLM outputs with Pydantic validation.
Provides standalone functions for LangGraph nodes and a legacy class for compatibility.
"""
import json
from datetime import datetime
import uuid
from typing import Dict, Any, List
from ..shared_state import SharedState
from ..memory.vector_memory import vector_memory
from ..services.llm_service import llm_service
from ..logging_config import get_logger
from ..schemas.agent_outputs import AnalysisResult, PlanStep, ProjectPlan
from .categories import detect_category, get_template_plan, ensure_packaging_step
from .prompts import (
    ANALYSIS_SYSTEM_PROMPT,
    ANALYSIS_USER_PROMPT_TEMPLATE,
    PLAN_SYSTEM_PROMPT,
    PLAN_USER_PROMPT_TEMPLATE,
    generate_default_analysis
)

logger = get_logger(__name__)

# === LangGraph Node Functions ===

def analyze_request(state: SharedState) -> SharedState:
    """Analyze the user request using structured LLM output."""
    logger.info("Analyzing user request...")
    state.project_id = state.project_id or str(uuid.uuid4())
    state.created_at = state.created_at or datetime.utcnow().isoformat()
    
    state.add_message("supervisor", f"Starting analysis of request: {state.user_request}", "info")
    
    try:
        # Use structured output with Pydantic validation
        prompt = ANALYSIS_USER_PROMPT_TEMPLATE.format(user_request=state.user_request)
        typed_result = llm_service.chat_structured(
            prompt=prompt,
            output_schema=AnalysisResult,
            system_prompt=ANALYSIS_SYSTEM_PROMPT,
            model_tier="planning"
        )
        
        # Store both typed and dict versions
        state.typed_analysis = typed_result
        state.analysis = typed_result.model_dump()
        state.analysis_source = "llm_structured"
        
        # Phase 6: Category Detection Priority
        state.app_category = typed_result.problem_type
        
        state.add_message(
            "project_manager",
            f"Analysis complete: {typed_result.summary or typed_result.problem_type}",
            "info",
            complexity=typed_result.complexity.value,
            steps=typed_result.estimated_steps
        )
        logger.info("Analysis complete (structured LLM).", problem_type=typed_result.problem_type)
        
    except Exception as e:
        logger.warning("Structured analysis failed, using fallback.", error=str(e))
        state.analysis = generate_default_analysis(state.user_request)
        state.analysis_source = "fallback"
        state.add_message(
            "project_manager",
            f"Analysis fell back to template due to: {str(e)[:100]}",
            "error"
        )
        
    state.status = "analyzed"
    return state

def query_memory(state: SharedState) -> SharedState:
    """Query vector memory for similar past projects."""
    logger.info("Querying memory...")
    state.add_message("project_manager", "Searching memory for similar past projects...", "info")
    
    try:
        results = vector_memory.retrieve_similar(state.user_request, n_results=3)
        state.memory_results = results
        
        if results:
            state.add_message(
                "project_manager",
                f"Found {len(results)} similar projects in memory (best match: {results[0].get('similarity_score', 0):.2f} similarity).",
                "info"
            )
        else:
            state.add_message("project_manager", "No similar past projects found.", "info")
        
        logger.info(f"Found {len(results)} similar projects.")
    except Exception as e:
        logger.error("Memory query failed.", error=str(e))
        state.memory_results = []
        state.add_message("project_manager", f"Memory query failed: {str(e)[:100]}", "error")
        
    state.status = "memory_queried"
    return state

def create_plan(state: SharedState) -> SharedState:
    """Create a step-by-step plan using structured LLM output."""
    logger.info("Creating plan...")
    state.add_message("project_manager", "Generating execution plan...", "info")
    
    try:
        mem_str = json.dumps([{
            "request": r["user_request"], 
            "plan": r["plan"]
        } for r in (state.memory_results or [])[:1]])
        
        # Retrieve relevant codebase context for the planner
        codebase_context = ""
        try:
            from ..core.codebase_indexer import codebase_indexer
            codebase_context = codebase_indexer.get_context_for_task(
                task_description=state.user_request,
                max_chunks=5,
                max_context_chars=4000,
            )
        except Exception as e:
            logger.warning("Codebase context retrieval failed, proceeding without.", error=str(e))
        
        prompt = PLAN_USER_PROMPT_TEMPLATE.format(
            user_request=state.user_request,
            category=state.app_category,
            analysis=json.dumps(state.analysis),
            memory=mem_str,
            codebase_context=codebase_context,
        )
        
        # Use structured output with validation
        project_plan = llm_service.chat_structured(
            prompt=prompt,
            output_schema=ProjectPlan,
            system_prompt=PLAN_SYSTEM_PROMPT,
            model_tier="planning"
        )
        
        # Store typed plan steps
        state.typed_plan = project_plan.steps
        
        # Convert to legacy dict format for backward compatibility
        state.plan = [step.model_dump() for step in project_plan.steps]
        state.plan_source = "llm_structured"
        
        state.add_message(
            "project_manager",
            f"Plan created with {len(project_plan.steps)} steps: " + 
            ", ".join(s.name for s in project_plan.steps),
            "plan"
        )
        logger.info("Plan created (structured LLM).", steps=len(project_plan.steps))
        
    except Exception as e:
        logger.warning("Structured planning failed, using fallback.", error=str(e))
        state.plan = get_template_plan(state.app_category)
        state.plan_source = "fallback"
        state.add_message(
            "project_manager",
            f"Plan fell back to template for category '{state.app_category}' due to: {str(e)[:100]}",
            "error"
        )
    
    # Ensure data_resolution step exists before any ML step
    has_ml = any(s.get("agent") in ("ml_engineer", "ml") for s in (state.plan or []))
    has_data_res = any(s.get("agent") == "data_resolution" or s.get("name") == "data_resolution" for s in (state.plan or []))
    if has_ml and not has_data_res:
        state.plan.insert(0, {
            "name": "data_resolution",
            "agent": "data_resolution",
            "description": "Validate the user-provided dataset or generate a semantic synthetic dataset for ML training.",
        })
    
    # Ensure packaging step always exists
    state.plan = ensure_packaging_step(state.plan or [])
    
    state.status = "plan_created"
    
    # Store in memory safely
    try:
        vector_memory.store_project(
            user_request=state.user_request,
            plan=state.plan,
            metadata={"category": state.app_category}
        )
    except Exception as e:
        logger.error("Failed to store new plan in memory.", error=str(e))
        
    return state

def handle_error(state: SharedState) -> SharedState:
    """Safety net: ensures valid analysis and plan exist."""
    logger.info("Checking workflow state for errors...")
    if not state.analysis:
        state.analysis = generate_default_analysis(state.user_request)
        state.analysis_source = "error_fallback"
        state.app_category = state.app_category or detect_category(state.user_request)
    if not state.plan:
        state.plan = get_template_plan(state.app_category)
        state.plan_source = "error_fallback"
    state.status = "error_handled_completed"
    state.add_message("supervisor", "Error recovery completed — using fallback plan.", "error")
    return state

# === Legacy Compatibility ===

class ProjectManagerAgent:
    """Legacy Project Manager Agent wrapper for Phase 2/3 compatibility."""
    
    def __init__(self, memory=None):
        self.memory = memory or vector_memory
        
    def analyze_request(self, user_request: str) -> Dict[str, Any]:
        state = SharedState(user_request=user_request)
        state = analyze_request(state)
        return state.analysis
        
    def query_memory(self, user_request: str, n_results: int = 3) -> List[Dict[str, Any]]:
        state = SharedState(user_request=user_request)
        state = query_memory(state)
        return state.memory_results
        
    def create_plan(self, user_request: str, analysis: Dict[str, Any], memory_results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        state = SharedState(user_request=user_request, analysis=analysis, memory_results=memory_results)
        state.app_category = detect_category(user_request)
        state = create_plan(state)
        return state.plan
        
    def run(self, state: SharedState) -> SharedState:
        state = analyze_request(state)
        state = query_memory(state)
        state = create_plan(state)
        return state