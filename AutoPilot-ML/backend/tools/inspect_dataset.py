"""
inspect_dataset tool — Profile a CSV/Excel file for ML tasks.

Returns statistical profile: column types, null percentages,
unique counts, target candidates, etc.
"""
import os
from .base import Tool, ToolResult
from .registry import tool_registry
from ..api.security import safe_join


class InspectDatasetTool(Tool):
    """Profile a CSV or Excel dataset to understand its structure."""

    @property
    def name(self) -> str:
        return "inspect_dataset"

    @property
    def description(self) -> str:
        return (
            "Profile a CSV or Excel dataset file. Returns column names, data types, "
            "null percentages, unique value counts, sample values, and target column candidates. "
            "Use this before writing ML training code to understand the data."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the CSV or Excel file (relative to workspace).",
                },
                "n_rows": {
                    "type": "integer",
                    "description": "Number of sample rows to include in the output. Defaults to 5.",
                },
            },
            "required": ["path"],
        }

    def execute(self, path: str, n_rows: int = 5, **kwargs) -> ToolResult:
        try:
            import pandas as pd
        except ImportError:
            return ToolResult(success=False, error="pandas is not installed.")

        workspace = os.getcwd()
        try:
            safe_path = safe_join(workspace, path)
        except Exception as e:
            return ToolResult(success=False, error=f"Path traversal blocked: {e}")

        if not os.path.exists(safe_path):
            return ToolResult(success=False, error=f"File not found: {path}")

        try:
            if safe_path.endswith(".csv"):
                df = pd.read_csv(safe_path, nrows=10000)
            elif safe_path.endswith((".xls", ".xlsx")):
                df = pd.read_excel(safe_path, nrows=10000)
            else:
                return ToolResult(success=False, error="Unsupported file format. Use CSV or Excel.")

            import numpy as np

            # Build profile
            profile_lines = [
                f"Dataset: {path}",
                f"Shape: {df.shape[0]} rows × {df.shape[1]} columns",
                f"File size: {os.path.getsize(safe_path) / 1024:.1f} KB",
                f"Duplicate rows: {df.duplicated().sum()}",
                "",
                "## Column Details",
                f"{'Column':<30} {'Dtype':<12} {'Nulls%':<8} {'Unique':<8} {'Role Hint':<15} {'Sample Values'}",
                "-" * 110,
            ]

            target_candidates = []
            quality_warnings = []
            all_null_cols = []
            single_value_cols = []
            high_cardinality_cols = []
            id_like_cols = []

            for col in df.columns:
                dtype = str(df[col].dtype)
                null_pct_val = df[col].isna().mean()
                null_pct = f"{null_pct_val*100:.1f}%"
                n_unique = df[col].nunique()
                samples = ", ".join(str(x) for x in df[col].dropna().head(3).tolist())

                # Classify column role
                role_hint = "unknown"
                if null_pct_val == 1.0:
                    role_hint = "ALL_NULL ⚠️"
                    all_null_cols.append(col)
                elif n_unique <= 1:
                    role_hint = "CONSTANT ⚠️"
                    single_value_cols.append(col)
                elif n_unique == len(df):
                    role_hint = "id_drop"
                    id_like_cols.append(col)
                elif df[col].dtype in ["float64", "float32"]:
                    role_hint = "numeric"
                elif df[col].dtype in ["int64", "int32"]:
                    if n_unique < 20:
                        role_hint = "categorical"
                    else:
                        role_hint = "numeric"
                elif df[col].dtype == "object":
                    if n_unique > 100:
                        role_hint = "high_card ⚠️"
                        high_cardinality_cols.append(col)
                    else:
                        role_hint = "categorical"
                elif df[col].dtype == "bool":
                    role_hint = "boolean"

                profile_lines.append(f"{col:<30} {dtype:<12} {null_pct:<8} {n_unique:<8} {role_hint:<15} {samples}")

                # Identify target candidates with scoring
                if 1 < n_unique < 20 and df[col].dtype == "object":
                    target_candidates.append(f"{col} (classification, {n_unique} classes)")
                elif df[col].dtype in ["float64", "int64"] and n_unique > 5 and n_unique != len(df):
                    target_candidates.append(f"{col} (regression)")

            # Quality Gates
            profile_lines.append("")
            profile_lines.append("## Data Quality Report")

            if all_null_cols:
                msg = f"⚠️ ALL-NULL columns (should drop): {', '.join(all_null_cols)}"
                profile_lines.append(msg)
                quality_warnings.append(msg)

            if single_value_cols:
                msg = f"⚠️ CONSTANT columns (zero variance, should drop): {', '.join(single_value_cols)}"
                profile_lines.append(msg)
                quality_warnings.append(msg)

            if id_like_cols:
                msg = f"ℹ️ ID-like columns (unique per row, should drop): {', '.join(id_like_cols)}"
                profile_lines.append(msg)

            if high_cardinality_cols:
                msg = f"⚠️ High-cardinality categoricals (>100 unique, needs encoding strategy): {', '.join(high_cardinality_cols)}"
                profile_lines.append(msg)
                quality_warnings.append(msg)

            if len(df) < 30:
                msg = f"⚠️ Very small dataset ({len(df)} rows). Model may overfit."
                profile_lines.append(msg)
                quality_warnings.append(msg)

            # Target class balance analysis
            target_balance = {}
            for cand in target_candidates:
                col_name = cand.split(" (")[0]
                if col_name in df.columns:
                    vc = df[col_name].value_counts(normalize=True)
                    if len(vc) <= 20:  # Only for classification-sized targets
                        balance = {str(k): round(float(v), 3) for k, v in vc.items()}
                        target_balance[col_name] = balance
                        majority_pct = vc.iloc[0]
                        if majority_pct > 0.9:
                            msg = f"⚠️ Target '{col_name}' is highly imbalanced ({majority_pct:.0%} majority class)"
                            profile_lines.append(msg)
                            quality_warnings.append(msg)

            if not quality_warnings:
                profile_lines.append("✅ No critical data quality issues detected.")

            profile_lines.append("")
            profile_lines.append(f"## Target Candidates: {', '.join(target_candidates) if target_candidates else 'None identified'}")

            if target_balance:
                profile_lines.append("")
                profile_lines.append("## Target Class Distribution")
                for col_name, dist in target_balance.items():
                    profile_lines.append(f"  {col_name}: {dist}")

            profile_lines.append("")
            profile_lines.append(f"## First {n_rows} Rows")
            profile_lines.append(df.head(n_rows).to_string(index=False))

            return ToolResult(
                success=True,
                output="\n".join(profile_lines),
                metadata={
                    "n_rows": len(df),
                    "n_cols": len(df.columns),
                    "columns": list(df.columns),
                    "target_candidates": target_candidates,
                    "target_class_balance": target_balance,
                    "quality_warnings": quality_warnings,
                    "all_null_cols": all_null_cols,
                    "single_value_cols": single_value_cols,
                    "high_cardinality_cols": high_cardinality_cols,
                    "id_like_cols": id_like_cols,
                },
            )
        except Exception as e:
            return ToolResult(success=False, error=f"Failed to profile dataset: {e}")


# Auto-register
tool_registry.register(InspectDatasetTool())
