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
from .pipeline_templater import PipelinePlan, generate_pipeline_code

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
        
    def _profile_data(self, dataset_path: str) -> Dict[str, Any]:
        """Real data profiling instead of a head() peek."""
        try:
            import pandas as pd
            file_size_mb = os.path.getsize(dataset_path) / (1024 * 1024)
            is_large = file_size_mb > 50
            
            if dataset_path.endswith('.csv'):
                df = pd.read_csv(dataset_path, nrows=10000 if is_large else None)
            else:
                df = pd.read_excel(dataset_path, nrows=10000 if is_large else None)
                
            def looks_like_datetime(series):
                if pd.api.types.is_datetime64_any_dtype(series): return True
                if series.dtype == 'object':
                    try: pd.to_datetime(series.dropna().head(10)); return True
                    except: return False
                return False
                
            total_cols = len(df.columns)
            if total_cols > 100:
                df = df.iloc[:, :100]
                
            # Phase 1: Robust Preprocessing Heuristics
            target_candidates = []
            for c in df.columns:
                n_unique = df[c].nunique()
                if 1 < n_unique < 20 and df[c].dtype == 'object':
                    target_candidates.append(c)  # Classification target
                elif df[c].dtype in ['float64', 'int64'] and n_unique > 5 and not looks_like_datetime(df[c]):
                    target_candidates.append(c)  # Regression target
                    
            profile = {
                "n_rows": len(df),
                "total_cols": total_cols,
                "columns": [{
                    "name": c, 
                    "dtype": str(df[c].dtype),
                    "null_pct": float(df[c].isna().mean()),
                    "n_unique": int(df[c].nunique()),
                    "sample_values": [str(x) for x in df[c].dropna().head(3).tolist()],
                    "is_likely_datetime": looks_like_datetime(df[c]),
                    "is_likely_id": df[c].nunique() == len(df),
                } for c in df.columns],
                "duplicate_rows": int(df.duplicated().sum()),
                "file_size_mb": round(file_size_mb, 2),
                "is_large": is_large,
                "target_candidates": target_candidates
            }
            return profile
        except Exception as e:
            logger.warning("Could not profile data", error=str(e))
            return {
                "error": "Data profiling unavailable.",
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
        error_feedback: str = None,
        previous_code: str = None,
        message_history: List[Dict[str, str]] = None
    ) -> str:
        """Generate a Python training script using structured plan or LLM fallback."""
        message_history = message_history or []
        
        # Phase 2 Step 2 & 3: Use structured template on first run
        if not error_feedback:
            logger.info("Generating training script via Structured Column Plan + Template...")
            try:
                system_prompt = (
                    "You are a Data Scientist. Create a preprocessing plan for this dataset.\n"
                    "Respond ONLY with a JSON object matching the PipelinePlan schema."
                )
                prompt = (
                    f"Task: {task_description}\nProblem Type: {problem_type}\n"
                    f"Dataset Profile:\n{schema_info}\n\n"
                    "Classify each column's role (numeric, categorical, target, id_drop). "
                    "Identify the target column exactly as named in the profile. "
                    "Set is_classification to true if it's a classification problem."
                )
                plan_result = llm_service.chat_structured(
                    prompt=prompt,
                    output_schema=PipelinePlan,
                    system_prompt=system_prompt,
                    model_tier="planning"
                )
                
                # M1: Validation check on the proposed target column
                valid_columns = [c["name"] for c in schema_info["columns"]]
                if plan_result.target_column not in valid_columns:
                    raise ValueError(f"LLM hallucinated target column '{plan_result.target_column}'. Valid columns: {valid_columns}")
                
                # Phase 2 Step 3: Template parameterized by plan
                code = generate_pipeline_code(plan_result, dataset_path)
                return code
            except Exception as e:
                logger.warning("Structured plan failed or failed validation, falling back to full LLM generation.", error=str(e))
                # Fall through to LLM code generation

        # Full LLM code generation (used for fallback and self-healing)
        system_prompt = ML_SYSTEM_PROMPT
        if schema_info.get("is_large"):
            system_prompt += "\n\nCRITICAL: The dataset is massive (>50MB). Use `polars` for data loading or process in chunks to prevent Out-Of-Memory errors."

        prompt = f"Task: {task_description}\nProblem Type: {problem_type}\nDataset Path: {dataset_path}\nData Schema:\n{schema_info}"
        
        if error_feedback:
            # For retries, append to the existing history
            if message_history:
                # We assume the previous code is already in the history as an assistant message
                message_history.append({
                    "role": "user",
                    "content": ML_SELF_HEALING_PROMPT.format(error_feedback=error_feedback)
                })
            else:
                # Fallback if no history was passed (shouldn't happen in the new flow)
                prompt += "\n\n" + ML_SELF_HEALING_PROMPT.format(error_feedback=error_feedback)
                if previous_code:
                    prompt += f"\n\nHere is the code that failed:\n```python\n{previous_code}\n```"
                message_history.append({"role": "user", "content": prompt})
        else:
            prompt += "\n\nGenerate the complete `train.py` script."
            message_history = [{"role": "user", "content": prompt}]
            
        logger.info("Generating training script via LLM Code Generation...")
        try:
            code = llm_service.chat_multiturn(
                messages=message_history,
                system_prompt=system_prompt,
                model_tier="coding"
            )
            
            # Record the assistant's response in history for the next turn
            message_history.append({"role": "assistant", "content": code})
            
            # Robustly extract code block
            code = llm_service.extract_code_block(code)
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

    def _execute_in_venv(self, script_path: str, ml_dir: str) -> Tuple[int, str, str]:
        """Execute the training script inside a VenvSandbox for isolation without Docker."""
        logger.info("Executing training script in VenvSandbox")
        try:
            from ..services.sandbox import VenvSandbox, SandboxSecurityError
            cmd = ["python", os.path.basename(script_path)]
            result = VenvSandbox.run_venv_command(
                cmd,
                workspace_dir=ml_dir,
                timeout_seconds=settings.SANDBOX_TIMEOUT_SECONDS
            )
            return result.returncode, result.stdout, result.stderr
        except Exception as e:
            from ..services.sandbox import SandboxSecurityError
            if isinstance(e, SandboxSecurityError):
                return -1, "", str(e)
            return -1, "", str(e)

    def _execute_restricted(self, script_path: str) -> Tuple[int, str, str]:
        """Refuse execution when sandboxes are unavailable to ensure safety."""
        logger.error("Execution refused: No sandbox available. Running LLM-generated code directly on the host is unsafe.")
        return -1, "", "Security Error: No sandbox available. To protect your system, execution of AI-generated code outside of a hardened sandbox is strictly disabled."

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
        
        # M5: Persist conversation history across retries
        message_history = []
        
        for attempt in range(1, max_retries + 1):
            logger.info(f"Executing training script (Attempt {attempt}/{max_retries})")
            state.add_message(
                "ml_engineer",
                f"Executing training script (attempt {attempt}/{max_retries})" +
                (" [Docker sandbox]" if self.docker_available and settings.SANDBOX_ENABLED else " [restricted subprocess]"),
                "info"
            )
            
            # Execute with appropriate isolation
            mode = getattr(settings, "SANDBOX_MODE", "venv")
            if mode == "docker" and self.docker_available:
                returncode, stdout, stderr = self._execute_in_docker(script_path, ml_dir)
            elif mode == "venv":
                returncode, stdout, stderr = self._execute_in_venv(script_path, ml_dir)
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
                
                try:
                    with open(script_path, 'r', encoding='utf-8') as f:
                        previous_code = f.read()
                except Exception:
                    previous_code = None
                    
                # Initialize history if empty
                if not message_history:
                    system_prompt = ML_SYSTEM_PROMPT
                    if schema_info.get("is_large"):
                        system_prompt += "\n\nCRITICAL: The dataset is massive (>50MB). Use `polars` for data loading or process in chunks to prevent Out-Of-Memory errors."
                    prompt = f"Task: {task_description}\nProblem Type: {problem_type}\nDataset Path: {dataset_path}\nData Schema:\n{schema_info}\n\nGenerate the complete `train.py` script."
                    message_history.append({"role": "user", "content": prompt})
                    if previous_code:
                        message_history.append({"role": "assistant", "content": previous_code})
                
                new_code = self._generate_training_script(
                    task_description, schema_info, dataset_path,
                    problem_type, error_feedback=error_feedback,
                    previous_code=previous_code,
                    message_history=message_history
                )
                
                with open(script_path, 'w', encoding='utf-8') as f:
                    f.write(new_code)
                    
        return "Failed"

    # ================================================================
    # Agentic Mode (Phase 3)
    # ================================================================
    
    def _run_agentic(self, state: SharedState) -> SharedState:
        """Run the ML engineer in agentic tool-calling mode."""
        from ..core.agentic_loop import run_agentic_loop, LoopConfig, LoopStatus
        from .agentic_prompts import AGENTIC_ML_SYSTEM_PROMPT, ML_TOOLS
        
        dataset_path = state.dataset_path
        analysis = state.analysis or {}
        problem_type = analysis.get("problem_type", "regression")
        
        if not dataset_path or not os.path.exists(dataset_path):
            raise FileNotFoundError(f"Dataset not found at {dataset_path}. Data resolution must have failed.")
        
        task = (
            f"User Request: {state.user_request}\n"
            f"Problem Type: {problem_type}\n"
            f"Dataset Path: {dataset_path}\n"
            f"Analysis: {analysis}\n\n"
            f"Start by using `inspect_dataset` on '{dataset_path}' to understand the data, "
            f"then write a complete training script."
        )
        
        def on_message(role, content):
            if role == "assistant" and content:
                state.add_message("ml_engineer", content[:300], "info")
                
        # Phase 6: Tier Escalation
        plan = state.plan or []
        idx = state.current_step_index
        step_name = plan[idx].get("name", f"step_{idx}") if idx < len(plan) else "unknown"
        existing = state.step_results.get(step_name)
        attempt = existing.attempt_count if existing else 1
        
        current_tier = "coding"
        if attempt >= 2:
            current_tier = "planning"
            state.add_message("supervisor", f"Escalating ML Engineer to {current_tier} model tier (Attempt {attempt})", "warning")
        
        config = LoopConfig(
            max_iterations=settings.AGENTIC_MAX_ITERATIONS,
            max_tokens=settings.AGENTIC_TOKEN_BUDGET,
            model_tier=current_tier,
            tool_names=ML_TOOLS,
            on_message=on_message,
            enable_reviewer=True,
        )
        
        result = run_agentic_loop(
            system_prompt=AGENTIC_ML_SYSTEM_PROMPT,
            task=task,
            config=config,
        )
        
        # Phase 6: Run-level budget tracking
        current_tokens = state.workflow_metrics.get("total_tokens", 0)
        state.workflow_metrics["total_tokens"] = current_tokens + getattr(result, "total_tokens_used", 0)
        if state.workflow_metrics["total_tokens"] > getattr(settings, "MAX_BUDGET_TOKENS", 500_000):
            raise RuntimeError(f"Global token budget exceeded! Used: {state.workflow_metrics['total_tokens']}")
        
        if result.status == LoopStatus.TOOL_CALL_UNSUPPORTED:
            logger.warning("Tool calling not supported. Falling back to legacy ML pipeline.")
            return self._run_legacy(state)
        
        # Check for generated training script
        ml_dir = safe_join(os.getcwd(), self.output_dir, "ml_pipeline")
        script_path = safe_join(ml_dir, "train.py")
        
        if os.path.exists(script_path):
            with open(script_path, 'r', encoding='utf-8') as f:
                final_code = f.read()
            state.update_artifact("ml_training_code", final_code)
            state.update_artifact("ml_script_path", script_path)
            state.update_artifact("problem_type", problem_type)
            state.update_artifact("model_trained", True)
            state.update_artifact("dataset_available", True)
        else:
            raise RuntimeError("Agentic ML loop completed but no train.py was produced.")
        
        return state
    
    def _run_legacy(self, state: SharedState) -> SharedState:
        """Run the ML engineer in legacy mode."""
        dataset_path = state.dataset_path
        analysis = state.analysis or {}
        problem_type = analysis.get("problem_type", "regression")
        
        if not dataset_path or not os.path.exists(dataset_path):
            raise FileNotFoundError(f"Dataset not found at {dataset_path}. Data resolution must have failed.")
            
        schema_info = self._profile_data(dataset_path)
        
        # Quality gate: reject degenerate datasets
        if schema_info.get("n_rows", 0) < 30:
            raise ValueError("Dataset has fewer than 30 rows. Rejecting ML pipeline generation.")
        if schema_info.get("total_cols", 0) < 2:
            raise ValueError("Dataset has fewer than 2 columns. Rejecting ML pipeline generation.")
            
        state.add_message(
            "ml_engineer",
            f"Dataset profiled: {schema_info.get('total_cols', 0)} columns, "
            f"{schema_info.get('file_size_mb', 0)}MB. Candidates: {', '.join(schema_info.get('target_candidates', []))}",
            "info"
        )
        
        # Generate training script
        train_code = self._generate_training_script(
            state.user_request, schema_info, dataset_path, problem_type
        )
        
        ml_dir = safe_join(os.getcwd(), self.output_dir, "ml_pipeline")
        os.makedirs(ml_dir, exist_ok=True)
        
        models_dir = safe_join(os.getcwd(), self.output_dir, "models")
        os.makedirs(models_dir, exist_ok=True)
        
        script_path = safe_join(ml_dir, "train.py")
        with open(script_path, 'w', encoding='utf-8') as f:
            f.write(train_code)
            
        state.add_message("ml_engineer", f"Training script generated ({len(train_code)} chars)", "code")
        
        # Execute and heal
        execution_status = self._execute_and_heal(
            script_path, state.user_request, schema_info,
            dataset_path, problem_type, state
        )
        
        if execution_status != "success":
            raise RuntimeError(f"ML Pipeline execution failed after max retries. Last error:\n{execution_status}")
        
        with open(script_path, 'r', encoding='utf-8') as f:
            final_train_code = f.read()
        
        state.update_artifact("ml_training_code", final_train_code)
        state.update_artifact("ml_script_path", script_path)
        state.update_artifact("problem_type", problem_type)
        state.update_artifact("model_trained", True)
        state.update_artifact("dataset_available", True)
        
        return state
    
    # ================================================================
    # Entry Point
    # ================================================================
    
    def run(self, state: SharedState) -> SharedState:
        """Execute the ML Engineer workflow."""
        logger.info("ML Engineer starting task")
        start_time = time.time()
        state.add_message("ml_engineer", "Starting ML pipeline generation...", "info")
        
        try:
            if settings.AGENTIC_MODE:
                state = self._run_agentic(state)
            else:
                state = self._run_legacy(state)
            
            duration = time.time() - start_time
            state.status = "ml_generated"
            
            state.add_message(
                "ml_engineer",
                f"ML pipeline completed in {duration:.1f}s.",
                "info",
                duration=duration,
                mode="agentic" if settings.AGENTIC_MODE else "legacy",
            )
            logger.info("ML Engineer completed successfully.")
            
        except Exception as e:
            logger.error("ML Engineer failed", error=str(e))
            state.add_message("ml_engineer", f"ML pipeline failed: {str(e)[:200]}", "error")
            raise
            
        return state