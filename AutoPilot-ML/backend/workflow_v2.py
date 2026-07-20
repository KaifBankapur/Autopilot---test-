"""
AutoPilot-ML Unified LangGraph Workflow v2.

Replaces the previous 3-file workflow system (workflow.py, phase2_workflow.py,
workflow_supervisor.py) with a single, properly structured LangGraph graph where:

- Each agent is its own node (not hidden inside a Python for-loop)
- The Supervisor is a ROUTING FUNCTION that decides which node runs next
- Conditional branching handles skip/retry/fail logic
- Checkpointing enables resume-after-crash
- All state flows through SharedState with full message history

Architecture:
    ┌──────────┐    ┌──────────┐    ┌──────────────┐
    │  INIT    │───>│ ENHANCE  │───>│  ANALYZE &   │
    │          │    │  PROMPT   │    │  CREATE PLAN │
    └──────────┘    └──────────┘    └──────┬───────┘
                                           │
                                    ┌──────▼───────┐
                              ┌─────│  SUPERVISOR   │◄────────────┐
                              │     │  (ROUTER)     │             │
                              │     └──────┬───────┘             │
                    ┌─────────┼────────────┼──────────┐          │
                    ▼         ▼            ▼          ▼          │
              ┌──────┐  ┌────────┐  ┌──────────┐  ┌─────┐      │
              │  ML  │  │BACKEND │  │ FRONTEND │  │INTEG│      │
              │ENGINE│  │ENGINEER│  │ ENGINEER │  │AGENT│      │
              └──┬───┘  └───┬────┘  └────┬─────┘  └──┬──┘      │
                 │          │            │            │          │
                 └──────────┴────────────┴────────────┘          │
                                    │                            │
                             ┌──────▼───────┐                    │
                             │  VALIDATE    │──── retry ─────────┘
                             │  STEP RESULT │
                             └──────┬───────┘
                                    │ all_done
                             ┌──────▼───────┐    ┌──────────┐
                             │   STORE IN   │───>│ FINALIZE │──> END
                             │   MEMORY     │    │          │
                             └──────────────┘    └──────────┘
"""
import os
import asyncio
import time
import uuid
from typing import Dict, Any, List, Optional, Annotated
from datetime import datetime

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
try:
    from langgraph.checkpoint.sqlite import SqliteSaver
    import sqlite3
    HAS_SQLITE_SAVER = True
except ImportError:
    HAS_SQLITE_SAVER = False

from .shared_state import SharedState
from .schemas.agent_outputs import StepStatus, AgentMessage
from .agents.project_manager import analyze_request, query_memory, create_plan, handle_error
from .agents.prompt_engineer import enhance_prompt
from .agents.ml_engineer import MLEngineerAgent
from .agents.backend_engineer import BackendEngineerAgent
from .agents.frontend_engineer import FrontendEngineerAgent
from .agents.integration_agent import IntegrationAgent
from .agents.reviewer_agent import ReviewerAgent
from .agents.data_resolution import DataResolutionAgent
from .memory.vector_memory import VectorMemory, vector_memory
from .memory.error_pattern_memory import ErrorPatternMemory
from .services.llm_service import llm_service
from .services.diagnostics import diagnostics
from .services.git_manager import git_manager
from .services.audit_logger import audit_logger
from .core.data_collector import data_collector
from .core.executor_node import executor_node as _executor_node_fn, prepare_diffs_for_state
from .core.verification_tools import verification_node as _verification_node_fn
from .config import settings
from .logging_config import get_logger

logger = get_logger(__name__)


# ================================================================
# Agent Singletons (initialized once, reused across workflows)
# ================================================================

_ml_engineer = MLEngineerAgent()
_backend_engineer = BackendEngineerAgent()
_frontend_engineer = FrontendEngineerAgent()
_integration_agent = IntegrationAgent()
_reviewer_agent = ReviewerAgent()
_data_resolution_agent = DataResolutionAgent()


# ================================================================
# Node Functions — Each agent is a standalone LangGraph node
# ================================================================

def initialize_node(state: SharedState) -> dict:
    """Initialize the workflow with project metadata and dataset checks."""
    # Run pre-flight checks before starting heavy work
    try:
        diagnostics.run_preflight_checks()
    except Exception as e:
        logger.error(f"Pre-flight failed: {e}")
        state.status = "failed"
        state.error = str(e)
        state.add_message("supervisor", f"Startup Failed: {str(e)}", "error")
        # Ensure fast-fail
        return {"status": state.status, "error": state.error, "messages": state.messages}
        
    state.project_id = state.project_id or str(uuid.uuid4())
    state.created_at = state.created_at or datetime.utcnow().isoformat()
    state.status = "initializing"
    
    # Reset telemetry for this run
    llm_service.reset_session_stats()
    
    state.add_message("supervisor", f"Workflow started for: {state.user_request[:100]}", "info")
    
    # Index the codebase for context retrieval
    try:
        from .core.codebase_indexer import codebase_indexer
        index_stats = codebase_indexer.index_workspace()
        state.add_message(
            "supervisor",
            f"Codebase indexed: {index_stats.get('files_changed', 0)} files changed, "
            f"{index_stats.get('chunks_indexed', 0)} chunks indexed in {index_stats.get('duration_seconds', 0)}s",
            "info",
        )
    except Exception as e:
        logger.warning("Codebase indexing failed, proceeding without context retrieval.", error=str(e))
        state.add_message("supervisor", f"Codebase indexing skipped: {str(e)[:100]}", "warning")
    
    # Check dataset availability
    if state.dataset_path and os.path.exists(state.dataset_path):
        state.update_artifact("dataset_available", True)
        state.add_message("supervisor", f"Dataset found at: {state.dataset_path}", "info")
    else:
        state.update_artifact("dataset_available", False)
        if state.dataset_path:
            state.add_message("supervisor", f"Dataset path provided but not found: {state.dataset_path}", "info")
    
    return {
        "project_id": state.project_id,
        "created_at": state.created_at,
        "status": state.status,
        "artifacts": state.artifacts,
        "outputs": state.outputs,
        "messages": state.consume_pending_messages(),
        "metadata": state.metadata,
    }


def enhance_prompt_node(state: SharedState) -> dict:
    """Enhance vague prompts using the Prompt Engineer."""
    result = enhance_prompt(state)
    return {"user_request": result.get("user_request", state.user_request)}


def plan_node(state: SharedState) -> dict:
    """Analyze, query memory, and create a plan — all in one node."""
    state = analyze_request(state)
    state = query_memory(state)
    state = create_plan(state)
    state = handle_error(state)  # Safety net
    
    # Set current step to 0 for routing
    state.current_step_index = 0
    state.add_message(
        "supervisor",
        f"Plan ready with {len(state.plan or [])} steps. Starting execution.",
        "plan"
    )
    
    return {
        "analysis": state.analysis,
        "typed_analysis": state.typed_analysis,
        "plan": state.plan,
        "typed_plan": state.typed_plan,
        "app_category": state.app_category,
        "analysis_source": state.analysis_source,
        "plan_source": state.plan_source,
        "memory_results": state.memory_results,
        "current_step_index": 0,
        "status": state.status,
        "messages": state.consume_pending_messages(),
    }


def context_retriever_node(state: SharedState) -> dict:
    """Retrieve relevant codebase context for the current task step."""
    plan = state.plan or []
    idx = state.current_step_index
    
    if idx >= len(plan):
        return {"metadata": state.metadata}
    
    step = plan[idx]
    step_description = step.get("description", "")
    step_name = step.get("name", f"step_{idx}")
    
    state.add_message("context_retriever", f"Retrieving context for step: {step_name}", "info")
    
    try:
        from .core.codebase_indexer import codebase_indexer
        context = codebase_indexer.get_context_for_task(
            task_description=f"{state.user_request}\n\nCurrent step: {step_description}",
            max_chunks=10,
            max_context_chars=8000,
        )
        state.metadata["current_step_context"] = context
        state.add_message(
            "context_retriever",
            f"Retrieved codebase context ({len(context)} chars) for step '{step_name}'.",
            "info",
        )
    except Exception as e:
        logger.warning("Context retrieval failed.", error=str(e))
        state.metadata["current_step_context"] = ""
        state.add_message("context_retriever", f"Context retrieval failed: {str(e)[:100]}", "warning")
    
    return {"metadata": state.metadata, "messages": state.consume_pending_messages()}


def chat_node(state: SharedState) -> dict:
    """Handle chat requests strictly by retrieving context and answering."""
    state.add_message("chat_agent", "Processing chat request...", "info")
    
    context = ""
    try:
        from .core.codebase_indexer import codebase_indexer
        context = codebase_indexer.get_context_for_task(
            task_description=state.user_request,
            max_chunks=15,
            max_context_chars=12000,
        )
        state.metadata["chat_context"] = context
    except Exception as e:
        logger.warning("Context retrieval failed in chat mode.", error=str(e))
        state.metadata["chat_context"] = ""
        
    from .services.llm_service import llm_service
    prompt = f"""You are AutoPilot-ML, an expert AI programming assistant.
The user has asked a question about their codebase.
Use the provided codebase context to answer accurately. Do NOT output file modifications.

User Request: {state.user_request}

{context}
"""
    response = llm_service.chat(prompt=prompt, model_tier="fast")
    state.update_artifact("chat_response", response)
    state.add_message("chat_agent", "Chat response generated.", "success")
    state.status = "completed"
    
    return {
        "artifacts": state.artifacts,
        "outputs": state.outputs,
        "messages": state.consume_pending_messages(),
        "metadata": state.metadata,
        "status": state.status
    }

def edit_node(state: SharedState) -> dict:
    """Fast-path inline editing mode."""
    state.add_message("edit_agent", "Processing inline edit...", "info")
    
    context = state.metadata.get("chat_context", "")
    if not context:
        try:
            from .core.codebase_indexer import codebase_indexer
            context = codebase_indexer.get_context_for_task(
                task_description=state.user_request,
                max_chunks=10,
                max_context_chars=8000,
            )
        except Exception as e:
            logger.warning("Context retrieval failed in edit mode.", error=str(e))
            
    from .services.llm_service import llm_service
    prompt = f"""You are an expert AI programming assistant.
The user has requested an edit to their codebase.
Return EXACTLY ONE markdown code block with the necessary code. Do not wrap it in JSON. Just return the raw code block.
Include the full file content if you are modifying a single file, or just the snippet if it's a small change.

Codebase context:
{context}

User Request: {state.user_request}
"""
    response = llm_service.chat(prompt=prompt, model_tier="coding")
    state.update_artifact("edit_response", response)
    state.add_message("edit_agent", "Edit generated.", "success")
    state.status = "completed"
    
    return {
        "artifacts": state.artifacts,
        "outputs": state.outputs,
        "messages": state.consume_pending_messages(),
        "metadata": state.metadata,
        "status": state.status
    }

def debug_node(state: SharedState) -> dict:
    """Fast-path debugging mode."""
    state.add_message("debug_agent", "Analyzing error...", "info")
    
    context = state.metadata.get("chat_context", "")
    if not context:
        try:
            from .core.codebase_indexer import codebase_indexer
            context = codebase_indexer.get_context_for_task(
                task_description=state.user_request,
                max_chunks=15,
                max_context_chars=12000,
            )
        except Exception as e:
            logger.warning("Context retrieval failed in debug mode.", error=str(e))
            
    from .services.llm_service import llm_service
    prompt = f"""You are an expert debugging assistant.
Analyze the following error or bug report. Use the codebase context to identify the root cause and provide a fix.
Provide your reasoning, followed by a markdown code block containing the fixed code.

Codebase context:
{context}

User Bug Report: {state.user_request}
"""
    response = llm_service.chat(prompt=prompt, model_tier="coding")
    state.update_artifact("debug_response", response)
    state.add_message("debug_agent", "Debug analysis complete.", "success")
    state.status = "completed"
    
    return {
        "artifacts": state.artifacts,
        "outputs": state.outputs,
        "messages": state.consume_pending_messages(),
        "metadata": state.metadata,
        "status": state.status
    }


def data_resolution_node(state: SharedState) -> dict:
    """Resolve the dataset before ML training — validates user data or generates synthetic."""
    state.add_message("supervisor", "Resolving dataset (user-provided or synthetic)...", "info")
    start = time.time()
    
    try:
        state = _data_resolution_agent.run(state)
        duration = time.time() - start
        source = state.get_artifact("dataset_source", "unknown")
        state.add_message(
            "supervisor",
            f"Dataset resolved in {duration:.1f}s (source: {source})",
            "info"
        )
    except Exception as e:
        duration = time.time() - start
        state.add_message("supervisor", f"Data resolution failed: {str(e)[:200]}", "error")
        logger.error("Data resolution failed", error=str(e))
    
    return _extract_state_updates(state)


def ml_engineer_node(state: SharedState) -> dict:
    """Execute the ML Engineer agent."""
    step_name = _get_current_step_name(state)
    state.add_message("supervisor", f"Dispatching to ML Engineer: {step_name}", "info")
    
    git_manager.checkpoint(f"Pre-ML Engineer: {step_name}")
    audit_logger.log_action("ml_engineer", "started", {"step": step_name})
    
    start = time.time()
    
    try:
        state = _ml_engineer.run(state)
        duration = time.time() - start
        audit_logger.log_action("ml_engineer", "completed", {"step": step_name, "duration": duration})
        state.record_step_result(
            step_name, "ml_engineer", StepStatus.SUCCESS,
            message="ML pipeline completed",
            duration_seconds=round(duration, 2)
        )
    except Exception as e:
        duration = time.time() - start
        state.record_step_result(
            step_name, "ml_engineer", StepStatus.FAILED,
            error=str(e)[:500],
            duration_seconds=round(duration, 2)
        )
        state.add_message("supervisor", f"ML Engineer failed: {str(e)[:200]}", "error")
    
    return _extract_state_updates(state)


def backend_engineer_node(state: SharedState) -> dict:
    """Execute the Backend Engineer agent."""
    step_name = _get_current_step_name(state)
    state.add_message("supervisor", f"Dispatching to Backend Engineer: {step_name}", "info")
    
    git_manager.checkpoint(f"Pre-Backend Engineer: {step_name}")
    audit_logger.log_action("backend_engineer", "started", {"step": step_name})
    
    start = time.time()
    
    try:
        state = _backend_engineer.run(state)
        duration = time.time() - start
        audit_logger.log_action("backend_engineer", "completed", {"step": step_name, "duration": duration})
        state.record_step_result(
            step_name, "backend_engineer", StepStatus.SUCCESS,
            message="Backend generated",
            duration_seconds=round(duration, 2)
        )
    except Exception as e:
        duration = time.time() - start
        state.record_step_result(
            step_name, "backend_engineer", StepStatus.FAILED,
            error=str(e)[:500],
            duration_seconds=round(duration, 2)
        )
        state.add_message("supervisor", f"Backend Engineer failed: {str(e)[:200]}", "error")
    
    return _extract_state_updates(state)


def frontend_engineer_node(state: SharedState) -> dict:
    """Execute the Frontend Engineer agent."""
    step_name = _get_current_step_name(state)
    state.add_message("supervisor", f"Dispatching to Frontend Engineer: {step_name}", "info")
    
    git_manager.checkpoint(f"Pre-Frontend Engineer: {step_name}")
    audit_logger.log_action("frontend_engineer", "started", {"step": step_name})
    
    start = time.time()
    
    try:
        state = _frontend_engineer.run(state)
        duration = time.time() - start
        audit_logger.log_action("frontend_engineer", "completed", {"step": step_name, "duration": duration})
        state.record_step_result(
            step_name, "frontend_engineer", StepStatus.SUCCESS,
            message="Frontend generated",
            duration_seconds=round(duration, 2)
        )
    except Exception as e:
        duration = time.time() - start
        state.record_step_result(
            step_name, "frontend_engineer", StepStatus.FAILED,
            error=str(e)[:500],
            duration_seconds=round(duration, 2)
        )
        state.add_message("supervisor", f"Frontend Engineer failed: {str(e)[:200]}", "error")
    
    return _extract_state_updates(state)


def reviewer_node(state: SharedState) -> dict:
    """Execute the Reviewer Agent to QA the current step."""
    plan = state.plan or []
    idx = state.current_step_index
    if idx >= len(plan):
        state.metadata["review_passed"] = True
        return {"metadata": state.metadata}
        
    step = plan[idx]
    agent = step.get("agent", "")
    step_name = step.get("name", f"step_{idx}")
    
    # Check attempts — bypass review after too many retries
    existing = state.step_results.get(step_name)
    attempt_count = existing.attempt_count if existing else 1
    
    if attempt_count >= 3:
        state.add_message("supervisor", f"Max retries reached for {step_name}. Bypassing review.", "warning")
        state.metadata["review_passed"] = True
        return {"metadata": state.metadata, "messages": state.consume_pending_messages()}
    
    # ReviewerAgent.run() now returns a ReviewResult (approved + feedback)
    review_result = _reviewer_agent.run(state, agent_name=agent)
    
    if not review_result.approved:
        state.metadata["review_passed"] = False
        state.error = review_result.feedback
        if existing:
            existing.status = StepStatus.RETRYING
            existing.attempt_count += 1
            existing.error = review_result.feedback
            state.step_results[step_name] = existing
        state.add_message("supervisor", f"Review rejected for {step_name}: {review_result.feedback[:200]}", "validation")
    else:
        state.metadata["review_passed"] = True
        state.add_message("supervisor", f"Review approved for {step_name}.", "info")
        
    return {"metadata": state.metadata, "messages": state.consume_pending_messages(), "error": state.error, "step_results": state.step_results}


def integration_agent_node(state: SharedState) -> dict:
    """Execute the Integration Agent (packaging)."""
    step_name = _get_current_step_name(state)
    state.add_message("supervisor", f"Dispatching to Integration Agent: {step_name}", "info")
    start = time.time()
    
    try:
        state = _integration_agent.run(state)
        duration = time.time() - start
        state.record_step_result(
            step_name, "integration_agent", StepStatus.SUCCESS,
            message="Application packaged",
            duration_seconds=round(duration, 2)
        )
    except Exception as e:
        duration = time.time() - start
        state.record_step_result(
            step_name, "integration_agent", StepStatus.FAILED,
            error=str(e)[:500],
            duration_seconds=round(duration, 2)
        )
        state.add_message("supervisor", f"Integration Agent failed: {str(e)[:200]}", "error")
    
    return _extract_state_updates(state)


def store_memory_node(state: SharedState) -> dict:
    """Store the completed project in vector memory."""
    state.add_message("supervisor", "Storing project in memory...", "info")
    
    # Phase 6: Store all runs, but mark success flag for memory filtering
    is_success = state.status in ("completed", "partial_success", "completed_with_skipped")
    
    try:
        metadata = {
            "problem_type": state.analysis.get("problem_type", "unknown") if state.analysis else "unknown",
            "status": state.status,
            "execution_summary": state.get_execution_summary(),
            "timestamp": time.time(),
            "quality_score": 1.0 if is_success else 0.0
        }
        
        generated_code = ""
        if state.get_artifact("backend_code"):
            generated_code += f"Backend:\n{state.get_artifact('backend_code')[:500]}...\n\n"
        
        memory_id = vector_memory.store_project(
            user_request=state.user_request,
            plan=state.plan or [],
            generated_code=generated_code,
            metadata=metadata,
            success=is_success
        )
        state.metadata["memory_id"] = memory_id
        state.add_message("supervisor", f"Project stored in memory: {memory_id} (Success: {is_success})", "info")
            
        # Save for fine-tuning
        data_collector.save_run(
            instruction=state.user_request,
            generated_code=generated_code,
            metadata=metadata
        )
    except Exception as e:
        state.add_message("supervisor", f"Memory storage failed: {str(e)[:200]}", "error")
        logger.error("Memory storage failed", error=str(e))
    
    return {"metadata": state.metadata, "messages": state.consume_pending_messages()}


def finalize_node(state: SharedState) -> dict:
    """Finalize the workflow — set completion time, aggregate metrics."""
    state.completed_at = datetime.utcnow().isoformat()
    state.metadata["workflow_completed"] = True
    state.metadata["supervisor_version"] = "v2_langgraph"
    
    # Attach LLM session telemetry
    state.metadata["llm_session_stats"] = llm_service.get_session_stats()
    
    # Determine final status from step results
    summary = state.get_execution_summary()
    if summary["failed"] == 0 and summary["completed"] > 0:
        state.status = "completed"
    elif summary["completed"] > 0:
        state.status = "partial_success"
    elif state.status not in ("completed", "partial_success", "failed"):
        state.status = "completed_with_skipped"
    
    state.add_message(
        "supervisor",
        f"Workflow finalized. Status={state.status}. "
        f"Steps: {summary['completed']} completed, {summary['failed']} failed, {summary['skipped']} skipped. "
        f"Total LLM calls: {state.metadata.get('llm_session_stats', {}).get('total_calls', 0)}",
        "info"
    )
    
    return {
        "status": state.status,
        "completed_at": state.completed_at,
        "metadata": state.metadata,
        "messages": state.consume_pending_messages(),
    }


# ================================================================
# Supervisor Router — The core decision function
# ================================================================

def supervisor_router(state: SharedState) -> str:
    """
    The Supervisor routing function.
    
    Examines the plan and current_step_index to decide which agent node
    to dispatch to next. This replaces the old Python for-loop.
    
    Returns the name of the next node to execute.
    """
    plan = state.plan or []
    idx = state.current_step_index
    
    if idx >= len(plan):
        # All steps done
        return "store_memory"
    
    step = plan[idx]
    agent = step.get("agent", "")
    step_name = step.get("name", f"step_{idx}")
    
    # Check if this step already completed (e.g., on resume after checkpoint)
    if step_name in state.step_results:
        existing = state.step_results[step_name]
        if existing.status in (StepStatus.SUCCESS, StepStatus.SKIPPED):
            # Already done, advance to next
            return "advance_step"
    
    # Map agent name to node name
    agent_node_map = {
        "ml_engineer": "ml_engineer",
        "ml": "ml_engineer",
        "backend_engineer": "backend_engineer",
        "backend": "backend_engineer",
        "frontend_engineer": "frontend_engineer",
        "frontend": "frontend_engineer",
        "integration_agent": "integration_agent",
        "integration": "integration_agent",
        "data_resolution": "data_resolution",
    }
    
    target_node = agent_node_map.get(agent)
    
    if not target_node:
        logger.warning(f"Unknown agent '{agent}' in plan step '{step_name}', skipping.")
        return "advance_step"
    
    # Check dependencies
    dependencies = step.get("dependencies", [])
    for dep in dependencies:
        if dep not in state.artifacts and dep not in state.outputs:
            if step.get("optional", False):
                logger.info(f"Skipping optional step '{step_name}' — dependency '{dep}' not met.")
                return "advance_step"
            else:
                logger.warning(f"Required dependency '{dep}' not met for step '{step_name}', skipping.")
                return "advance_step"
    
    logger.info(f"Supervisor routing step {idx+1}/{len(plan)}: '{step_name}' -> {target_node}")
    return target_node


def reviewer_router(state: SharedState) -> str:
    """Routes from reviewer back to engineer or forward to executor."""
    if state.metadata.get("review_passed", True):
        return "executor"
        
    plan = state.plan or []
    idx = state.current_step_index
    agent = plan[idx].get("agent", "") if idx < len(plan) else ""
    
    agent_node_map = {
        "ml_engineer": "ml_engineer",
        "ml": "ml_engineer",
        "backend_engineer": "backend_engineer",
        "backend": "backend_engineer",
        "frontend_engineer": "frontend_engineer",
        "frontend": "frontend_engineer",
        "integration_agent": "integration_agent",
        "integration": "integration_agent",
    }
    target = agent_node_map.get(agent, "executor")
    logger.info(f"Reviewer rejected. Routing back to {target}")
    return target


def verification_router(state: SharedState) -> str:
    """Routes from verification — if checks passed, go to post_agent; if failed, loop back."""
    if state.metadata.get("verification_passed", True):
        return "post_agent"
    
    # Check retry count to prevent infinite loops
    plan = state.plan or []
    idx = state.current_step_index
    step_name = plan[idx].get("name", f"step_{idx}") if idx < len(plan) else f"step_{idx}"
    existing = state.step_results.get(step_name)
    attempt_count = existing.attempt_count if existing else 1
    
    if attempt_count >= 3:
        logger.warning(f"Max verification retries reached for {step_name}. Proceeding.")
        return "post_agent"
    
    # Route back to the agent that produced the code
    agent = plan[idx].get("agent", "") if idx < len(plan) else ""
    agent_node_map = {
        "ml_engineer": "ml_engineer",
        "ml": "ml_engineer",
        "backend_engineer": "backend_engineer",
        "backend": "backend_engineer",
        "frontend_engineer": "frontend_engineer",
        "frontend": "frontend_engineer",
        "integration_agent": "integration_agent",
        "integration": "integration_agent",
    }
    target = agent_node_map.get(agent, "post_agent")
    logger.info(f"Verification failed. Routing back to {target} with feedback.")
    return target


def advance_step_node(state: SharedState) -> dict:
    """Advance to the next step in the plan."""
    plan = state.plan or []
    idx = state.current_step_index
    
    # If current step doesn't have a result yet, mark it skipped
    if idx < len(plan):
        step_name = plan[idx].get("name", f"step_{idx}")
        if step_name not in state.step_results:
            state.record_step_result(
                step_name,
                plan[idx].get("agent", "unknown"),
                StepStatus.SKIPPED,
                message="Skipped by supervisor (dependency not met or unknown agent)"
            )
    
    new_idx = idx + 1
    return {
        "current_step_index": new_idx,
        "step_results": state.step_results,
        "workflow_metrics": state.workflow_metrics,
        "messages": state.consume_pending_messages(),
    }


def post_agent_node(state: SharedState) -> dict:
    """
    Runs after each agent node — advances step index and checks if 
    the step failed critically.
    """
    plan = state.plan or []
    idx = state.current_step_index
    
    # Watchdog: Hard step ceiling (circuit breaker for runaway loops)
    if state.metadata.get("loop_count", 0) > 30:
        state.add_message("supervisor", "CRITICAL: Hard step ceiling reached (30 iterations). Aborting runaway loop.", "error")
        audit_logger.log_action("supervisor", "hard_ceiling_abort", {"step_index": idx})
        state.status = "failed"
        state.error = "Hard loop ceiling reached."
        return {
            "current_step_index": len(plan),
            "status": state.status,
            "error": state.error,
            "messages": state.consume_pending_messages(),
        }
        
    state.metadata["loop_count"] = state.metadata.get("loop_count", 0) + 1
    
    # Check if the step that just ran failed
    if idx < len(plan):
        step_name = plan[idx].get("name", f"step_{idx}")
        result = state.step_results.get(step_name)
        
        if result and result.status == StepStatus.FAILED:
            is_optional = plan[idx].get("optional", False)
            if not is_optional:
                state.add_message(
                    "supervisor",
                    f"Critical step '{step_name}' failed. Aborting remaining steps.",
                    "error"
                )
                state.status = "failed"
                state.error = f"Critical step failed: {step_name} - {result.error}"
                # Jump to finalize by setting index past plan length
                return {
                    "current_step_index": len(plan),
                    "status": state.status,
                    "error": state.error,
                    "messages": state.consume_pending_messages(),
                }
    
    # Advance to next step
    new_idx = idx + 1
    return {
        "current_step_index": new_idx,
        "messages": state.consume_pending_messages(),
    }


# ================================================================
# Helper Functions
# ================================================================

def _get_current_step_name(state: SharedState) -> str:
    """Get the name of the current plan step."""
    plan = state.plan or []
    idx = state.current_step_index
    if idx < len(plan):
        return plan[idx].get("name", f"step_{idx}")
    return f"step_{idx}"


def _extract_state_updates(state: SharedState) -> dict:
    """Extract the fields that changed during agent execution."""
    return {
        "artifacts": state.artifacts,
        "outputs": state.outputs,
        "status": state.status,
        "step_results": state.step_results,
        "workflow_metrics": state.workflow_metrics,
        "messages": state.consume_pending_messages(),
        "error": state.error,
    }


# ================================================================
# Graph Builder
# ================================================================

def build_unified_workflow(checkpointer=None) -> StateGraph:
    """
    Build the unified LangGraph workflow.
    
    v3 Architecture (with Retriever, Executor, and Verification nodes):
    
        START → initialize → enhance_prompt → plan
              → context_retriever → supervisor_router
              → agent (outputs diffs) → reviewer
              → executor (applies diffs) → verification
              → [loop back to agent OR advance_step]
              → store_memory → finalize → END
    
    Args:
        checkpointer: Optional LangGraph checkpointer for state persistence.
                      Use MemorySaver() for in-memory, SqliteSaver for disk.
    
    Returns:
        Compiled LangGraph application.
    """
    workflow = StateGraph(SharedState)
    
    # --- Add all nodes ---
    workflow.add_node("initialize", initialize_node)
    workflow.add_node("chat", chat_node)
    workflow.add_node("edit", edit_node)
    workflow.add_node("debug", debug_node)
    workflow.add_node("enhance_prompt", enhance_prompt_node)
    workflow.add_node("plan", plan_node)
    workflow.add_node("context_retriever", context_retriever_node)
    workflow.add_node("advance_step", advance_step_node)
    workflow.add_node("post_agent", post_agent_node)
    workflow.add_node("data_resolution", data_resolution_node)
    workflow.add_node("ml_engineer", ml_engineer_node)
    workflow.add_node("backend_engineer", backend_engineer_node)
    workflow.add_node("frontend_engineer", frontend_engineer_node)
    workflow.add_node("integration_agent", integration_agent_node)
    workflow.add_node("reviewer", reviewer_node)
    workflow.add_node("executor", _executor_node_fn)
    workflow.add_node("verification", _verification_node_fn)
    workflow.add_node("store_memory", store_memory_node)
    workflow.add_node("finalize", finalize_node)
    
    # --- Define edges ---
    
    def mode_router(state: SharedState) -> str:
        mode = getattr(state, "mode", state.metadata.get("mode", "agent"))
        if mode == "chat":
            return "chat"
        elif mode == "edit":
            return "edit"
        elif mode == "debug":
            return "debug"
        else:
            return "enhance_prompt"
            
    def plan_router(state: SharedState) -> str:
        mode = getattr(state, "mode", state.metadata.get("mode", "agent"))
        if mode in ("architect", "plan"):
            return "finalize"
        return "context_retriever"
    
    # Entry: START → initialize → mode_router
    workflow.add_edge(START, "initialize")
    
    workflow.add_conditional_edges(
        "initialize",
        mode_router,
        {
            "chat": "chat",
            "edit": "edit",
            "debug": "debug",
            "enhance_prompt": "enhance_prompt"
        }
    )
    
    workflow.add_edge("chat", "finalize")
    workflow.add_edge("edit", "finalize")
    workflow.add_edge("debug", "finalize")
    workflow.add_edge("enhance_prompt", "plan")
    
    workflow.add_conditional_edges(
        "plan",
        plan_router,
        {
            "finalize": "finalize",
            "context_retriever": "context_retriever"
        }
    )
    
    # After context retrieval: the supervisor router decides which agent runs next
    workflow.add_conditional_edges(
        "context_retriever",
        supervisor_router,
        {
            "data_resolution": "data_resolution",
            "ml_engineer": "ml_engineer",
            "backend_engineer": "backend_engineer",
            "frontend_engineer": "frontend_engineer",
            "integration_agent": "integration_agent",
            "advance_step": "advance_step",
            "store_memory": "store_memory",
        }
    )
    
    # After each engineer runs, go to reviewer
    # (integration agent and data_resolution skip review, go straight to post_agent/executor)
    workflow.add_edge("data_resolution", "post_agent")
    
    def post_engineer_router(state: SharedState) -> str:
        # In Phase 3/4, agentic loops handle execution and review internally
        if getattr(settings, "AGENTIC_MODE", False):
            return "post_agent"
        return "reviewer"
        
    workflow.add_conditional_edges("ml_engineer", post_engineer_router, {"reviewer": "reviewer", "post_agent": "post_agent"})
    workflow.add_conditional_edges("backend_engineer", post_engineer_router, {"reviewer": "reviewer", "post_agent": "post_agent"})
    workflow.add_conditional_edges("frontend_engineer", post_engineer_router, {"reviewer": "reviewer", "post_agent": "post_agent"})
    
    # Integration agent still needs executor in legacy mode
    def post_integration_router(state: SharedState) -> str:
        if getattr(settings, "AGENTIC_MODE", False):
            return "post_agent"
        return "executor"
        
    workflow.add_conditional_edges("integration_agent", post_integration_router, {"executor": "executor", "post_agent": "post_agent"})
    
    # Reviewer decides: approved → executor, rejected → back to agent
    workflow.add_conditional_edges(
        "reviewer",
        reviewer_router,
        {
            "ml_engineer": "ml_engineer",
            "backend_engineer": "backend_engineer",
            "frontend_engineer": "frontend_engineer",
            "integration_agent": "integration_agent",
            "executor": "executor",
        }
    )
    
    # After executor applies diffs, run verification checks
    workflow.add_edge("executor", "verification")
    
    # Verification decides: passed → post_agent, failed → back to agent with feedback
    workflow.add_conditional_edges(
        "verification",
        verification_router,
        {
            "ml_engineer": "ml_engineer",
            "backend_engineer": "backend_engineer",
            "frontend_engineer": "frontend_engineer",
            "integration_agent": "integration_agent",
            "post_agent": "post_agent",
        }
    )
    
    # After post_agent, re-retrieve context and route via supervisor
    workflow.add_edge("post_agent", "context_retriever")
    
    # After advance_step, re-retrieve context and route via supervisor
    workflow.add_edge("advance_step", "context_retriever")
    
    # After memory storage, finalize and end
    workflow.add_edge("store_memory", "finalize")
    workflow.add_edge("finalize", END)
    
    # Compile with optional checkpointer and Human-in-the-Loop breakpoint
    compile_kwargs = {}
    if checkpointer:
        compile_kwargs["checkpointer"] = checkpointer
        
        # Apply Autonomy Slider settings
        autonomy = getattr(settings, "AUTONOMY_LEVEL", "fully_autonomous")
        if autonomy == "confirm_every_step":
            compile_kwargs["interrupt_after"] = ["plan", "post_agent"]
        elif autonomy == "batch_approve":
            compile_kwargs["interrupt_after"] = ["plan"]
        else:
            # fully_autonomous
            compile_kwargs["interrupt_after"] = []
    
    return workflow.compile(**compile_kwargs)


# ================================================================
# Public API — Drop-in replacements for old workflows
# ================================================================

class UnifiedWorkflow:
    """
    Main workflow class. Replaces:
    - workflow.py (ProjectManagerWorkflow)
    - phase2_workflow.py (AutoPilotWorkflow)
    - workflow_supervisor.py (SupervisorWorkflow)
    """
    
    def __init__(self, enable_checkpointing: bool = True):
        self.checkpointer = None
        if enable_checkpointing:
            if HAS_SQLITE_SAVER:
                # Continuous persistence to disk
                db_path = os.path.join(settings.CHROMA_DB_PATH, "checkpoints.sqlite")
                conn = sqlite3.connect(db_path, check_same_thread=False)
                self.checkpointer = SqliteSaver(conn)
            else:
                self.checkpointer = MemorySaver()
                
        self.graph = build_unified_workflow(self.checkpointer)
    
    def run(self, user_request: str, dataset_path: str = None) -> SharedState:
        """
        Run the complete workflow synchronously.
        
        Args:
            user_request: The user's request in plain English.
            dataset_path: Optional path to dataset file.
            
        Returns:
            Final SharedState with all artifacts and results.
        """
        initial_state = SharedState(user_request=user_request)
        if dataset_path:
            initial_state.dataset_path = dataset_path
        
        config = {"configurable": {"thread_id": initial_state.project_id or str(uuid.uuid4())}}
        
        result = self.graph.invoke(initial_state, config=config)
        
        if isinstance(result, dict):
            return SharedState(**result)
        return result
    
    async def run_async(self, user_request: str, dataset_path: str = None, mode: str = "agent", resume_from_plan: bool = False, thread_id: str = None) -> SharedState:
        """
        Run the complete workflow asynchronously.
        If resume_from_plan is True, it continues execution from the checkpoint.
        """
        config = {"configurable": {"thread_id": thread_id or str(uuid.uuid4())}}
        
        if resume_from_plan:
            # Resume from checkpoint
            result = await asyncio.to_thread(self.graph.invoke, None, config)
        else:
            initial_state = SharedState(user_request=user_request, mode=mode)
            if dataset_path:
                initial_state.dataset_path = dataset_path
            
            result = await asyncio.to_thread(self.graph.invoke, initial_state, config)
        
        if isinstance(result, dict):
            return SharedState(**result)
        return result
        
    async def run_async_stream(self, user_request: str, dataset_path: str = None, mode: str = "agent", resume_from_plan: bool = False, thread_id: str = None):
        """
        Run the complete workflow asynchronously and yield stream updates.
        Yields (node_name, state_update_dict)
        """
        config = {"configurable": {"thread_id": thread_id or str(uuid.uuid4())}}
        
        if resume_from_plan:
            async for event in self.graph.astream(None, config, stream_mode="updates"):
                for node_name, state_update in event.items():
                    yield node_name, state_update
        else:
            initial_state = SharedState(user_request=user_request, mode=mode)
            if dataset_path:
                initial_state.dataset_path = dataset_path
            async for event in self.graph.astream(initial_state, config, stream_mode="updates"):
                for node_name, state_update in event.items():
                    yield node_name, state_update

    def get_state(self, thread_id: str) -> SharedState:
        config = {"configurable": {"thread_id": thread_id}}
        state_dict = self.graph.get_state(config).values
        if isinstance(state_dict, dict):
            return SharedState(**state_dict)
        return state_dict


# ================================================================
# Backward-Compatible Wrappers
# ================================================================

_workflow_instance = None

def _get_workflow() -> UnifiedWorkflow:
    """Lazy singleton for the workflow."""
    global _workflow_instance
    if _workflow_instance is None:
        _workflow_instance = UnifiedWorkflow()
    return _workflow_instance


async def run_planning_workflow(user_request: str, mode: str = "agent", thread_id: str = None) -> SharedState:
    """
    Backward-compatible async wrapper.
    Used by: routes.py, ws.py
    """
    workflow = _get_workflow()
    return await workflow.run_async(user_request, mode=mode, thread_id=thread_id)


def create_autopilot_workflow(memory=None):
    """
    Backward-compatible factory.
    Used by: ws.py (phase2_workflow import)
    """
    return _get_workflow()


def create_supervisor_workflow(memory=None, error_memory=None):
    """
    Backward-compatible factory.
    Used by: external callers of workflow_supervisor.py
    """
    return _get_workflow()
