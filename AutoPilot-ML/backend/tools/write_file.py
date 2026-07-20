"""
write_file tool — Creates or overwrites files in the workspace.

Security: Restricted to the generated_apps/ directory via safe_join.
"""
import os
from .base import Tool, ToolResult
from .registry import tool_registry
from ..api.security import safe_join


class WriteFileTool(Tool):
    """Create or overwrite a file in the workspace."""

    @property
    def name(self) -> str:
        return "write_file"

    @property
    def description(self) -> str:
        return (
            "Create a new file or completely overwrite an existing file. "
            "Use this when you need to write a complete file from scratch. "
            "For small targeted edits to existing files, prefer the apply_patch tool. "
            "Path is relative to the workspace root. Parent directories are created automatically."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative file path to write (e.g., 'generated_apps/backend/main.py')",
                },
                "content": {
                    "type": "string",
                    "description": "The full content to write to the file.",
                },
            },
            "required": ["path", "content"],
        }

    def execute(self, path: str, content: str, **kwargs) -> ToolResult:
        workspace = os.getcwd()
        try:
            safe_path = safe_join(workspace, path)
        except Exception as e:
            return ToolResult(success=False, error=f"Path traversal blocked: {e}")

        try:
            os.makedirs(os.path.dirname(safe_path), exist_ok=True)
            with open(safe_path, "w", encoding="utf-8") as f:
                f.write(content)

            return ToolResult(
                success=True,
                output=f"Successfully wrote {len(content)} chars to {path}",
                metadata={"path": safe_path, "size_bytes": len(content.encode("utf-8"))},
            )
        except Exception as e:
            return ToolResult(success=False, error=f"Failed to write file: {e}")


# Auto-register
tool_registry.register(WriteFileTool())
