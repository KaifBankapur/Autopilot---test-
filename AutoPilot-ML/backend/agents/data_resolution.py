import os
import time
import pandas as pd
import numpy as np
from typing import Dict, Any, Literal, List, Optional
from pydantic import BaseModel

from ..shared_state import SharedState
from ..logging_config import get_logger
from ..services.llm_service import llm_service
from ..api.security import safe_join

logger = get_logger(__name__)

class SyntheticColumnSpec(BaseModel):
    name: str
    dtype: Literal["numeric", "categorical", "boolean"]
    distribution: Literal["normal", "uniform", "lognormal", "categorical_choice"]
    params: Dict[str, Any]
    correlated_with_target: bool

class SyntheticDataSpec(BaseModel):
    problem_type: Literal["regression", "classification"]
    target_name: str
    columns: List[SyntheticColumnSpec]
    n_rows: int = 500
    noise_level: float = 0.1

class DataResolutionAgent:
    """Agent that resolves the dataset before ML training starts.
    Handles user-provided validation and synthetic semantic generation.
    """
    
    def _validate_dataset_file(self, file_path: str) -> tuple[bool, Optional[pd.DataFrame], str]:
        """Validate if the user provided file is parseable and valid."""
        try:
            if file_path.endswith('.csv'):
                df = pd.read_csv(file_path)
            elif file_path.endswith(('.xls', '.xlsx')):
                df = pd.read_excel(file_path)
            else:
                return False, None, "Unsupported file format. Use CSV or Excel."
                
            if len(df) < 30:
                return False, None, f"Dataset too small ({len(df)} rows). Need at least 30."
            if len(df.columns) < 2:
                return False, None, "Dataset needs at least 2 columns."
                
            # Check for completely null columns
            null_pct = df.isna().mean()
            if (null_pct == 1.0).all():
                return False, None, "All columns are completely null."
                
            return True, df, "Valid"
        except UnicodeDecodeError:
            return False, None, "File encoding error. Unable to read."
        except pd.errors.ParserError:
            return False, None, "File parsing error (e.g., bad delimiters)."
        except Exception as e:
            return False, None, f"Unexpected error reading file: {str(e)}"

    def _run_quality_gates(self, df: pd.DataFrame, state: SharedState) -> None:
        """Run deep quality gates on the resolved dataset.
        
        Detects:
        - All-null target columns
        - Single-value (zero-variance) targets
        - Severe class imbalance (>95% majority)
        - Columns with >90% non-numeric values masquerading as numeric
        """
        warnings = []
        
        # Identify likely target (last column heuristic, or user hint from analysis)
        target_col = None
        analysis = state.analysis or {}
        if analysis.get("target_column"):
            target_col = analysis["target_column"]
        else:
            # Heuristic: last column with few unique values, or named 'target'/'label'
            for col in reversed(df.columns):
                col_lower = col.lower()
                if col_lower in ('target', 'label', 'class', 'y', 'outcome'):
                    target_col = col
                    break
            if not target_col:
                target_col = df.columns[-1]
        
        if target_col and target_col in df.columns:
            target = df[target_col]
            
            # All-null target
            if target.isna().all():
                msg = f"Target column '{target_col}' is entirely null. Cannot train."
                warnings.append(msg)
                state.add_message("data_resolution", msg, "error")
            
            # Single-value target (zero variance)
            elif target.nunique() <= 1:
                msg = f"Target column '{target_col}' has only 1 unique value. Cannot train a meaningful model."
                warnings.append(msg)
                state.add_message("data_resolution", msg, "error")
            
            # Severe class imbalance
            elif target.nunique() < 20:
                vc = target.value_counts(normalize=True)
                majority_pct = vc.iloc[0]
                if majority_pct > 0.95:
                    msg = f"Target '{target_col}' is severely imbalanced ({majority_pct:.0%} majority class). Consider SMOTE or class weighting."
                    warnings.append(msg)
                    state.add_message("data_resolution", msg, "warning")
        
        # Columns claiming numeric but >90% non-numeric strings
        for col in df.columns:
            if df[col].dtype == 'object':
                try:
                    numeric_pct = pd.to_numeric(df[col], errors='coerce').notna().mean()
                    if 0.1 < numeric_pct < 0.9:
                        msg = f"Column '{col}' has mixed types ({numeric_pct:.0%} numeric). Needs cleaning."
                        warnings.append(msg)
                        state.add_message("data_resolution", msg, "warning")
                except Exception:
                    pass
        
        state.update_artifact("data_quality_warnings", warnings)
        state.dataset_resolution_log.extend(warnings)

    def _attempt_repair(self, file_path: str, reason: str) -> tuple[Optional[pd.DataFrame], str]:
        """Attempt to repair a dataset if validation failed."""
        if "encoding" in reason.lower() or "parsing" in reason.lower():
            try:
                # Try different encoding and delimiter
                df = pd.read_csv(file_path, encoding='ISO-8859-1', sep=None, engine='python')
                if len(df) >= 30 and len(df.columns) >= 2:
                    return df, "Repaired encoding/delimiter issues."
            except Exception:
                pass
        return None, "Repair failed."

    def _generate_synthetic_spec(self, user_request: str, analysis: dict) -> SyntheticDataSpec:
        """Use LLM to generate a semantic schema for synthetic data based on the request."""
        system_prompt = (
            "You are a Data Architect. Define a realistic dataset schema to satisfy the user's request.\n"
            "Respond ONLY with a JSON object matching the SyntheticDataSpec schema."
        )
        prompt = (
            f"User Request: {user_request}\n"
            f"System Analysis: {analysis}\n\n"
            "Create a realistic schema for this problem. "
            "For 'params', if normal: provide 'mean' and 'std'. "
            "If uniform: 'low' and 'high'. "
            "If categorical_choice: 'choices' (list of strings). "
            "Set n_rows to at least 500."
        )
        
        spec = llm_service.chat_structured(
            prompt=prompt,
            output_schema=SyntheticDataSpec,
            system_prompt=system_prompt,
            model_tier="planning"
        )
        return spec

    def _build_synthetic_dataframe(self, spec: SyntheticDataSpec) -> pd.DataFrame:
        """Generate a pandas DataFrame strictly from code (numpy), based on the spec."""
        np.random.seed(42)
        n = spec.n_rows
        df = pd.DataFrame()
        
        # Base latent variable for correlations
        latent = np.random.normal(0, 1, n)
        
        for col in spec.columns:
            if col.dtype == "numeric":
                if col.distribution == "normal":
                    mean = col.params.get("mean", 0)
                    std = col.params.get("std", 1)
                    if col.correlated_with_target:
                        val = mean + std * (latent + np.random.normal(0, spec.noise_level, n))
                    else:
                        val = np.random.normal(mean, std, n)
                elif col.distribution == "uniform":
                    low = col.params.get("low", 0)
                    high = col.params.get("high", 1)
                    val = np.random.uniform(low, high, n)
                else: # lognormal or fallback
                    val = np.random.lognormal(0, 1, n)
                df[col.name] = val
                
            elif col.dtype == "categorical":
                choices = col.params.get("choices", ["A", "B", "C"])
                if col.correlated_with_target:
                    # Probabilities skewed by latent variable
                    bins = pd.qcut(latent, len(choices), labels=choices)
                    # Add some noise
                    noise_mask = np.random.rand(n) < spec.noise_level
                    val = np.where(noise_mask, np.random.choice(choices, n), bins)
                else:
                    val = np.random.choice(choices, n)
                df[col.name] = val
                
            elif col.dtype == "boolean":
                val = np.random.rand(n) > 0.5
                df[col.name] = val
                
        # Generate target
        if spec.problem_type == "regression":
            target = 50 + 20 * latent + np.random.normal(0, spec.noise_level * 50, n)
            df[spec.target_name] = target
        else: # classification
            probs = 1 / (1 + np.exp(-latent))
            target = (probs > 0.5).astype(int)
            df[spec.target_name] = target
            
        return df

    def run(self, state: SharedState) -> SharedState:
        logger.info("DataResolutionAgent starting task")
        start_time = time.time()
        
        dataset_path = state.dataset_path
        dataset_resolved = False
        df = None
        
        if dataset_path and os.path.exists(dataset_path):
            valid, df, reason = self._validate_dataset_file(dataset_path)
            if valid:
                state.update_artifact("dataset_source", "user_provided")
                dataset_resolved = True
                state.add_message("data_resolution", f"Verified user-provided dataset: {reason}", "info")
            else:
                repaired_df, repair_note = self._attempt_repair(dataset_path, reason)
                if repaired_df is not None:
                    state.update_artifact("dataset_source", "user_provided_repaired")
                    dataset_resolved = True
                    df = repaired_df
                    state.add_message("data_resolution", f"Repaired user dataset: {repair_note}", "warning")
                else:
                    state.add_message("data_resolution", f"User file unusable ({reason}) — falling back to synthetic.", "error")
        
        if not dataset_resolved:
            state.add_message("data_resolution", "Generating semantic synthetic dataset...", "info")
            spec = self._generate_synthetic_spec(state.user_request, state.analysis or {})
            state.update_artifact("synthetic_spec", spec.model_dump())
            df = self._build_synthetic_dataframe(spec)
            state.update_artifact("dataset_source", "synthetic")
            
            # Save synthetic dataset to disk so ML step can pick it up
            output_dir = safe_join(os.getcwd(), "generated_apps", "data")
            os.makedirs(output_dir, exist_ok=True)
            synthetic_path = safe_join(output_dir, "synthetic_dataset.csv")
            df.to_csv(synthetic_path, index=False)
            state.dataset_path = synthetic_path # Update path for downstream
            
            state.add_message("data_resolution", f"Generated {spec.n_rows} synthetic rows for {spec.problem_type}.", "info")
            
            # Emit synthetic data warning for downstream README generation
            state.update_artifact("synthetic_data_warning",
                "⚠️ SYNTHETIC DATA WARNING: This model was trained on AI-generated synthetic data. "
                "Replace with real data before production use. Synthetic data may not capture real-world "
                "distributions, edge cases, or domain-specific patterns."
            )
            
        # Run deep quality gates on the resolved dataset
        if df is not None:
            self._run_quality_gates(df, state)
            
        # Common artifact for downstream profiling (if needed in-memory)
        state.update_artifact("dataset_available", True)
        
        duration = time.time() - start_time
        state.add_message(
            "data_resolution",
            f"Dataset resolution completed in {duration:.1f}s.",
            "info",
            duration=duration
        )
        return state
