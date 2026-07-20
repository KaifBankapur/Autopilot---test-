"""
search_codebase tool — Semantic search over the indexed codebase.

Wraps the existing CodebaseIndexer to provide context retrieval
as a tool that agents can call within the agentic loop.
"""
from .base import Tool, ToolResult
from .registry import tool_registry


class SearchCodebaseTool(Tool):
    """Search the codebase for relevant code using semantic similarity."""

    @property
    def name(self) -> str:
        return "search_codebase"

    @property
    def description(self) -> str:
        return (
            "Search the codebase for code relevant to a query using semantic similarity. "
            "Use this to find existing implementations, understand patterns, "
            "or locate files related to a task before making changes. "
            "Returns relevant code chunks ranked by similarity."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Natural language description of what you're looking for (e.g., 'database connection setup', 'authentication middleware').",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of results to return. Defaults to 10.",
                },
            },
            "required": ["query"],
        }

    def execute(self, query: str, max_results: int = 10, **kwargs) -> ToolResult:
        try:
            from ..core.codebase_indexer import codebase_indexer

            context = codebase_indexer.get_context_for_task(
                task_description=query,
                max_chunks=max_results,
                max_context_chars=12000,
            )

            if not context or context.strip() == "":
                return ToolResult(
                    success=True,
                    output="No relevant code found in the codebase for this query.",
                    metadata={"results_count": 0},
                )

            return ToolResult(
                success=True,
                output=context,
                metadata={"results_count": context.count("---")},  # Rough count
            )
        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Codebase search failed: {e}. The indexer may not be initialized.",
            )


# Auto-register
tool_registry.register(SearchCodebaseTool())
