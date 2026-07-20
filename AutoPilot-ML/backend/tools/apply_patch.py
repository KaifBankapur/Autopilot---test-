"""
apply_patch tool — Targeted string replacement in files.

This is the key tool that makes agents edit like Cursor/Claude:
instead of regenerating 500 lines, they replace just the 3 lines that need fixing.
"""
import os
from .base import Tool, ToolResult
from .registry import tool_registry
from ..api.security import safe_join


class ApplyPatchTool(Tool):
    """Apply a targeted edit to an existing file using old_str → new_str replacement."""

    @property
    def name(self) -> str:
        return "apply_patch"

    @property
    def description(self) -> str:
        return (
            "Make a targeted edit to an existing file by replacing an exact string match. "
            "You provide old_str (the exact text currently in the file) and new_str (the replacement). "
            "This is more efficient and safer than rewriting entire files. "
            "The old_str MUST match exactly (including whitespace and indentation). "
            "Use read_file first to see the current content before patching."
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
                "old_str": {
                    "type": "string",
                    "description": "The exact string to find and replace. Must match exactly.",
                },
                "new_str": {
                    "type": "string",
                    "description": "The replacement string.",
                },
            },
            "required": ["path", "old_str", "new_str"],
        }

    def execute(self, path: str, old_str: str, new_str: str, **kwargs) -> ToolResult:
        workspace = os.getcwd()
        try:
            safe_path = safe_join(workspace, path)
        except Exception as e:
            return ToolResult(success=False, error=f"Path traversal blocked: {e}")

        if not os.path.exists(safe_path):
            return ToolResult(success=False, error=f"File not found: {path}")

        try:
            with open(safe_path, "r", encoding="utf-8") as f:
                content = f.read()

            # Check for exact match
            count = content.count(old_str)
            if count == 0:
                # Try to give a helpful error
                # Check for close matches by comparing without leading whitespace
                stripped_old = old_str.strip()
                if stripped_old and stripped_old in content:
                    return ToolResult(
                        success=False,
                        error=(
                            f"Exact match not found, but a match was found with different whitespace/indentation. "
                            f"Use read_file to check the exact indentation and try again."
                        ),
                    )
                return ToolResult(
                    success=False,
                    error=f"old_str not found in {path}. Use read_file to verify the current content.",
                )

            if count > 1:
                return ToolResult(
                    success=False,
                    error=f"old_str found {count} times in {path}. Make old_str more specific to match exactly one occurrence.",
                )

            # Apply the patch
            new_content = content.replace(old_str, new_str, 1)

            with open(safe_path, "w", encoding="utf-8") as f:
                f.write(new_content)

            # Calculate diff summary
            old_lines = old_str.count("\n") + 1
            new_lines = new_str.count("\n") + 1

            return ToolResult(
                success=True,
                output=f"Patch applied to {path}: replaced {old_lines} lines with {new_lines} lines.",
                metadata={"path": safe_path, "old_lines": old_lines, "new_lines": new_lines},
            )
        except Exception as e:
            return ToolResult(success=False, error=f"Failed to apply patch: {e}")


# Auto-register
tool_registry.register(ApplyPatchTool())
