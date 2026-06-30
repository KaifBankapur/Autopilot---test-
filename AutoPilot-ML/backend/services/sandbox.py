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

sandbox = Sandbox()
