"""
Shared state for AutoPilot-ML v2.

Enhanced with:
- Full message history (conversation ledger between agents)
- Typed step results
- Workflow metrics tracking
- Checkpoint-friendly serialization
"""
from typing import Dict, Any, List, Optional, Annotated
from datetime import datetime
from pydantic import BaseModel, Field, PrivateAttr
from operator import add

from .schemas.agent_outputs import (
    AgentMessage,
    StepResult,
    StepStatus,
    WorkflowMetrics,
    AnalysisResult,
    PlanStep,
)


class SharedState(BaseModel):
    """Shared state for the AutoPilot-ML workflow."""
    
    # Original user request
    user_request: str = Field(..., description="Original user request in plain English")
    
    # Execution mode (chat | architect | agent)
    mode: str = Field(default="agent", description="The execution mode for the workflow")
    
    # Metadata and tracking
    project_id: Optional[str] = Field(default=None, description="Unique ID for this project")
    app_category: Optional[str] = Field(default=None, description="Categorization of the requested app")
    analysis_source: Optional[str] = Field(default=None, description="Source of analysis ('llm' or 'fallback')")
    plan_source: Optional[str] = Field(default=None, description="Source of plan ('llm' or 'fallback')")
    technologies: Optional[List[str]] = Field(default=None, description="List of detected technologies")
    created_at: Optional[str] = Field(default=None, description="ISO timestamp of creation")
    completed_at: Optional[str] = Field(default=None, description="ISO timestamp of completion")
    
    # Analysis results
    analysis: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Analysis results (problem type, data needs, requirements)"
    )
    
    # Typed analysis (v2 — used alongside raw dict for backward compat)
    typed_analysis: Optional[AnalysisResult] = Field(
        default=None,
        description="Pydantic-validated analysis result"
    )
    
    # Plan (list of steps)
    plan: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Step-by-step plan as a list of tasks"
    )
    
    # Typed plan (v2)
    typed_plan: Optional[List[PlanStep]] = Field(
        default=None,
        description="Pydantic-validated plan steps"
    )
    
    # Memory results (similar past projects)
    memory_results: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Similar past projects retrieved from vector memory"
    )
    
    # Phase 2: Inputs for agents
    dataset_path: Optional[str] = Field(
        default=None,
        description="Path to dataset file (CSV/Excel) for ML training"
    )
    dataset_source: Optional[str] = Field(
        default=None,
        description="Source of the dataset ('user_provided', 'user_provided_repaired', or 'synthetic')"
    )
    dataset_resolution_log: List[str] = Field(
        default_factory=list,
        description="Log of resolution steps taken by the DataResolutionAgent"
    )
    synthetic_spec: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Specification used to generate synthetic data if applicable"
    )
    
    # Phase 2: Artifacts from specialized agents
    artifacts: Dict[str, Any] = Field(
        default_factory=dict,
        description="Artifacts accumulated from all agents (model, code, etc.)"
    )
    
    # Outputs from later agents (legacy, kept for backward compatibility)
    outputs: Dict[str, Any] = Field(
        default_factory=dict,
        description="Outputs from specialized agents (model path, code files, etc.)"
    )
    
    # Status and error messages
    status: str = Field(default="pending", description="Current status")
    error: Optional[str] = Field(default=None, description="Error message if any")
    
    # Metadata
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata"
    )
    
    # ================================================================
    # v2 Additions — Message History & Typed Results
    # ================================================================
    
    # Conversation ledger — immutable log of all agent communications
    messages: Annotated[List[AgentMessage], add] = Field(
        default_factory=list,
        description="Ordered log of all agent messages and thoughts"
    )
    
    # Transient storage for new messages generated during a node execution
    _pending_messages: List[AgentMessage] = PrivateAttr(default_factory=list)
    
    # Step-level execution results
    step_results: Dict[str, StepResult] = Field(
        default_factory=dict,
        description="Results keyed by step name"
    )
    
    # Workflow progress
    current_step_index: int = Field(
        default=0,
        description="Index of the step currently being executed"
    )
    
    # Workflow-level telemetry
    workflow_metrics: WorkflowMetrics = Field(
        default_factory=WorkflowMetrics,
        description="Aggregated metrics for the entire workflow run"
    )
    
    # ================================================================
    # Helper methods
    # ================================================================
    
    def update_artifact(self, key: str, value: Any) -> None:
        """Update an artifact in the artifacts dictionary."""
        self.artifacts[key] = value
        # Also update outputs for backward compatibility
        self.outputs[key] = value
    
    def get_artifact(self, key: str, default: Any = None) -> Any:
        """Get an artifact from the artifacts dictionary."""
        return self.artifacts.get(key, default)
    
    def add_message(
        self, 
        role: str, 
        content: str, 
        message_type: str = "info",
        **kwargs
    ) -> None:
        """Queue a message to be added to the conversation ledger."""
        msg = AgentMessage(
            role=role,
            content=content,
            message_type=message_type,
            metadata=kwargs
        )
        self._pending_messages.append(msg)
        
    def consume_pending_messages(self) -> List[AgentMessage]:
        """Return and clear pending messages for LangGraph state updates."""
        msgs = list(self._pending_messages)
        self._pending_messages.clear()
        return msgs
    
    def record_step_result(
        self,
        step_name: str,
        agent: str,
        status: StepStatus,
        message: str = "",
        error: Optional[str] = None,
        attempt_count: int = 1,
        duration_seconds: float = 0.0,
        artifacts_produced: Optional[List[str]] = None
    ) -> None:
        """Record the result of executing a plan step."""
        result = StepResult(
            step_name=step_name,
            agent=agent,
            status=status,
            attempt_count=attempt_count,
            message=message,
            error=error,
            artifacts_produced=artifacts_produced or [],
            duration_seconds=duration_seconds
        )
        self.step_results[step_name] = result
        
        # Update workflow metrics
        if status == StepStatus.SUCCESS:
            self.workflow_metrics.steps_completed += 1
        elif status == StepStatus.FAILED:
            self.workflow_metrics.steps_failed += 1
        elif status == StepStatus.SKIPPED:
            self.workflow_metrics.steps_skipped += 1
        
        if attempt_count > 1:
            self.workflow_metrics.retries_total += (attempt_count - 1)
    
    def get_message_history(self, role: Optional[str] = None, limit: int = 50) -> List[AgentMessage]:
        """Get recent messages, optionally filtered by role."""
        msgs = self.messages
        if role:
            msgs = [m for m in msgs if m.role == role]
        return msgs[-limit:]
    
    def get_execution_summary(self) -> Dict[str, Any]:
        """Get a summary of all step executions."""
        return {
            "total_steps": len(self.step_results),
            "completed": sum(1 for r in self.step_results.values() if r.status == StepStatus.SUCCESS),
            "failed": sum(1 for r in self.step_results.values() if r.status == StepStatus.FAILED),
            "skipped": sum(1 for r in self.step_results.values() if r.status == StepStatus.SKIPPED),
            "total_retries": self.workflow_metrics.retries_total,
            "total_duration_seconds": sum(r.duration_seconds for r in self.step_results.values()),
            "steps": {
                name: {
                    "status": r.status.value,
                    "attempts": r.attempt_count,
                    "duration": r.duration_seconds,
                    "error": r.error
                }
                for name, r in self.step_results.items()
            }
        }