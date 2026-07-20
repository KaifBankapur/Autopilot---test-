"""
read_file tool — Reads file contents from the workspace.

Security: Restricted to workspace directory via safe_join.
"""
import os
from .base import Tool, ToolResult
from .registry import tool_registry
from ..api.security import safe_join


class ReadFileTool(Tool):
    """Read the contents of a file within the workspace."""

    @property
    def name(self) -> str:
        return "read_file"

    @property
    def description(self) -> str:
        return (
            "Read the contents of a file at the given path. "
            "Use this to understand existing code before making changes. "
            "Returns the full file content as a string. "
            "Path is relative to the workspace root."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative file path to read (e.g., 'main.py', 'src/utils.py')",
                },
                "max_lines": {
                    "type": "integer",
                    "description": "Maximum number of lines to return. Defaults to 500. Use lower values for large files.",
                },
            },
            "required": ["path"],
        }

    def execute(self, path: str, max_lines: int = 500, **kwargs) -> ToolResult:
        workspace = os.getcwd()
        try:
            safe_path = safe_join(workspace, path)
        except Exception as e:
            return ToolResult(success=False, error=f"Path traversal blocked: {e}")

        if not os.path.exists(safe_path):
            return ToolResult(success=False, error=f"File not found: {path}")

        if not os.path.isfile(safe_path):
            return ToolResult(success=False, error=f"Not a file: {path}")

        try:
            size_mb = os.path.getsize(safe_path) / (1024 * 1024)
            if size_mb > 10:
                return ToolResult(
                    success=False,
                    error=f"File too large ({size_mb:.1f}MB). Max 10MB.",
                )

            with open(safe_path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()

            total_lines = len(lines)
            truncated = total_lines > max_lines
            
            # Format with line numbers (1-indexed)
            numbered_lines = []
            for i, line in enumerate(lines[:max_lines], 1):
                # Remove trailing newline to avoid double spacing
                clean_line = line.rstrip('\n')
                numbered_lines.append(f"{i} | {clean_line}")
                
            content = "\n".join(numbered_lines)

            if truncated:
                content += f"\n\n[... truncated at {max_lines}/{total_lines} lines ...]"

            return ToolResult(
                success=True,
                output=content,
                metadata={"total_lines": total_lines, "truncated": truncated},
            )
        except Exception as e:
            return ToolResult(success=False, error=f"Failed to read file: {e}")


# Auto-register
tool_registry.register(ReadFileTool())
