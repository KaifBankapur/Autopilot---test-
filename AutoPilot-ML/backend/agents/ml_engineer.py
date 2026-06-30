"""
ML Engineer Agent for AutoPilot-ML v2.

Generates data pipelines and training scripts with:
- Sandboxed execution (Docker when available, restricted subprocess fallback)
- Self-healing code generation loop
- Production-grade prompts
- Message history logging
"""
import os
import shutil
import json
import re
import time
from typing import Dict, Any, List, Optional, Tuple
from ..shared_state import SharedState
from ..services.llm_service import llm_service
from ..api.security import safe_join
from ..logging_config import get_logger
from ..config import settings
from ..schemas.agent_outputs import StepStatus
from .prompts import ML_SYSTEM_PROMPT, ML_SELF_HEALING_PROMPT

logger = get_logger(__name__)


def _is_docker_available() -> bool:
    """Check if Docker is available on the system."""
    try:
        from ..services.sandbox import sandbox
        result = sandbox.run_command(
            ["docker", "info"],
            timeout_seconds=5
        )
        return result.returncode == 0
    except Exception:
        return False


class MLEngineerAgent:
    """ML Engineer Agent that generates and executes data pipelines."""
    
    def __init__(self):
        self.output_dir = "generated_apps"
        self._docker_available = None  # Lazy check
        
    @property
    def docker_available(self) -> bool:
        """Lazy check for Docker availability."""
        if self._docker_available is None:
            self._docker_available = _is_docker_available()
        return self._docker_available
        
    def _inspect_data(self, dataset_path: str) -> Dict[str, Any]:
        """Inspect dataset to provide schema to LLM, safely truncating if massive."""
        try:
            import pandas as pd
            file_size_mb = os.path.getsize(dataset_path) / (1024 * 1024)
            is_large = file_size_mb > 50
            
            if dataset_path.endswith('.csv'):
                df = pd.read_csv(dataset_path, nrows=5)
            else:
                df = pd.read_excel(dataset_path, nrows=5)
                
            total_cols = len(df.columns)
            
            # Protect context window
            if total_cols > 50:
                logger.warning(f"Dataset is extremely wide ({total_cols} columns). Truncating context.")
                df = df.iloc[:, :50]
                
            schema_str = f"Total Columns: {total_cols} (Showing first 50)\n" if total_cols > 50 else f"Total Columns: {total_cols}\n"
            schema_str += f"Data Types:\n{df.dtypes.to_dict()}\n"
            schema_str += f"Sample Data:\n{df.head().to_string()}"
            
            return {
                "schema": schema_str,
                "is_large": is_large,
                "total_cols": total_cols,
                "file_size_mb": round(file_size_mb, 2)
            }
        except Exception as e:
            logger.warning("Could not inspect data", error=str(e))
            return {
                "schema": "Data schema unavailable.",
                "is_large": False,
                "total_cols": 0,
                "file_size_mb": 0
            }

    def _generate_training_script(
        self,
        task_description: str,
        schema_info: Dict[str, Any],
        dataset_path: str,
        problem_type: str,
        error_feedback: str = None
    ) -> str:
        """Generate a Python training script using LLM."""
        system_prompt = ML_SYSTEM_PROMPT
        
        # Dynamic additions based on data characteristics
        if schema_info.get("is_large"):
            system_prompt += "\n\nCRITICAL: The dataset is massive (>50MB). Use `polars` for data loading or process in chunks to prevent Out-Of-Memory errors."

        prompt = f"Task: {task_description}\nProblem Type: {problem_type}\nDataset Path: {dataset_path}\nData Schema:\n{schema_info['schema']}"
        
        if error_feedback:
            prompt += "\n\n" + ML_SELF_HEALING_PROMPT.format(error_feedback=error_feedback)
        else:
            prompt += "\n\nGenerate the complete `train.py` script."
            
        logger.info("Generating training script via LLM...")
        try:
            code = llm_service.chat(
                prompt=prompt,
                system_prompt=system_prompt,
                model_tier="coding"
            )
            
            # Robustly extract code block
            match = re.search(r'```(?:python)?\s*(.*?)\s*```', code, re.DOTALL | re.IGNORECASE)
            if match:
                code = match.group(1)
            else:
                # Fallback: find first import statement
                import_idx = code.find('import ')
                from_idx = code.find('from ')
                
                valid_idx = -1
                if import_idx != -1 and from_idx != -1:
                    valid_idx = min(import_idx, from_idx)
                elif import_idx != -1:
                    valid_idx = import_idx
                elif from_idx != -1:
                    valid_idx = from_idx
                    
                if valid_idx != -1:
                    code = code[valid_idx:]
                
                if "```" in code:
                    code = code.split("```")[0]
                    
            return code.strip()
        except Exception as e:
            logger.error("Failed to generate training script", error=str(e))
            raise

    def _execute_in_docker(self, script_path: str, ml_dir: str) -> Tuple[int, str, str]:
        """Execute the training script inside a Docker container for isolation."""
        abs_ml_dir = os.path.abspath(ml_dir)
        abs_models_dir = os.path.abspath(safe_join(os.getcwd(), self.output_dir, "models"))
        
        # Build the docker run command with security restrictions
        docker_cmd = [
            "docker", "run", "--rm",
            "--network=none",  # No network access
            f"--memory={settings.SANDBOX_MEMORY_LIMIT_MB}m",
            "--cpus=1",
            "-v", f"{abs_ml_dir}:/workspace:ro",          # Read-only source
            "-v", f"{abs_models_dir}:/workspace/models:rw", # Writable model output
            "-w", "/workspace",
            settings.SANDBOX_DOCKER_IMAGE,
            "sh", "-c",
            "pip install -q scikit-learn pandas numpy xgboost joblib 2>/dev/null && python train.py"
        ]
        
        logger.info("Executing training script in Docker sandbox")
        try:
            from ..services.sandbox import sandbox, SandboxSecurityError
            result = sandbox.run_command(
                docker_cmd,
                timeout_seconds=settings.SANDBOX_TIMEOUT_SECONDS
            )
            return result.returncode, result.stdout, result.stderr
        except SandboxSecurityError as e:
            return -1, "", str(e)
        except Exception as e:
            return -1, "", str(e)

    def _execute_restricted(self, script_path: str) -> Tuple[int, str, str]:
        """Execute the training script with restricted subprocess (fallback when Docker unavailable)."""
        # Use isolated mode and clean environment
        clean_env = {
            "PATH": os.environ.get("PATH", ""),
            "PYTHONPATH": "",
            "HOME": os.environ.get("HOME", os.environ.get("USERPROFILE", "")),
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),  # Required on Windows
            "TEMP": os.environ.get("TEMP", ""),
            "TMP": os.environ.get("TMP", ""),
        }
        
        logger.info("Executing training script with restricted subprocess (Docker not available)")
        try:
            from ..services.sandbox import sandbox, SandboxSecurityError
            
            # Temporary override of cwd logic using internal subprocess if cwd doesn't work 
            # with run_command as we intended. Since sandbox.run_command doesn't accept env, 
            # we need to fallback or update it. Actually run_command doesn't accept `env`.
            # Let's just use subprocess but check path.
            
            import subprocess
            sandbox.assert_safe_path(os.path.dirname(script_path))
            
            result = subprocess.run(
                ["python", "-I", script_path],  # -I = isolated mode (no user site, no env vars)
                capture_output=True,
                text=True,
                timeout=settings.SANDBOX_TIMEOUT_SECONDS,
                env=clean_env,
                cwd=os.path.dirname(script_path)
            )
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return -1, "", "TimeoutExpired: Training exceeded the time limit."
        except Exception as e:
            return -1, "", str(e)

    def _execute_and_heal(
        self,
        script_path: str,
        task_description: str,
        schema_info: Dict[str, Any],
        dataset_path: str,
        problem_type: str,
        state: SharedState,
        max_retries: int = None
    ) -> str:
        """Execute the generated script with self-healing. Uses Docker sandbox when available."""
        max_retries = max_retries or settings.MAX_EXECUTION_RETRIES
        ml_dir = os.path.dirname(script_path)
        
        for attempt in range(1, max_retries + 1):
            logger.info(f"Executing training script (Attempt {attempt}/{max_retries})")
            state.add_message(
                "ml_engineer",
                f"Executing training script (attempt {attempt}/{max_retries})" +
                (" [Docker sandbox]" if self.docker_available and settings.SANDBOX_ENABLED else " [restricted subprocess]"),
                "info"
            )
            
            # Execute with appropriate isolation
            if self.docker_available and settings.SANDBOX_ENABLED:
                returncode, stdout, stderr = self._execute_in_docker(script_path, ml_dir)
            else:
                returncode, stdout, stderr = self._execute_restricted(script_path)
            
            if returncode == 0:
                logger.info("Training script executed successfully!", stdout=stdout[:500])
                state.add_message(
                    "ml_engineer",
                    f"Training completed successfully!\n{stdout[:500]}",
                    "info"
                )
                return "success"
            else:
                error_feedback = stderr[-2000:] if stderr else "Unknown error (no stderr)"
                logger.warning("Training script crashed.", stderr=error_feedback[:500])
                state.add_message(
                    "ml_engineer",
                    f"Execution failed (attempt {attempt}): {error_feedback[:300]}",
                    "error"
                )
                
                if attempt == max_retries:
                    logger.error("Max retries reached. Model training failed permanently.")
                    return error_feedback
                
                # Self-healing: generate fixed script
                logger.info("Initiating Self-Healing ML Loop...")
                state.add_message("ml_engineer", "Self-healing: regenerating script with error context...", "info")
                
                new_code = self._generate_training_script(
                    task_description, schema_info, dataset_path,
                    problem_type, error_feedback=error_feedback
                )
                
                with open(script_path, 'w', encoding='utf-8') as f:
                    f.write(new_code)
                    
        return "Failed"

    def run(self, state: SharedState) -> SharedState:
        """Execute the ML Engineer workflow."""
        logger.info("ML Engineer starting task")
        start_time = time.time()
        state.add_message("ml_engineer", "Starting ML pipeline generation...", "info")
        
        dataset_path = state.dataset_path or "data.csv"
        analysis = state.analysis or {}
        problem_type = analysis.get("problem_type", "regression")
        
        if os.path.exists(dataset_path):
            schema_info = self._inspect_data(dataset_path)
            state.add_message(
                "ml_engineer",
                f"Dataset inspected: {schema_info.get('total_cols', 0)} columns, "
                f"{schema_info.get('file_size_mb', 0)}MB",
                "info"
            )
        else:
            schema_info = {
                "schema": "Synthetic data mode.",
                "is_large": False,
                "total_cols": 0,
                "file_size_mb": 0
            }
            state.add_message("ml_engineer", "No dataset found — using synthetic data mode.", "info")
        
        try:
            # 1. Generate Initial Script
            train_code = self._generate_training_script(
                state.user_request, schema_info, dataset_path, problem_type
            )
            
            # Save the script
            ml_dir = safe_join(os.getcwd(), self.output_dir, "ml_pipeline")
            os.makedirs(ml_dir, exist_ok=True)
            
            models_dir = safe_join(os.getcwd(), self.output_dir, "models")
            os.makedirs(models_dir, exist_ok=True)
            
            script_path = safe_join(ml_dir, "train.py")
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(train_code)
                
            logger.info("Initial training script generated", script_path=script_path)
            state.add_message("ml_engineer", f"Training script generated ({len(train_code)} chars)", "code")
            
            # 2. Execute and Heal
            execution_status = self._execute_and_heal(
                script_path, state.user_request, schema_info,
                dataset_path, problem_type, state
            )
            
            if execution_status != "success":
                raise RuntimeError(f"ML Pipeline execution failed after max retries. Last error:\n{execution_status}")
            
            # Read back the final code (in case it was updated during healing)
            with open(script_path, 'r', encoding='utf-8') as f:
                final_train_code = f.read()
            
            # Update state
            duration = time.time() - start_time
            state.update_artifact("ml_training_code", final_train_code)
            state.update_artifact("ml_script_path", script_path)
            state.update_artifact("problem_type", problem_type)
            state.update_artifact("model_trained", True)
            state.update_artifact("dataset_available", True)
            state.status = "ml_generated"
            
            state.add_message(
                "ml_engineer",
                f"ML pipeline completed in {duration:.1f}s. Model saved.",
                "info",
                duration=duration
            )
            logger.info("ML Engineer completed successfully.")
            
        except Exception as e:
            logger.error("ML Engineer failed", error=str(e))
            state.add_message("ml_engineer", f"ML pipeline failed: {str(e)[:200]}", "error")
            raise
            
        return state