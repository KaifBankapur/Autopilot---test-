"""
Strict Pydantic schemas for all agent inputs and outputs.

These replace the previous approach of raw json.loads() on LLM output.
Every agent must validate its output against these schemas before proceeding.
If validation fails, the error is fed back to the LLM for self-correction.
"""
from typing import Dict, Any, List, Optional, Literal
from pydantic import BaseModel, Field, field_validator
from datetime import datetime
from enum import Enum


# ================================================================
# Enums
# ================================================================

class Complexity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class AgentName(str, Enum):
    ML_ENGINEER = "ml_engineer"
    BACKEND_ENGINEER = "backend_engineer"
    FRONTEND_ENGINEER = "frontend_engineer"
    INTEGRATION_AGENT = "integration_agent"
    DATA_RESOLUTION = "data_resolution"


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    RETRYING = "retrying"


# ================================================================
# Analysis Schemas
# ================================================================

class RequirementsSpec(BaseModel):
    """What the project needs."""
    web_interface: bool = False
    database: bool = False
    api: bool = True
    three_d_graphics: bool = Field(default=False, alias="3d_graphics")
    ml_model: bool = False

    model_config = {"populate_by_name": True}


class AnalysisResult(BaseModel):
    """Output of the Project Manager's analysis phase."""
    problem_type: str = Field(
        ..., description="Type of problem (e.g., classification, regression, 3d_website, rest_api)"
    )
    data_needs: List[str] = Field(
        default_factory=list, description="Data requirements for the project"
    )
    requirements: RequirementsSpec = Field(
        default_factory=RequirementsSpec, description="Technical requirements"
    )
    complexity: Complexity = Field(
        default=Complexity.MEDIUM, description="Estimated complexity"
    )
    estimated_steps: int = Field(
        default=4, ge=1, le=20, description="Estimated number of execution steps"
    )
    key_technologies: List[str] = Field(
        default_factory=list, description="Technologies to be used"
    )
    summary: str = Field(
        default="", description="Brief summary of the analysis"
    )


# ================================================================
# Planning Schemas
# ================================================================

class PlanStep(BaseModel):
    """A single step in the execution plan."""
    name: str = Field(..., description="Short identifier for this step")
    agent: AgentName = Field(..., description="Which agent executes this step")
    description: str = Field(
        ..., min_length=10, description="Detailed instruction for the agent"
    )
    dependencies: List[str] = Field(
        default_factory=list, description="Names of steps that must complete first"
    )
    optional: bool = Field(
        default=False, description="Whether this step can be skipped on failure"
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Ensure step names are clean identifiers."""
        return v.strip().lower().replace(" ", "_")


class ProjectPlan(BaseModel):
    """Complete execution plan output by the Project Manager."""
    steps: List[PlanStep] = Field(
        ..., min_length=1, description="Ordered list of execution steps"
    )
    estimated_duration_minutes: int = Field(
        default=10, ge=1, description="Estimated total duration"
    )


# ================================================================
# Code Generation Schemas
# ================================================================

class GeneratedFile(BaseModel):
    """A single generated file."""
    path: str = Field(..., description="Relative file path (e.g., 'main.py', 'src/App.jsx')")
    content: str = Field(..., min_length=1, description="File content")
    language: str = Field(default="text", description="Programming language")


class BackendGenerationResult(BaseModel):
    """Output of the Backend Engineer."""
    main_code: str = Field(..., min_length=50, description="FastAPI main.py code")
    requirements: str = Field(..., description="pip requirements content")
    additional_files: List[GeneratedFile] = Field(
        default_factory=list, description="Any additional files"
    )
    entry_point: str = Field(default="main.py", description="Main entry file")
    port: int = Field(default=8000, ge=1024, le=65535, description="Server port")


class FrontendGenerationResult(BaseModel):
    """Output of the Frontend Engineer."""
    files: Dict[str, str] = Field(
        ..., min_length=1, description="Map of filepath -> content"
    )
    entry_point: str = Field(default="index.html", description="Main entry file")
    port: int = Field(default=5173, ge=1024, le=65535, description="Dev server port")
    is_node_project: bool = Field(default=False, description="Whether it uses npm/node")


class MLGenerationResult(BaseModel):
    """Output of the ML Engineer's code generation (not execution)."""
    training_code: str = Field(..., min_length=50, description="Training script code")
    problem_type: str = Field(default="regression", description="ML problem type")
    model_save_path: str = Field(
        default="generated_apps/models/model.pkl",
        description="Where the model will be saved"
    )


# ================================================================
# Step Execution Result
# ================================================================

class ReviewResult(BaseModel):
    """Output of the Reviewer Agent."""
    approved: bool = Field(..., description="Whether the code meets all quality standards.")
    feedback: str = Field(..., description="Detailed feedback or list of required changes if not approved.")
    
class StepResult(BaseModel):
    """Result of executing a single plan step."""
    step_name: str
    agent: str
    status: StepStatus
    attempt_count: int = 1
    message: str = ""
    error: Optional[str] = None
    artifacts_produced: List[str] = Field(default_factory=list)
    duration_seconds: float = 0.0
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ================================================================
# Agent Message (for state history / conversation ledger)
# ================================================================

class AgentMessage(BaseModel):
    """A single message in the agent conversation ledger."""
    role: str = Field(
        ..., description="Who sent this message (supervisor, ml_engineer, backend_engineer, etc.)"
    )
    content: str = Field(..., description="Message content")
    message_type: str = Field(
        default="info",
        description="Type: info, plan, code, error, validation, thought"
    )
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)


# ================================================================
# Telemetry
# ================================================================

class LLMCallMetrics(BaseModel):
    """Metrics for a single LLM call."""
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_seconds: float = 0.0
    success: bool = True
    error: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class WorkflowMetrics(BaseModel):
    """Aggregated metrics for an entire workflow run."""
    total_llm_calls: int = 0
    total_tokens: int = 0
    total_latency_seconds: float = 0.0
    steps_completed: int = 0
    steps_failed: int = 0
    steps_skipped: int = 0
    retries_total: int = 0
    llm_calls: List[LLMCallMetrics] = Field(default_factory=list)

    def add_call(self, metrics: LLMCallMetrics):
        """Add an LLM call to the aggregated metrics."""
        self.llm_calls.append(metrics)
        self.total_llm_calls += 1
        self.total_tokens += metrics.total_tokens
        self.total_latency_seconds += metrics.latency_seconds
