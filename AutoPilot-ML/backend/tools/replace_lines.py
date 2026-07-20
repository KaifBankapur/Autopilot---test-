"""
replace_lines tool — Edit files by replacing specific line ranges.

This is much more reliable for small local LLMs than exact string matching
because read_file provides exact line numbers.
"""
import os
from .base import Tool, ToolResult
from .registry import tool_registry
from ..api.security import safe_join


class ReplaceLinesTool(Tool):
    """Replace a specific range of lines in a file with new content."""

    @property
    def name(self) -> str:
        return "replace_lines"

    @property
    def description(self) -> str:
        return (
            "Replace a specific range of lines in an existing file with new content. "
            "This is the preferred way to edit files. "
            "Use read_file first to see the line numbers, then specify start_line and end_line (inclusive, 1-indexed). "
            "To insert without replacing, set start_line and end_line to the same number. "
            "To delete, set new_content to an empty string."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative file path to edit.",
                },
                "start_line": {
                    "type": "integer",
                    "description": "The first line number to replace (1-indexed, inclusive).",
                },
                "end_line": {
                    "type": "integer",
                    "description": "The last line number to replace (1-indexed, inclusive).",
                },
                "new_content": {
                    "type": "string",
                    "description": "The new code to insert in place of those lines.",
                },
            },
            "required": ["path", "start_line", "end_line", "new_content"],
        }

    def execute(self, path: str, start_line: int, end_line: int, new_content: str, **kwargs) -> ToolResult:
        workspace = os.getcwd()
        try:
            safe_path = safe_join(workspace, path)
        except Exception as e:
            return ToolResult(success=False, error=f"Path traversal blocked: {e}")

        if not os.path.exists(safe_path):
            return ToolResult(success=False, error=f"File not found: {path}")

        if start_line < 1 or end_line < 1:
            return ToolResult(success=False, error="Line numbers must be 1-indexed (>= 1).")
            
        if start_line > end_line:
            return ToolResult(success=False, error="start_line cannot be greater than end_line.")

        try:
            with open(safe_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
                
            total_lines = len(lines)
            
            if start_line > total_lines + 1:
                return ToolResult(
                    success=False, 
                    error=f"start_line ({start_line}) is beyond the end of the file ({total_lines} lines)."
                )
                
            # Convert to 0-indexed for Python list slicing
            start_idx = start_line - 1
            end_idx = min(end_line, total_lines)
            
            # Ensure new_content ends with a newline if it's replacing lines
            if new_content and not new_content.endswith('\n'):
                new_content += '\n'
                
            # Perform the replacement
            new_lines = lines[:start_idx] + [new_content] if new_content else lines[:start_idx]
            new_lines += lines[end_idx:]
            
            with open(safe_path, "w", encoding="utf-8") as f:
                f.writelines(new_lines)
                
            return ToolResult(
                success=True,
                output=f"Successfully replaced lines {start_line} to {end_line} in {path}.",
                metadata={"path": safe_path, "lines_removed": end_idx - start_idx, "new_lines": new_content.count('\n')}
            )
        except Exception as e:
            return ToolResult(success=False, error=f"Failed to replace lines: {e}")


# Auto-register
tool_registry.register(ReplaceLinesTool())
