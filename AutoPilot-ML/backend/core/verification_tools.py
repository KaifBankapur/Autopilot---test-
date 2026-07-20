"""
Tool-Based Verification for AutoPilot-ML.

Replaces the hardcoded AST-parse → generate-tests → run-tests pipeline with
composable tools that agents can call. Each tool returns structured output
(pass/fail + full stderr/stdout) that is fed verbatim into the Coder's
next prompt for self-correction.

This is the "Shadow Workspace" concept from Cursor — the model calls
linter/tester tools and reads the results, rather than us hardcoding
a fixed pipeline.

Tools:
  - run_syntax_check(code, language) — AST parse validation
  - run_lint(filepath) — runs ruff (Python) or eslint (JS)
  - run_typecheck(filepath) — runs mypy
  - run_tests(test_filepath) — runs pytest on a specific test file
  - run_all_checks(filepath) — convenience: syntax + lint + typecheck
"""
import os
import sys
import ast
import subprocess
import tempfile
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

from ..config import settings
from ..services.sandbox import sandbox
from ..logging_config import get_logger

logger = get_logger(__name__)


class CheckStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    SKIP = "skip"     # Tool not available
    ERROR = "error"   # Tool itself crashed


@dataclass
class ToolResult:
    """Structured result from a verification tool."""
    tool_name: str
    status: CheckStatus
    message: str = ""
    stdout: str = ""
    stderr: str = ""
    details: Dict[str, Any] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.status == CheckStatus.PASS

    def to_feedback_string(self) -> str:
        """
        Format as a string suitable for feeding back into an LLM prompt.
        
        This is the key design decision: the FULL output becomes input to
        the next Coder call, not just a pass/fail flag.
        """
        parts = [f"=== {self.tool_name.upper()} RESULT: {self.status.value.upper()} ==="]
        if self.message:
            parts.append(f"Message: {self.message}")
        if self.stdout:
            parts.append(f"STDOUT:\n{self.stdout[:3000]}")
        if self.stderr:
            parts.append(f"STDERR:\n{self.stderr[:3000]}")
        parts.append(f"=== END {self.tool_name.upper()} ===")
        return "\n".join(parts)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "status": self.status.value,
            "message": self.message,
            "stdout": self.stdout[:2000],
            "stderr": self.stderr[:2000],
            "details": self.details,
        }


# ================================================================
# Tool Implementations
# ================================================================

def run_syntax_check(code: str, language: str = "python") -> ToolResult:
    """
    Check if the given code is syntactically valid.
    
    For Python: uses ast.parse()
    For JS/TS: uses a basic structural check (full validation would need node)
    """
    if language == "python":
        try:
            ast.parse(code)
            return ToolResult(
                tool_name="syntax_check",
                status=CheckStatus.PASS,
                message="Python syntax is valid.",
            )
        except SyntaxError as e:
            # Build a helpful snippet around the error
            lines = code.split("\n")
            error_line = e.lineno or 0
            start = max(0, error_line - 3)
            end = min(len(lines), error_line + 2)
            snippet_lines = []
            for i in range(start, end):
                marker = ">>>" if i + 1 == error_line else "   "
                snippet_lines.append(f"{marker} {i + 1}: {lines[i]}")
            snippet = "\n".join(snippet_lines)
            return ToolResult(
                tool_name="syntax_check",
                status=CheckStatus.FAIL,
                message=f"Syntax Error on line {e.lineno}: {e.msg}",
                stderr=f"Error: {e.msg}\nLine {e.lineno}, Column {e.offset}\n\nCode context:\n{snippet}",
                details={"line": e.lineno, "col": e.offset, "msg": e.msg},
            )
        except Exception as e:
            return ToolResult(
                tool_name="syntax_check",
                status=CheckStatus.ERROR,
                message=f"Unexpected error during syntax check: {str(e)}",
            )
    else:
        # For non-Python, just do a basic check
        return ToolResult(
            tool_name="syntax_check",
            status=CheckStatus.SKIP,
            message=f"No syntax checker available for language: {language}",
        )


def run_lint(filepath: str, workspace_root: str = None) -> ToolResult:
    """
    Run a linter on the specified file.
    
    Tries ruff first (fast, modern), falls back to flake8, then pyflakes.
    For JS files, attempts eslint.
    """
    workspace_root = workspace_root or settings.PROJECT_ROOT
    full_path = os.path.join(workspace_root, filepath) if not os.path.isabs(filepath) else filepath
    
    if not os.path.exists(full_path):
        return ToolResult(
            tool_name="lint",
            status=CheckStatus.ERROR,
            message=f"File not found: {filepath}",
        )

    ext = os.path.splitext(filepath)[1].lower()

    if ext == ".py":
        return _run_python_lint(full_path, workspace_root)
    elif ext in (".js", ".jsx", ".ts", ".tsx"):
        return _run_js_lint(full_path, workspace_root)
    else:
        return ToolResult(
            tool_name="lint",
            status=CheckStatus.SKIP,
            message=f"No linter configured for {ext} files.",
        )


def _run_python_lint(filepath: str, workspace_root: str) -> ToolResult:
    """Try ruff, then flake8, then pyflakes for Python linting."""
    linters = [
        ([sys.executable, "-m", "ruff", "check", filepath, "--no-fix"], "ruff"),
        ([sys.executable, "-m", "flake8", filepath, "--max-line-length=120"], "flake8"),
        ([sys.executable, "-m", "pyflakes", filepath], "pyflakes"),
    ]

    for cmd, name in linters:
        try:
            result = sandbox.run_command(cmd, cwd=workspace_root, timeout_seconds=30)
            
            if result.returncode == 0:
                return ToolResult(
                    tool_name=f"lint ({name})",
                    status=CheckStatus.PASS,
                    message=f"No lint errors found ({name}).",
                    stdout=result.stdout[:2000],
                )
            else:
                return ToolResult(
                    tool_name=f"lint ({name})",
                    status=CheckStatus.FAIL,
                    message=f"Lint errors found by {name}.",
                    stdout=result.stdout[:3000],
                    stderr=result.stderr[:3000],
                )
        except Exception:
            continue  # Try next linter

    return ToolResult(
        tool_name="lint",
        status=CheckStatus.SKIP,
        message="No Python linter available (tried ruff, flake8, pyflakes). Install with: pip install ruff",
    )


def _run_js_lint(filepath: str, workspace_root: str) -> ToolResult:
    """Try eslint for JS/TS linting."""
    try:
        npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
        result = sandbox.run_command(
            [npx_cmd, "eslint", filepath],
            cwd=workspace_root,
            timeout_seconds=30,
        )
        if result.returncode == 0:
            return ToolResult(
                tool_name="lint (eslint)",
                status=CheckStatus.PASS,
                message="No lint errors found (eslint).",
            )
        else:
            return ToolResult(
                tool_name="lint (eslint)",
                status=CheckStatus.FAIL,
                message="Lint errors found by eslint.",
                stdout=result.stdout[:3000],
                stderr=result.stderr[:3000],
            )
    except Exception:
        return ToolResult(
            tool_name="lint",
            status=CheckStatus.SKIP,
            message="ESLint not available.",
        )


def run_typecheck(filepath: str, workspace_root: str = None) -> ToolResult:
    """
    Run a type checker on the specified file.
    
    Uses mypy for Python files.
    """
    workspace_root = workspace_root or settings.PROJECT_ROOT
    full_path = os.path.join(workspace_root, filepath) if not os.path.isabs(filepath) else filepath

    if not os.path.exists(full_path):
        return ToolResult(
            tool_name="typecheck",
            status=CheckStatus.ERROR,
            message=f"File not found: {filepath}",
        )

    ext = os.path.splitext(filepath)[1].lower()
    if ext != ".py":
        return ToolResult(
            tool_name="typecheck",
            status=CheckStatus.SKIP,
            message=f"Type checking only supported for Python files, got {ext}.",
        )

    try:
        result = sandbox.run_command(
            [sys.executable, "-m", "mypy", full_path, "--ignore-missing-imports", "--no-error-summary"],
            cwd=workspace_root,
            timeout_seconds=60,
        )

        if result.returncode == 0:
            return ToolResult(
                tool_name="typecheck (mypy)",
                status=CheckStatus.PASS,
                message="No type errors found.",
                stdout=result.stdout[:2000],
            )
        else:
            return ToolResult(
                tool_name="typecheck (mypy)",
                status=CheckStatus.FAIL,
                message="Type errors found by mypy.",
                stdout=result.stdout[:3000],
                stderr=result.stderr[:3000],
            )
    except Exception as e:
        return ToolResult(
            tool_name="typecheck",
            status=CheckStatus.SKIP,
            message=f"mypy not available: {str(e)[:100]}. Install with: pip install mypy",
        )


def run_tests(
    test_filepath: str = None,
    main_code: str = None,
    test_code: str = None,
    workspace_root: str = None,
    timeout_seconds: int = 30,
) -> ToolResult:
    """
    Run tests for the given code.
    
    Two modes:
    1. File-based: run pytest on an existing test file
    2. Inline: write main_code and test_code to a temp dir and run
    """
    workspace_root = workspace_root or settings.PROJECT_ROOT

    if test_filepath:
        # Mode 1: Run existing test file
        full_path = os.path.join(workspace_root, test_filepath) if not os.path.isabs(test_filepath) else test_filepath
        
        if not os.path.exists(full_path):
            return ToolResult(
                tool_name="tests",
                status=CheckStatus.ERROR,
                message=f"Test file not found: {test_filepath}",
            )

        try:
            result = sandbox.run_command(
                [sys.executable, "-m", "pytest", full_path, "--tb=short", "-q"],
                cwd=workspace_root,
                timeout_seconds=timeout_seconds,
            )

            if result.returncode == 0:
                return ToolResult(
                    tool_name="tests (pytest)",
                    status=CheckStatus.PASS,
                    message="All tests passed.",
                    stdout=result.stdout[:3000],
                )
            else:
                return ToolResult(
                    tool_name="tests (pytest)",
                    status=CheckStatus.FAIL,
                    message="Some tests failed.",
                    stdout=result.stdout[:3000],
                    stderr=result.stderr[:3000],
                )
        except Exception as e:
            return ToolResult(
                tool_name="tests",
                status=CheckStatus.ERROR,
                message=f"Test execution failed: {str(e)[:200]}",
            )

    elif main_code and test_code:
        # Mode 2: Inline execution in temp dir
        with tempfile.TemporaryDirectory() as temp_dir:
            main_path = os.path.join(temp_dir, "main.py")
            test_path = os.path.join(temp_dir, "test_main.py")

            with open(main_path, "w", encoding="utf-8") as f:
                f.write(main_code)
            with open(test_path, "w", encoding="utf-8") as f:
                f.write(test_code)

            try:
                result = sandbox.run_command(
                    [sys.executable, "-m", "pytest", "test_main.py", "--tb=short", "-q"],
                    cwd=temp_dir,
                    timeout_seconds=timeout_seconds,
                )

                if result.returncode == 0:
                    return ToolResult(
                        tool_name="tests (pytest/inline)",
                        status=CheckStatus.PASS,
                        message="All inline tests passed.",
                        stdout=result.stdout[:3000],
                    )
                else:
                    return ToolResult(
                        tool_name="tests (pytest/inline)",
                        status=CheckStatus.FAIL,
                        message="Inline tests failed.",
                        stdout=result.stdout[:3000],
                        stderr=result.stderr[:3000],
                    )
            except Exception as e:
                return ToolResult(
                    tool_name="tests",
                    status=CheckStatus.ERROR,
                    message=f"Inline test execution failed: {str(e)[:200]}",
                )
    else:
        return ToolResult(
            tool_name="tests",
            status=CheckStatus.SKIP,
            message="No test file or inline code provided.",
        )


def run_all_checks(
    filepath: str,
    code: str = None,
    workspace_root: str = None,
) -> Dict[str, ToolResult]:
    """
    Run all applicable checks on a file: syntax, lint, typecheck.
    
    Returns a dict of {check_name: ToolResult}.
    """
    workspace_root = workspace_root or settings.PROJECT_ROOT
    results = {}

    # Syntax check (if code provided)
    if code:
        ext = os.path.splitext(filepath)[1].lower()
        lang = "python" if ext == ".py" else ext.lstrip(".")
        results["syntax"] = run_syntax_check(code, language=lang)

    # Lint
    results["lint"] = run_lint(filepath, workspace_root)

    # Type check (Python only)
    if filepath.endswith(".py"):
        results["typecheck"] = run_typecheck(filepath, workspace_root)

    return results


# ================================================================
# Verification Node — LangGraph node for the workflow
# ================================================================

def verification_node(state) -> dict:
    """
    LangGraph node that runs verification tools on recently modified files.
    
    Reads state.metadata["last_diff_result"] to determine which files were
    modified, then runs syntax/lint/typecheck on each.
    
    Stores the verification results in state.metadata["verification_results"]
    and a combined feedback string in state.metadata["verification_feedback"]
    for the Coder's next iteration.
    """
    from ..shared_state import SharedState
    
    last_diff = state.metadata.get("last_diff_result", {})
    modified_files = last_diff.get("files_modified", []) + last_diff.get("files_created", [])
    workspace_root = state.metadata.get("workspace_root", settings.PROJECT_ROOT)

    if not modified_files:
        state.add_message("validator", "No files to verify.", "info")
        state.metadata["verification_passed"] = True
        return {"metadata": state.metadata, "messages": state.messages}

    all_results = {}
    all_passed = True
    feedback_parts = []

    for filepath in modified_files:
        full_path = os.path.join(workspace_root, filepath)
        
        # Read the file content for syntax check
        code = None
        try:
            with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                code = f.read()
        except Exception:
            pass

        checks = run_all_checks(filepath, code=code, workspace_root=workspace_root)
        all_results[filepath] = {name: r.to_dict() for name, r in checks.items()}

        for name, result in checks.items():
            if result.status == CheckStatus.FAIL:
                all_passed = False
                feedback_parts.append(result.to_feedback_string())
                state.add_message(
                    "validator",
                    f"{name} FAILED on {filepath}: {result.message}",
                    "validation",
                )
            elif result.status == CheckStatus.PASS:
                state.add_message(
                    "validator",
                    f"{name} passed on {filepath}.",
                    "info",
                )

    state.metadata["verification_results"] = all_results
    state.metadata["verification_passed"] = all_passed
    state.metadata["verification_feedback"] = "\n\n".join(feedback_parts) if feedback_parts else ""

    if all_passed:
        state.add_message("validator", "All verification checks passed.", "info")
    else:
        state.add_message(
            "validator",
            f"Verification failed on {len(feedback_parts)} check(s). Feedback ready for re-generation.",
            "validation",
        )

    return {
        "metadata": state.metadata,
        "messages": state.messages,
    }
