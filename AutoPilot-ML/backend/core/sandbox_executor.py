import subprocess
import os
import sys
import tempfile
from typing import Tuple

class SandboxExecutor:
    """Utility to safely run pytest on generated code to ensure logical correctness."""
    
    @staticmethod
    def run_tests(main_code: str, test_code: str, timeout_seconds: int = 10) -> Tuple[bool, str]:
        """
        Writes main_code and test_code to a temporary directory and runs pytest.
        Returns (success_bool, traceback_or_success_message).
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            main_path = os.path.join(temp_dir, "main.py")
            test_path = os.path.join(temp_dir, "test_main.py")
            
            with open(main_path, "w", encoding="utf-8") as f:
                f.write(main_code)
                
            with open(test_path, "w", encoding="utf-8") as f:
                f.write(test_code)
                
            try:
                # Run pytest in the temporary directory using sys.executable for Windows compatibility
                from ..services.sandbox import sandbox
                result = sandbox.run_command(
                    [sys.executable, "-m", "pytest", "test_main.py", "--tb=short"],
                    cwd=temp_dir,
                    timeout_seconds=timeout_seconds
                )
                
                if result.returncode == 0:
                    return True, "All tests passed successfully."
                else:
                    return False, f"Test Failure Output:\n{result.stdout}\n{result.stderr}"
                    
            except subprocess.TimeoutExpired:
                return False, f"Tests timed out after {timeout_seconds} seconds. Possible infinite loop."
            except Exception as e:
                return False, f"Failed to execute tests: {str(e)}"
