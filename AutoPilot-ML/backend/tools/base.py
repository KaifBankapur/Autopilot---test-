"""
Base Tool class and ToolResult for the AutoPilot-ML agentic loop.

Every tool inherits from Tool and implements:
  - name: str
  - description: str
  - parameters: dict (JSON Schema for the function's arguments)
  - execute(**kwargs) -> ToolResult

The tool's parameters schema is used to generate the Ollama-compatible
`tools` array passed to `chat_with_tools()`.
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class ToolResult(BaseModel):
    """Result of executing a tool."""
    success: bool = True
    output: str = ""
    error: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    duration_seconds: float = 0.0

    def to_message_content(self) -> str:
        """Format this result as content for a tool-result message."""
        if self.success:
            return self.output if self.output else "(no output)"
        else:
            return f"ERROR: {self.error}"


class Tool(ABC):
    """Abstract base class for all agentic tools.
    
    Subclasses must implement:
      - name: Tool identifier (must match what the LLM calls)
      - description: Human-readable description for the LLM
      - parameters: JSON Schema dict describing the arguments
      - execute(**kwargs): The actual implementation
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique tool name (e.g. 'read_file')."""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """Description shown to the LLM to explain what this tool does."""
        ...

    @property
    @abstractmethod
    def parameters(self) -> Dict[str, Any]:
        """JSON Schema for the function's parameters.
        
        Example:
            {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path to read"},
                },
                "required": ["path"]
            }
        """
        ...

    @abstractmethod
    def execute(self, **kwargs) -> ToolResult:
        """Execute the tool with the given arguments."""
        ...

    def safe_execute(self, **kwargs) -> ToolResult:
        """Execute with timing and error catching."""
        start = time.time()
        try:
            result = self.execute(**kwargs)
            result.duration_seconds = round(time.time() - start, 3)
            return result
        except Exception as e:
            return ToolResult(
                success=False,
                error=f"{type(e).__name__}: {str(e)[:500]}",
                duration_seconds=round(time.time() - start, 3),
            )

    def to_ollama_tool(self) -> Dict[str, Any]:
        """Convert this tool to the Ollama tool-calling format.
        
        Returns the dict structure that Ollama expects in the `tools` parameter:
        {
            "type": "function",
            "function": {
                "name": "...",
                "description": "...",
                "parameters": { ... json schema ... }
            }
        }
        """
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }
