"""
API Routes for AutoPilot-ML.
"""
from fastapi import APIRouter, HTTPException, Depends
from datetime import datetime

from .schemas import (
    BuildRequest, 
    BuildResponse, 
    HealthResponse, 
    MemoryStatsResponse
)
from ..services.llm_service import llm_service
from ..memory.vector_memory import vector_memory
from ..workflow_v2 import run_planning_workflow
from ..config import settings
from ..logging_config import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/api")

@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Deep health check endpoint."""
    llm_ok = llm_service.is_available()
    mem_ok = vector_memory.is_healthy()
    status = "ok" if (llm_ok and mem_ok) else "degraded"
    
    return HealthResponse(
        status=status,
        version=settings.APP_VERSION,
        llm_available=llm_ok,
        memory_healthy=mem_ok
    )

@router.get("/memory/stats", response_model=MemoryStatsResponse)
async def memory_stats():
    """Get stats for the vector memory."""
    stats = vector_memory.get_stats()
    return MemoryStatsResponse(**stats)

@router.get("/models")
async def get_models():
    """Get list of available Ollama models."""
    try:
        models_response = llm_service.client.list()
        models = []
        if hasattr(models_response, 'models'):
            for m in models_response.models:
                name = m.model if hasattr(m, 'model') else m.name
                models.append({"id": name, "name": name})
        elif isinstance(models_response, dict) and "models" in models_response:
            for m in models_response["models"]:
                name = m.get("model") or m.get("name")
                models.append({"id": name, "name": name})
        return {"models": models}
    except Exception as e:
        logger.warning(f"Failed to fetch models: {e}")
        return {"models": [{"id": settings.DEFAULT_LLM_MODEL, "name": f"{settings.DEFAULT_LLM_MODEL} (Default)"}]}

@router.post("/build", response_model=BuildResponse)
async def build_project(request: BuildRequest):
    """
    Main endpoint to trigger the AutoPilot-ML workflow.
    Executes the robust LangGraph planning workflow.
    """
    logger.info("Received build request", request=request.user_request[:50])
    
    # Run the workflow asynchronously (it internally uses to_thread for blocking ops)
    state = await run_planning_workflow(request.user_request, mode=request.mode)
    
    # Construct response matching schema
    return BuildResponse(
        project_id=state.project_id or "unknown",
        status=state.status,
        category=state.app_category or "unknown",
        analysis=state.analysis or {},
        plan=state.plan or [],
        memory_matches=len(state.memory_results or []),
        message="Workflow completed successfully."
    )