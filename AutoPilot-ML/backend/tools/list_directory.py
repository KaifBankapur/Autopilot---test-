"""
list_directory tool — List files and directories in the workspace.
"""
import os
from .base import Tool, ToolResult
from .registry import tool_registry
from ..api.security import safe_join


class ListDirectoryTool(Tool):
    """List files and subdirectories in a directory."""

    @property
    def name(self) -> str:
        return "list_directory"

    @property
    def description(self) -> str:
        return (
            "List all files and subdirectories in a given directory. "
            "Use this to understand the project structure before reading or modifying files. "
            "Path is relative to the workspace root. Use '.' for the root."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative directory path (e.g., '.', 'src', 'generated_apps/backend').",
                },
                "recursive": {
                    "type": "boolean",
                    "description": "Whether to list recursively. Defaults to false.",
                },
                "max_depth": {
                    "type": "integer",
                    "description": "Maximum depth for recursive listing. Defaults to 3.",
                },
            },
            "required": ["path"],
        }

    def execute(self, path: str = ".", recursive: bool = False, max_depth: int = 3, **kwargs) -> ToolResult:
        workspace = os.getcwd()
        try:
            safe_path = safe_join(workspace, path)
        except Exception as e:
            return ToolResult(success=False, error=f"Path traversal blocked: {e}")

        if not os.path.exists(safe_path):
            return ToolResult(success=False, error=f"Directory not found: {path}")

        if not os.path.isdir(safe_path):
            return ToolResult(success=False, error=f"Not a directory: {path}")

        try:
            entries = []
            if recursive:
                self._walk_dir(safe_path, entries, workspace, depth=0, max_depth=max_depth)
            else:
                for item in sorted(os.listdir(safe_path)):
                    full_path = os.path.join(safe_path, item)
                    rel_path = os.path.relpath(full_path, workspace)
                    if os.path.isdir(full_path):
                        n_children = len(os.listdir(full_path))
                        entries.append(f"📁 {rel_path}/ ({n_children} items)")
                    else:
                        size = os.path.getsize(full_path)
                        entries.append(f"📄 {rel_path} ({self._format_size(size)})")

            output = f"Directory: {path}\n"
            output += f"Total entries: {len(entries)}\n\n"
            output += "\n".join(entries[:200])  # Cap output

            if len(entries) > 200:
                output += f"\n\n... and {len(entries) - 200} more entries"

            return ToolResult(
                success=True,
                output=output,
                metadata={"count": len(entries)},
            )
        except Exception as e:
            return ToolResult(success=False, error=f"Failed to list directory: {e}")

    def _walk_dir(self, dir_path: str, entries: list, workspace: str, depth: int, max_depth: int):
        """Recursively walk a directory."""
        if depth > max_depth:
            return
        try:
            for item in sorted(os.listdir(dir_path)):
                if item.startswith(".") and item not in (".env",):
                    continue  # Skip hidden files except .env
                full_path = os.path.join(dir_path, item)
                rel_path = os.path.relpath(full_path, workspace)
                indent = "  " * depth
                if os.path.isdir(full_path):
                    entries.append(f"{indent}📁 {rel_path}/")
                    self._walk_dir(full_path, entries, workspace, depth + 1, max_depth)
                else:
                    size = os.path.getsize(full_path)
                    entries.append(f"{indent}📄 {rel_path} ({self._format_size(size)})")
        except PermissionError:
            entries.append(f"{'  ' * depth}⛔ {os.path.relpath(dir_path, workspace)}/ (permission denied)")

    @staticmethod
    def _format_size(bytes_size: int) -> str:
        """Format file size in human-readable format."""
        if bytes_size < 1024:
            return f"{bytes_size}B"
        elif bytes_size < 1024 * 1024:
            return f"{bytes_size/1024:.1f}KB"
        else:
            return f"{bytes_size/(1024*1024):.1f}MB"


# Auto-register
tool_registry.register(ListDirectoryTool())
