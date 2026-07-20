"""
run_command tool — Execute shell commands in a sandboxed environment.

Security:
- Commands run with timeout limits
- Working directory is restricted to workspace
- Dangerous commands are blocked
"""
import os
import subprocess
import shlex
import sys
import venv
from .base import Tool, ToolResult
from .registry import tool_registry
from ..api.security import safe_join
from ..config import settings


# Commands that should never be run
BLOCKED_COMMANDS = {
    # Unix
    "rm -rf /", "rm -rf /*", "mkfs", "dd if=", 
    "shutdown", "reboot", "halt", "poweroff",
    ":(){:|:&};:", "fork",  # fork bomb patterns
    # Windows
    "del /s", "del /q", "rd /s", "rd /q", "remove-item", "format ", "diskpart",
}

# Commands that are allowed without restrictions
SAFE_PREFIXES = [
    "python", "pip", "npm", "node", "pytest", "ruff", "mypy", "eslint",
    "cat", "head", "tail", "wc", "grep", "find", "ls", "dir", "echo",
    "git status", "git diff", "git log",
]


class RunCommandTool(Tool):
    """Execute a shell command with timeout and safety restrictions."""

    @property
    def name(self) -> str:
        return "run_command"

    @property
    def description(self) -> str:
        return (
            "Execute a shell command in the workspace. "
            "Use this to run tests (pytest), lint code (ruff, eslint), "
            "install dependencies (pip install, npm install), "
            "or verify that generated code works. "
            "Commands have a timeout limit. "
            "The working directory defaults to the workspace root."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The shell command to execute (e.g., 'python main.py', 'pytest test_main.py').",
                },
                "cwd": {
                    "type": "string",
                    "description": "Working directory relative to workspace root. Defaults to workspace root.",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds. Defaults to 30.",
                },
            },
            "required": ["command"],
        }

    def _is_blocked(self, command: str) -> bool:
        """Check if a command is in the blocklist."""
        cmd_lower = command.lower().strip()
        for blocked in BLOCKED_COMMANDS:
            if blocked in cmd_lower:
                return True
        return False

    def _ensure_venv(self, workspace: str) -> str:
        """Ensure a virtual environment exists for the workspace, returning its path."""
        venv_path = os.path.join(workspace, ".autopilot_venv")
        if not os.path.exists(venv_path):
            try:
                venv.create(venv_path, with_pip=True)
            except Exception as e:
                # If venv creation fails (e.g. read-only fs), we just ignore and run globally
                pass
        return venv_path

    def _get_venv_env(self, venv_path: str) -> dict:
        """Get the environment variables needed to activate the venv."""
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        
        if not os.path.exists(venv_path):
            return env
            
        # Determine bin/Scripts directory based on OS
        if sys.platform == "win32":
            bin_dir = os.path.join(venv_path, "Scripts")
        else:
            bin_dir = os.path.join(venv_path, "bin")
            
        # Prepend bin_dir to PATH
        env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
        env["VIRTUAL_ENV"] = venv_path
        return env

    def _is_python_command(self, command: str) -> bool:
        """Check if this is a Python-related command that should use VenvSandbox."""
        cmd_lower = command.strip().lower()
        python_prefixes = ["python", "pip", "pytest", "python3", "pip3"]
        return any(cmd_lower.startswith(p) for p in python_prefixes)

    def execute(self, command: str, cwd: str = None, timeout: int = 30, **kwargs) -> ToolResult:
        if self._is_blocked(command):
            return ToolResult(
                success=False,
                error=f"Command blocked for safety: '{command[:100]}'",
            )

        # Cap timeout
        timeout = min(timeout, getattr(settings, "SANDBOX_TIMEOUT_SECONDS", 120))

        workspace = os.getcwd()
        work_dir = workspace
        if cwd:
            try:
                work_dir = safe_join(workspace, cwd)
            except Exception as e:
                return ToolResult(success=False, error=f"Invalid working directory: {e}")

        if not os.path.isdir(work_dir):
            return ToolResult(success=False, error=f"Working directory does not exist: {cwd}")

        try:
            sandbox_mode = getattr(settings, "SANDBOX_MODE", "venv")
            
            # Route Python commands through VenvSandbox for proper isolation
            if sandbox_mode == "venv" and self._is_python_command(command):
                from ..services.sandbox import VenvSandbox
                import shlex
                try:
                    cmd_parts = shlex.split(command, posix=(os.name != "nt"))
                except ValueError:
                    cmd_parts = command.split()
                
                result = VenvSandbox.run_venv_command(
                    cmd_parts,
                    workspace_dir=work_dir,
                    timeout_seconds=timeout,
                )
            else:
                # Non-Python commands (npm, node, git, etc.) use local venv PATH
                venv_path = self._ensure_venv(workspace)
                run_env = self._get_venv_env(venv_path)

                result = subprocess.run(
                    command,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    cwd=work_dir,
                    env=run_env,
                )

            stdout = result.stdout[-5000:] if len(result.stdout) > 5000 else result.stdout
            stderr = result.stderr[-2000:] if len(result.stderr) > 2000 else result.stderr

            output = ""
            if stdout:
                output += f"STDOUT:\n{stdout}\n"
            if stderr:
                output += f"STDERR:\n{stderr}\n"
            output += f"Exit code: {result.returncode}"

            return ToolResult(
                success=result.returncode == 0,
                output=output,
                error=stderr if result.returncode != 0 else None,
                metadata={"returncode": result.returncode, "sandbox": sandbox_mode},
            )
        except subprocess.TimeoutExpired:
            return ToolResult(
                success=False,
                error=f"Command timed out after {timeout}s: {command[:100]}",
            )
        except Exception as e:
            return ToolResult(success=False, error=f"Command execution failed: {e}")


# Auto-register
tool_registry.register(RunCommandTool())
