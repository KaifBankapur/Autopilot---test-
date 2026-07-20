"""
Tool Registry — singleton that holds all registered tools.

Tools register themselves at import time. The agentic loop queries
the registry to get:
  - The Ollama-compatible tools array for `chat_with_tools()`
  - The tool executor for a given tool name
"""
from __future__ import annotations

from typing import Dict, List, Optional, Set, Any
from .base import Tool, ToolResult

from ..logging_config import get_logger

logger = get_logger(__name__)


class ToolRegistry:
    """Global registry of available tools."""

    def __init__(self):
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """Register a tool instance."""
        if tool.name in self._tools:
            logger.warning(f"Tool '{tool.name}' is being re-registered (overwriting).")
        self._tools[tool.name] = tool
        logger.info(f"Tool registered: {tool.name}")

    def get(self, name: str) -> Optional[Tool]:
        """Get a tool by name."""
        return self._tools.get(name)

    def execute(self, name: str, **kwargs) -> ToolResult:
        """Execute a tool by name with given arguments."""
        tool = self._tools.get(name)
        if not tool:
            return ToolResult(
                success=False,
                error=f"Unknown tool: '{name}'. Available tools: {list(self._tools.keys())}",
            )
        return tool.safe_execute(**kwargs)

    def get_ollama_tools(self, subset: Optional[Set[str]] = None) -> List[Dict[str, Any]]:
        """Get the Ollama-compatible tools array.
        
        Args:
            subset: Optional set of tool names to include. If None, all tools are returned.
        """
        tools = []
        for name, tool in self._tools.items():
            if subset is None or name in subset:
                tools.append(tool.to_ollama_tool())
        return tools

    @property
    def tool_names(self) -> List[str]:
        """List all registered tool names."""
        return list(self._tools.keys())

    def __len__(self) -> int:
        return len(self._tools)

    def __contains__(self, name: str) -> bool:
        return name in self._tools


# Singleton
tool_registry = ToolRegistry()
