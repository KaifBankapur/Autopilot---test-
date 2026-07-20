import os
import subprocess
import threading
from pathlib import Path
from ..config import settings
from ..logging_config import get_logger

logger = get_logger(__name__)

class SandboxSecurityError(Exception):
    pass

class Sandbox:
    """
    Provides execution safety for agents:
    1. Filesystem Jail: Restricts writes to PROJECT_ROOT.
    2. Subprocess Limits: Enforces strict time caps on spawned processes.
    """
    
    @staticmethod
    def assert_safe_path(target_path: str) -> Path:
        """
        Ensures a path is within the designated PROJECT_ROOT or temp dir.
        Raises SandboxSecurityError if it escapes.
        """
        import tempfile
        project_root = Path(settings.PROJECT_ROOT).resolve()
        target = Path(target_path).resolve()
        temp_root = Path(tempfile.gettempdir()).resolve()
        
        is_safe = False
        try:
            target.relative_to(project_root)
            is_safe = True
        except ValueError:
            pass
            
        if not is_safe:
            try:
                target.relative_to(temp_root)
                is_safe = True
            except ValueError:
                pass
                
        if not is_safe:
            raise SandboxSecurityError(f"Security violation: Attempted to access path outside project root: {target_path}")
            
        return target

    @staticmethod
    def run_command(command: list, cwd: str = None, timeout_seconds: int = 60) -> subprocess.CompletedProcess:
        """
        Runs a subprocess with a strict time cap.
        Kills the process if it exceeds the limit.
        """
        safe_cwd = Sandbox.assert_safe_path(cwd or settings.PROJECT_ROOT)
        
        logger.info(f"Running sandboxed command: {' '.join(command)} (Timeout: {timeout_seconds}s)")
        
        try:
            result = subprocess.run(
                command,
                cwd=str(safe_cwd),
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False
            )
            return result
        except subprocess.TimeoutExpired as e:
            logger.error(f"Process timeout exceeded ({timeout_seconds}s): {' '.join(command)}")
            raise SandboxSecurityError(f"Process timed out after {timeout_seconds} seconds.") from e

class VenvSandbox(Sandbox):
    """
    Executes commands within an isolated Python virtual environment.
    Provides a safe alternative to Docker for ML script execution.
    """
    
    @staticmethod
    def _ensure_venv(workspace_dir: str) -> str:
        import venv
        venv_path = os.path.join(workspace_dir, ".autopilot_venv")
        if not os.path.exists(venv_path):
            try:
                venv.create(venv_path, with_pip=True)
                # Install whitelisted ML packages
                bin_dir = os.path.join(venv_path, "Scripts") if os.name == "nt" else os.path.join(venv_path, "bin")
                pip_exe = os.path.join(bin_dir, "pip")
                subprocess.run([pip_exe, "install", "-q", "scikit-learn", "pandas", "numpy", "xgboost", "joblib"])
            except Exception as e:
                logger.warning(f"Venv creation failed: {e}")
        return venv_path

    @staticmethod
    def run_venv_command(command: list, workspace_dir: str, timeout_seconds: int = 300) -> subprocess.CompletedProcess:
        """Runs a command inside the venv sandbox."""
        safe_cwd = Sandbox.assert_safe_path(workspace_dir)
        venv_path = VenvSandbox._ensure_venv(str(safe_cwd))
        
        env = os.environ.copy()
        bin_dir = os.path.join(venv_path, "Scripts") if os.name == "nt" else os.path.join(venv_path, "bin")
        env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
        env["VIRTUAL_ENV"] = venv_path
        
        logger.info(f"Running VenvSandboxed command: {' '.join(command)} (Timeout: {timeout_seconds}s)")
        
        try:
            result = subprocess.run(
                command,
                cwd=str(safe_cwd),
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
                env=env
            )
            return result
        except subprocess.TimeoutExpired as e:
            logger.error(f"Process timeout exceeded ({timeout_seconds}s): {' '.join(command)}")
            raise SandboxSecurityError(f"Process timed out after {timeout_seconds} seconds.") from e

sandbox = Sandbox()
