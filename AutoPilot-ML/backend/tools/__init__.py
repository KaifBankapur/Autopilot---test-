"""
AutoPilot-ML Tool System.

Provides a registry of tools that agents can call during their agentic loop.
Each tool is a callable with a well-defined JSON schema for the LLM's
tool-calling interface (compatible with Ollama's native tool support).
"""
from .registry import ToolRegistry, tool_registry
from .base import Tool, ToolResult

__all__ = ["ToolRegistry", "tool_registry", "Tool", "ToolResult"]
