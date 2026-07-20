"""
Frontend Engineer Agent for AutoPilot-ML v2.

Generates dynamic web applications with:
- Output validation (HTML parse check, JSON structure validation)
- Self-correction loop for invalid outputs
- Multi-file generation via JSON with schema validation
- Production-grade prompts with few-shot examples
"""
import os
import json
import re
import time
from typing import Dict, Any, List, Tuple

from ..shared_state import SharedState
from ..services.llm_service import llm_service
from ..api.security import safe_join
from ..logging_config import get_logger
from ..config import settings
from ..schemas.agent_outputs import StepStatus
from .prompts import (
    FRONTEND_SYSTEM_PROMPT_TEMPLATE,
    FRONTEND_3D_STRUCTURE,
    FRONTEND_REACT_STRUCTURE,
    FRONTEND_USER_PROMPT_TEMPLATE,
)

logger = get_logger(__name__)


class FrontendEngineerAgent:
    """Frontend Engineer Agent that creates React/Vite and 3D web applications."""
    
    def __init__(self):
        self.output_dir = "generated_apps"
    
    def _validate_html(self, content: str) -> Tuple[bool, str]:
        """Basic HTML validation — checks for balanced tags and required structure."""
        # Check for basic HTML structure
        has_html = "<html" in content.lower() or "<!doctype" in content.lower()
        has_body = "<body" in content.lower()
        
        if not has_html and not has_body:
            # Could be a React component, not a full HTML file — that's okay
            return True, ""
        
        # Check for common broken tag patterns
        open_tags = re.findall(r'<([a-zA-Z][a-zA-Z0-9]*)[^>]*(?<!/)>', content)
        close_tags = re.findall(r'</([a-zA-Z][a-zA-Z0-9]*)>', content)
        self_closing = re.findall(r'<([a-zA-Z][a-zA-Z0-9]*)[^>]*/>', content)
        
        # Void elements that don't need closing tags
        void_elements = {'br', 'hr', 'img', 'input', 'meta', 'link', 'area', 'base', 'col', 'embed', 'source', 'track', 'wbr'}
        
        # Filter out void elements and self-closing from open tags
        open_non_void = [t.lower() for t in open_tags if t.lower() not in void_elements]
        close_lower = [t.lower() for t in close_tags]
        
        # Simple balance check (not perfect but catches gross errors)
        if len(open_non_void) > 0 and len(close_lower) == 0:
            return False, "HTML appears to have opening tags but no closing tags"
        
        return True, ""
    
    def _validate_json_structure(self, content: str) -> Tuple[bool, str]:
        """Validate that JSON content is parseable."""
        try:
            json.loads(content)
            return True, ""
        except json.JSONDecodeError as e:
            return False, f"Invalid JSON: {str(e)}"

    def _validate_files_dict(self, files: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """Validate the generated files dictionary."""
        errors = []
        
        if not isinstance(files, dict):
            return False, ["Output is not a dictionary"]
        
        if len(files) == 0:
            return False, ["No files were generated"]
        
        for filepath, content in files.items():
            # Path security check
            if ".." in filepath or filepath.startswith("/") or filepath.startswith("\\"):
                errors.append(f"Unsafe file path: {filepath}")
                continue
            
            # Content check
            if content is None or (isinstance(content, str) and len(content.strip()) == 0):
                errors.append(f"Empty content for file: {filepath}")
                continue
            
            # Type-specific validation
            if isinstance(content, str):
                if filepath.endswith(".html") or filepath.endswith(".htm"):
                    valid, msg = self._validate_html(content)
                    if not valid:
                        errors.append(f"{filepath}: {msg}")
                        
                if filepath.endswith(".json"):
                    valid, msg = self._validate_json_structure(content)
                    if not valid:
                        errors.append(f"{filepath}: {msg}")
        
        return len(errors) == 0, errors
        
    def _generate_frontend_code(self, task_description: str, is_3d: bool, backend_url: str, state: SharedState, max_retries: int = 3) -> Dict[str, str]:
        """Generate frontend files using LLM with validation and self-correction."""
        
        structure = FRONTEND_3D_STRUCTURE if is_3d else FRONTEND_REACT_STRUCTURE
        system_prompt = FRONTEND_SYSTEM_PROMPT_TEMPLATE.format(
            backend_url=backend_url,
            structure_instructions=structure
        )
        
        # Dynamic Few-Shot Prompting (RAG for Prompts)
        examples_str = ""
        if hasattr(state, "memory_results") and state.memory_results:
            examples = []
            for m in state.memory_results[:2]:
                if m.get("generated_code"):
                    code_snippet = m["generated_code"][:2000]
                    examples.append(f"Past Request: {m.get('user_request', m.get('request', ''))}\nRelevant Code:\n{code_snippet}")
            if examples:
                examples_str = "\n\n--- PAST SUCCESSFUL EXAMPLES ---\n" + "\n\n".join(examples) + "\n--------------------------------\n"
        
        prompt = FRONTEND_USER_PROMPT_TEMPLATE.format(
            context=f"User original request: {state.user_request}\n"
                    f"System analysis: {state.analysis}\n{examples_str}",
            frontend_task=task_description,
            backend_url=backend_url
        )
        
        message_history = [{"role": "user", "content": prompt}]
        sys_prompt_json = system_prompt + "\n\nRespond ONLY with a valid JSON object or array."
        
        for attempt in range(1, max_retries + 1):
            logger.info("Generating frontend code", attempt=attempt, max_retries=max_retries)
            state.add_message("frontend_engineer", f"Generation attempt {attempt}/{max_retries}", "info")
            
            try:
                code_json_str = llm_service.chat_multiturn(
                    messages=message_history,
                    system_prompt=sys_prompt_json,
                    format_json=True,
                    model_tier="coding"
                )
                
                # Cleanup potential markdown wrapper just in case
                code_json_str = llm_service.extract_code_block(code_json_str, default=code_json_str)
                message_history.append({"role": "assistant", "content": code_json_str})
                
                files = json.loads(code_json_str)
                
                # Handle nested "files" key
                if "files" in files and isinstance(files["files"], dict):
                    files = files["files"]
                
                # Validate the output
                is_valid, validation_errors = self._validate_files_dict(files)
                
                if is_valid:
                    state.add_message(
                        "frontend_engineer",
                        f"Frontend code generated and validated: {list(files.keys())}",
                        "code"
                    )
                    logger.info("Frontend code validated successfully", files=list(files.keys()))
                    return files
                else:
                    error_summary = "; ".join(validation_errors[:5])
                    logger.warning("Frontend validation failed", errors=error_summary)
                    state.add_message(
                        "frontend_engineer",
                        f"Validation failed: {error_summary}",
                        "validation"
                    )
                    
                    # Feed errors back to LLM for correction
                    retry_msg = (
                        f"Your previous output had these validation errors:\n"
                        + "\n".join(f"- {e}" for e in validation_errors) +
                        f"\n\nPlease fix these issues and regenerate ALL frontend files as a valid JSON object."
                    )
                    message_history.append({"role": "user", "content": retry_msg})
                    
            except json.JSONDecodeError as e:
                logger.warning("Frontend JSON parse failed", error=str(e))
                state.add_message("frontend_engineer", f"JSON parse failed: {str(e)[:200]}", "error")
                retry_msg = (
                    f"Your previous response was not valid JSON: {str(e)}\n\n"
                    f"Please respond with ONLY a valid JSON object where keys are file paths "
                    f"and values are file contents. No markdown wrappers."
                )
                message_history.append({"role": "user", "content": retry_msg})
                
            except Exception as e:
                logger.error("Failed to generate frontend code", error=str(e))
                state.add_message("frontend_engineer", f"Generation failed: {str(e)[:200]}", "error")
                if attempt == max_retries:
                    break
                continue
        
        # Final fallback
        logger.error("All frontend generation attempts failed, using error placeholder")
        state.add_message("frontend_engineer", "All attempts failed, generating error placeholder.", "error")
        return {
            "index.html": (
                "<!DOCTYPE html><html><head><title>AutoPilot-ML</title>"
                "<style>body{font-family:system-ui;display:flex;justify-content:center;align-items:center;"
                "min-height:100vh;background:#1a1a2e;color:#eee;margin:0}"
                ".card{background:#16213e;padding:2rem;border-radius:12px;max-width:600px;text-align:center}"
                "h1{color:#e94560}a{color:#0f3460}</style></head>"
                "<body><div class='card'><h1>Frontend Generation Failed</h1>"
                "<p>The AI was unable to generate valid frontend code after multiple attempts.</p>"
                "<p>Please try again with a more specific request.</p>"
                "</div></body></html>"
            )
        }

    # ================================================================
    # Agentic Mode (Phase 3)
    # ================================================================
    
    def _run_agentic(self, state: SharedState) -> SharedState:
        """Run the frontend engineer in agentic tool-calling mode."""
        from ..core.agentic_loop import run_agentic_loop, LoopConfig, LoopStatus
        from .agentic_prompts import AGENTIC_FRONTEND_SYSTEM_PROMPT, FRONTEND_TOOLS
        
        frontend_task = ""
        if state.plan:
            for step in state.plan:
                if step.get("agent") in ["frontend_engineer", "frontend"]:
                    frontend_task = step.get("description", "Create a modern web UI.")
                    break
        
        backend_url = state.get_artifact("backend_url", "http://localhost:8000")
        
        task = (
            f"User Request: {state.user_request}\n"
            f"System Analysis: {state.analysis}\n"
            f"Frontend Task: {frontend_task}\n"
            f"Backend API URL: {backend_url}\n"
        )
        
        def on_message(role, content):
            if role == "assistant" and content:
                state.add_message("frontend_engineer", content[:300], "info")
                
        # Phase 6: Tier Escalation
        plan = state.plan or []
        idx = state.current_step_index
        step_name = plan[idx].get("name", f"step_{idx}") if idx < len(plan) else "unknown"
        existing = state.step_results.get(step_name)
        attempt = existing.attempt_count if existing else 1
        
        current_tier = "coding"
        if attempt >= 2:
            current_tier = "planning"
            state.add_message("supervisor", f"Escalating frontend to {current_tier} model tier (Attempt {attempt})", "warning")
        
        config = LoopConfig(
            max_iterations=settings.AGENTIC_MAX_ITERATIONS,
            max_tokens=settings.AGENTIC_TOKEN_BUDGET,
            model_tier=current_tier,
            tool_names=FRONTEND_TOOLS,
            on_message=on_message,
            enable_reviewer=True,
        )
        
        result = run_agentic_loop(
            system_prompt=AGENTIC_FRONTEND_SYSTEM_PROMPT,
            task=task,
            config=config,
        )
        
        # Phase 6: Run-level budget tracking
        current_tokens = state.workflow_metrics.get("total_tokens", 0)
        state.workflow_metrics["total_tokens"] = current_tokens + getattr(result, "total_tokens_used", 0)
        if state.workflow_metrics["total_tokens"] > getattr(settings, "MAX_BUDGET_TOKENS", 500_000):
            raise RuntimeError(f"Global token budget exceeded! Used: {state.workflow_metrics['total_tokens']}")
        
        if result.status == LoopStatus.TOOL_CALL_UNSUPPORTED:
            logger.warning("Tool calling not supported. Falling back to legacy.")
            return self._run_legacy(state)
        
        # Update state with generated frontend artifacts
        frontend_dir = safe_join(os.getcwd(), self.output_dir, "frontend")
        if os.path.exists(frontend_dir):
            files = [f for f in os.listdir(frontend_dir) if os.path.isfile(os.path.join(frontend_dir, f))]
            state.update_artifact("frontend_dir", frontend_dir)
            state.update_artifact("frontend_files", files)
            state.update_artifact("frontend_port", 8080)
            state.update_artifact("frontend_generated", True)
        
        return state
    
    def _run_legacy(self, state: SharedState) -> SharedState:
        """Run the frontend engineer in legacy mode."""
        is_3d = False
        if state.analysis and state.analysis.get("requirements"):
            is_3d = state.analysis["requirements"].get("3d_graphics", False) or state.analysis["requirements"].get("three_d_graphics", False)
        if "3d" in state.user_request.lower():
            is_3d = True
            
        frontend_task = ""
        if state.plan:
            for step in state.plan:
                if step.get("agent") in ["frontend_engineer", "frontend"]:
                    frontend_task = step.get("description", "Create a modern web UI.")
                    break
                    
        backend_url = state.get_artifact("backend_url", "http://localhost:8000")
        
        files_dict = self._generate_frontend_code(
            frontend_task, is_3d, backend_url, state
        )
        
        frontend_dir = safe_join(os.getcwd(), self.output_dir, "frontend")
        os.makedirs(frontend_dir, exist_ok=True)
        
        for filepath, content in files_dict.items():
            safe_file_path = safe_join(frontend_dir, filepath)
            os.makedirs(os.path.dirname(safe_file_path), exist_ok=True)
            with open(safe_file_path, 'w', encoding='utf-8') as f:
                if isinstance(content, dict):
                    json.dump(content, f, indent=2)
                else:
                    f.write(str(content))
        
        launcher = safe_join(frontend_dir, "run_frontend.bat")
        with open(launcher, 'w') as f:
            f.write("@echo off\nif exist package.json (npm install && npm run dev) else (python -m http.server 8080)\npause")
        
        state.update_artifact("frontend_dir", frontend_dir)
        state.update_artifact("frontend_files", list(files_dict.keys()))
        state.update_artifact("frontend_port", 5173 if "package.json" in files_dict else 8080)
        state.update_artifact("frontend_generated", True)
        
        return state
    
    # ================================================================
    # Entry Point
    # ================================================================
    
    def run(self, state: SharedState) -> SharedState:
        """Execute the Frontend Engineer workflow on the given state."""
        logger.info("Frontend Engineer starting task")
        start_time = time.time()
        
        try:
            if settings.AGENTIC_MODE:
                state = self._run_agentic(state)
            else:
                state = self._run_legacy(state)
            
            duration = time.time() - start_time
            state.status = "frontend_generated"
            
            state.add_message(
                "frontend_engineer",
                f"Frontend generated in {duration:.1f}s.",
                "info",
                duration=duration,
                mode="agentic" if settings.AGENTIC_MODE else "legacy",
            )
            
        except Exception as e:
            logger.error("Frontend generation failed", error=str(e))
            state.add_message("frontend_engineer", f"Frontend generation failed: {str(e)[:200]}", "error")
            raise
            
        return state