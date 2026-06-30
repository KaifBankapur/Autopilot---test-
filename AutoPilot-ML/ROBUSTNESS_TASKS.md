# Robustness & Model Optimization Implementation Plan

This document outlines the tasks to implement the robustness layer and the tiered model strategy.

## Phase 1: Pre-flight Checks & Diagnostics
- [x] Create `backend/services/diagnostics.py` to check Ollama health, verify the selected models are pulled, and check available system RAM.
- [x] Integrate pre-flight checks into the workflow initialization (`initialize_node` in `workflow_v2.py` or FastAPI startup). Fail fast if requirements are not met.

## Phase 2: Execution Safety (Sandboxing & Resource Limits)
- [x] Implement a Filesystem Jail: Ensure all file writes/reads by the agent are restricted to `backend/config.settings.PROJECT_ROOT`. Reject any path traversing outside (`..`).
- [x] Implement Resource Caps: For any terminal/subprocess execution, wrap it in a utility that enforces timeout limits. (Memory/CPU limits via OS-level controls if possible, but at least time caps).

## Phase 3: Recovery & Audit Logging
- [x] **Git Auto-Checkpointing**: Add a utility `backend/services/git_manager.py` that commits the project directory state before any agent write operation, allowing free diffs and rollback.
- [x] **Persistent LangGraph State**: Switch from `MemorySaver` to `SqliteSaver` in `backend/workflow_v2.py` to allow resuming workflows after a process crash.
- [x] **Audit Log**: Create `backend/services/audit_logger.py` to write structured JSON/CSV logs of every agent action (tool used, model, diff).

## Phase 4: Watchdogs & Loop Ceilings
- [x] **Hard Step Ceiling**: Update `SharedState` and `workflow_v2.py` to enforce a hard maximum on agentic loops (e.g., max 15 steps per workflow).
- [x] **Output Sanity Checks**: Add repetition/garbage detection in `llm_service.py` or `reviewer_agent.py` to abort early instead of feeding bad output forward.

## Phase 5: Tiered Model Strategy & Autonomy Controls
- [x] Update `backend/config.py` and `backend/services/llm_service.py` to support `FAST_LLM_MODEL` (e.g., `phi4-mini` or `llama-3.2-3b`) and `BACKGROUND_LLM_MODEL` (e.g., larger quantized MoE).
- [x] Route interactive chat and ghost text to the FAST model, and Composer/Planning to the BACKGROUND model.
- [x] Add an Autonomy Slider config (e.g., `AUTONOMY_LEVEL` enum: `confirm_every_step`, `batch_approve`, `fully_autonomous`). Integrate this logic into the workflow execution engine.
