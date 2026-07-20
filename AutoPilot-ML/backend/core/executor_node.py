"""
Executor Node for AutoPilot-ML.

The Executor is the ONLY node in the LangGraph workflow with actual
filesystem write permission. All upstream nodes (Planner, Coder, Reviewer)
only PROPOSE changes — the Executor applies them.

Responsibilities:
1. Receive diff blocks from SharedState (proposed by agent nodes)
2. Create a git checkpoint BEFORE applying anything
3. Apply diffs using the diff engine
4. Validate file state after write
5. Report success/failure back to SharedState

This separation of concerns means:
- Agents can be safely re-run without side effects
- Every write is checkpointed for rollback
- Security is enforced in a single place
"""
import os
import time
from typing import Dict, Any, List, Optional

from ..shared_state import SharedState
from ..core.diff_engine import (
    DiffBlock,
    DiffAction,
    DiffResult,
    parse_diff_blocks,
    apply_diff_blocks,
)
from ..services.git_manager import git_manager
from ..services.sandbox import Sandbox, SandboxSecurityError
from ..config import settings
from ..logging_config import get_logger
from ..schemas.agent_outputs import StepStatus

logger = get_logger(__name__)


def executor_node(state: SharedState) -> dict:
    """
    LangGraph node that applies proposed diffs to the filesystem.

    Reads pending diff blocks from state.metadata["pending_diffs"],
    applies them with git checkpointing, and records the result.
    """
    pending_diffs = state.metadata.get("pending_diffs", [])
    
    if not pending_diffs:
        logger.info("Executor: No pending diffs to apply.")
        state.add_message("executor", "No pending diffs to apply.", "info")
        return {"metadata": state.metadata, "messages": state.messages}

    step_name = _get_current_step_name(state)
    workspace_root = state.metadata.get("workspace_root", settings.PROJECT_ROOT)

    state.add_message(
        "executor",
        f"Applying {len(pending_diffs)} diff block(s) for step '{step_name}'...",
        "info",
    )

    # 1. Git checkpoint BEFORE applying anything
    checkpoint_hash = None
    try:
        checkpoint_hash = git_manager.checkpoint(f"Pre-Executor: {step_name}")
        if checkpoint_hash:
            state.add_message("executor", f"Git checkpoint created: {checkpoint_hash}", "info")
    except Exception as e:
        logger.warning("Git checkpoint failed, proceeding without rollback safety.", error=str(e))
        state.add_message("executor", f"Git checkpoint failed: {str(e)[:100]}", "warning")

    # 2. Reconstruct DiffBlock objects from serialized dicts
    blocks = []
    for diff_dict in pending_diffs:
        blocks.append(DiffBlock(
            filepath=diff_dict["filepath"],
            action=DiffAction(diff_dict["action"]),
            search_content=diff_dict.get("search_content", ""),
            replace_content=diff_dict.get("replace_content", ""),
        ))

    # 3. Security check — ensure all paths are within workspace
    for block in blocks:
        try:
            full_path = os.path.normpath(os.path.join(workspace_root, block.filepath))
            Sandbox.assert_safe_path(full_path)
        except SandboxSecurityError as e:
            block.error = str(e)
            state.add_message("executor", f"SECURITY VIOLATION: {str(e)}", "error")
            # Remove this block — don't apply it
            blocks = [b for b in blocks if b.error is None]

    # 4. Apply diffs
    start_time = time.time()
    result = apply_diff_blocks(blocks, workspace_root)
    duration = time.time() - start_time

    # 5. Record results in state
    state.metadata["last_diff_result"] = result.to_dict()
    state.metadata["pending_diffs"] = []  # Clear pending diffs

    if result.success:
        state.add_message(
            "executor",
            f"All diffs applied successfully in {duration:.1f}s. {result.summary}",
            "info",
        )
        # Record artifacts for each created/modified file
        for filepath in result.files_created + result.files_modified:
            state.update_artifact(f"file_{filepath.replace('/', '_').replace(os.sep, '_')}", filepath)
    else:
        error_summary = "; ".join(result.errors[:3])
        state.add_message(
            "executor",
            f"Diff application had errors: {error_summary}",
            "error",
        )
        state.error = f"Executor errors: {error_summary}"

    # Store checkpoint hash for potential rollback
    if checkpoint_hash:
        state.metadata["last_checkpoint"] = checkpoint_hash

    return {
        "metadata": state.metadata,
        "messages": state.messages,
        "artifacts": state.artifacts,
        "outputs": state.outputs,
        "error": state.error,
    }


def rollback_node(state: SharedState) -> dict:
    """
    LangGraph node that rolls back the last executor operation.
    
    Uses the git checkpoint created before the last diff application
    to restore files to their previous state.
    """
    last_checkpoint = state.metadata.get("last_checkpoint")
    
    if not last_checkpoint:
        state.add_message("executor", "No checkpoint available for rollback.", "warning")
        return {"metadata": state.metadata, "messages": state.messages}
    
    try:
        import subprocess
        workspace_root = state.metadata.get("workspace_root", settings.PROJECT_ROOT)
        
        # Reset to the checkpoint
        subprocess.run(
            ["git", "reset", "--hard", last_checkpoint],
            cwd=workspace_root,
            capture_output=True,
            check=True,
        )
        state.add_message("executor", f"Rolled back to checkpoint: {last_checkpoint}", "info")
        state.metadata["last_checkpoint"] = None
        
    except Exception as e:
        state.add_message("executor", f"Rollback failed: {str(e)[:200]}", "error")
        logger.error("Rollback failed", error=str(e))
    
    return {"metadata": state.metadata, "messages": state.messages}


# ================================================================
# Helper: Serialize DiffBlocks for SharedState transport
# ================================================================

def prepare_diffs_for_state(
    llm_output: str,
    default_filepath: str = "",
) -> List[Dict[str, Any]]:
    """
    Parse LLM output into diff blocks and serialize them for SharedState.

    This is called by agent nodes to prepare their output for the Executor.

    Args:
        llm_output: Raw text output from the LLM containing diff blocks.
        default_filepath: Default filepath if none specified in blocks.

    Returns:
        List of serialized DiffBlock dicts ready for state.metadata["pending_diffs"].
    """
    blocks = parse_diff_blocks(llm_output, default_filepath)
    
    return [
        {
            "filepath": b.filepath,
            "action": b.action.value,
            "search_content": b.search_content,
            "replace_content": b.replace_content,
        }
        for b in blocks
    ]


# ================================================================
# Helper: Get current step name (shared with workflow_v2)
# ================================================================

def _get_current_step_name(state: SharedState) -> str:
    """Get the name of the current plan step."""
    plan = state.plan or []
    idx = state.current_step_index
    if idx < len(plan):
        return plan[idx].get("name", f"step_{idx}")
    return f"step_{idx}"
