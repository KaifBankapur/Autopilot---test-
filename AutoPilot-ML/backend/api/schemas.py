"""
Pydantic schemas for AutoPilot-ML API.
"""
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

class BuildRequest(BaseModel):
    user_request: str = Field(..., min_length=10, max_length=2000, description="The user's project request.")
    mode: str = Field(default="agent", description="The mode of execution: chat, architect, or agent.")

class PlanStep(BaseModel):
    name: str
    agent: str
    description: str

class AnalysisResult(BaseModel):
    problem_type: str
    data_needs: List[str]
    requirements: Dict[str, bool]
    complexity: str
    estimated_steps: int

class MemoryMatch(BaseModel):
    id: str
    user_request: str
    plan: List[Dict[str, Any]]
    generated_code: str
    metadata: Dict[str, Any]
    similarity_score: float

class BuildResponse(BaseModel):
    project_id: str
    status: str
    category: str
    analysis: AnalysisResult
    plan: List[PlanStep]
    memory_matches: int
    message: str

class HealthResponse(BaseModel):
    status: str
    version: str
    llm_available: bool
    memory_healthy: bool

class MemoryStatsResponse(BaseModel):
    healthy: bool
    project_count: int
    persist_directory: Optional[str] = None
    error: Optional[str] = None

class ErrorResponse(BaseModel):
    error: str
    message: str
    details: Optional[Dict[str, Any]] = None
    request_id: Optional[str] = None
