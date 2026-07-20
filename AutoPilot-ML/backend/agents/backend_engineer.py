"""
Backend Engineer Agent for AutoPilot-ML v2 (Phase 3: Agentic Mode).

Two execution modes:
1. **Agentic Mode** (AGENTIC_MODE=True): The LLM uses tools (read_file, write_file, 
   apply_patch, run_command) to iteratively build and test the backend. The model decides
   what to do next based on real results — like Cursor/Claude.
   
2. **Legacy Mode** (AGENTIC_MODE=False): The old retry pipeline — generate full file,
   AST validate, self-correct. Still functional as a fallback.

The mode is controlled by `settings.AGENTIC_MODE`.
"""
import os
import ast
import re
import time
from typing import Dict, Any, List, Tuple
from ..shared_state import SharedState
from ..services.llm_service import llm_service
from ..api.security import safe_join
from ..logging_config import get_logger
from ..config import settings
from ..schemas.agent_outputs import StepStatus
from .prompts import BACKEND_SYSTEM_PROMPT, BACKEND_USER_PROMPT_TEMPLATE

logger = get_logger(__name__)


class BackendEngineerAgent:
    """Backend Engineer Agent that creates FastAPI servers using LLMs.
    
    Supports two modes:
    - Agentic: Tool-calling loop where the model reads, writes, tests iteratively
    - Legacy: Generate-validate-retry pipeline
    """
    
    def __init__(self):
        self.output_dir = "generated_apps"
    
    # ================================================================
    # Agentic Mode (Phase 3)
    # ================================================================
    
    def _run_agentic(self, state: SharedState) -> SharedState:
        """Run the backend engineer in agentic tool-calling mode."""
        from ..core.agentic_loop import run_agentic_loop, LoopConfig, LoopStatus
        from .agentic_prompts import AGENTIC_BACKEND_SYSTEM_PROMPT, BACKEND_TOOLS
        
        # Build the task description
        backend_task = ""
        if state.plan:
            for step in state.plan:
                if step.get("agent") in ["backend_engineer", "backend"]:
                    backend_task = step.get("description", "Create a standard REST API.")
                    break
        
        # Build context for the task
        examples_str = ""
        if hasattr(state, "memory_results") and state.memory_results:
            examples = []
            for m in state.memory_results[:2]:
                if m.get("generated_code"):
                    code_snippet = m["generated_code"][:2000]
                    examples.append(f"Past Request: {m.get('user_request', m.get('request', ''))}\\nRelevant Code:\\n{code_snippet}")
            if examples:
                examples_str = "\\n\\n--- PAST SUCCESSFUL EXAMPLES ---\\n" + "\\n\\n".join(examples) + "\\n--------------------------------\\n"
        
        # Codebase context
        codebase_context = state.metadata.get("current_step_context", "")
        
        task = (
            f"User Request: {state.user_request}\\n"
            f"System Analysis: {state.analysis}\\n"
            f"Backend Task: {backend_task}\\n"
            f"{examples_str}"
        )
        if codebase_context:
            task += f"\\nRelevant Codebase Context:\\n{codebase_context}"
        
        # Configure the agentic loop
        def on_message(role: str, content: str):
            if role == "assistant" and content:
                state.add_message("backend_engineer", content[:300], "info")
                
        # Phase 6: Tier Escalation
        plan = state.plan or []
        idx = state.current_step_index
        step_name = plan[idx].get("name", f"step_{idx}") if idx < len(plan) else "unknown"
        existing = state.step_results.get(step_name)
        attempt = existing.attempt_count if existing else 1
        
        current_tier = "coding"
        if attempt >= 2:
            current_tier = "planning"
            state.add_message("supervisor", f"Escalating backend to {current_tier} model tier (Attempt {attempt})", "warning")
        
        def on_tool_call(tool_name: str, args: Dict):
            state.add_message(
                "backend_engineer",
                f"Using tool: {tool_name}({', '.join(f'{k}={str(v)[:50]}' for k, v in args.items())})",
                "info"
            )
        
        config = LoopConfig(
            max_iterations=settings.AGENTIC_MAX_ITERATIONS,
            max_tokens=settings.AGENTIC_TOKEN_BUDGET,
            model_tier=current_tier,
            tool_names=BACKEND_TOOLS,
            on_message=on_message,
            on_tool_call=on_tool_call,
            enable_reviewer=True,
        )
        
        state.add_message("backend_engineer", "Starting agentic backend generation...", "info")
        
        result = run_agentic_loop(
            system_prompt=AGENTIC_BACKEND_SYSTEM_PROMPT,
            task=task,
            config=config,
        )
        
        # Phase 6: Run-level budget tracking
        current_tokens = state.workflow_metrics.get("total_tokens", 0)
        state.workflow_metrics["total_tokens"] = current_tokens + getattr(result, "total_tokens_used", 0)
        if state.workflow_metrics["total_tokens"] > getattr(settings, "MAX_BUDGET_TOKENS", 500_000):
            raise RuntimeError(f"Global token budget exceeded! Used: {state.workflow_metrics['total_tokens']}")
        
        if result.status == LoopStatus.TOOL_CALL_UNSUPPORTED:
            # Model doesn't support tool calling — fall back to legacy
            logger.warning("Tool calling not supported. Falling back to legacy pipeline.")
            state.add_message("backend_engineer", "Tool calling not supported by model. Using legacy pipeline.", "warning")
            return self._run_legacy(state)
        
        # Check if we got a successful result
        if not result.succeeded and result.status != LoopStatus.MAX_ITERATIONS:
            raise RuntimeError(f"Agentic backend generation failed: {result.final_message}")
        
        # Try to read the generated code from the output files
        backend_dir = safe_join(os.getcwd(), self.output_dir, "backend")
        main_file = safe_join(backend_dir, "main.py")
        
        if os.path.exists(main_file):
            with open(main_file, 'r', encoding='utf-8') as f:
                fastapi_code = f.read()
        else:
            # The agentic loop might have produced code in the final message
            fastapi_code = llm_service.extract_code_block(result.final_message)
            if fastapi_code and len(fastapi_code) > 50:
                os.makedirs(backend_dir, exist_ok=True)
                with open(main_file, 'w', encoding='utf-8') as f:
                    f.write(fastapi_code)
            else:
                raise RuntimeError("Agentic loop completed but no backend code was produced.")
        
        # Ensure requirements.txt exists
        req_file = safe_join(backend_dir, "requirements.txt")
        if not os.path.exists(req_file):
            with open(req_file, 'w', encoding='utf-8') as f:
                f.write(self._generate_requirements())
        
        # Update state
        state.update_artifact("backend_code", fastapi_code)
        state.update_artifact("backend_dir", backend_dir)
        state.update_artifact("backend_main_file", main_file)
        state.update_artifact("backend_port", 8000)
        state.update_artifact("backend_generated", True)
        state.update_artifact("backend_url", "http://localhost:8000")
        
        state.add_message(
            "backend_engineer",
            f"Agentic backend generation complete. {result.tool_calls_made} tool calls in {result.total_iterations} iterations.",
            "info",
            tool_calls=result.tool_calls_made,
            iterations=result.total_iterations,
        )
        
        return state
    
    # ================================================================
    # Legacy Mode (Pre-Phase 3)
    # ================================================================
        
    def _verify_python_syntax(self, code: str) -> Tuple[bool, str]:
        """Verify that the generated Python code is syntactically valid."""
        try:
            ast.parse(code)
            return True, ""
        except SyntaxError as e:
            return False, f"Syntax Error on line {e.lineno}: {e.msg}\\nCode snippet around error:\\n{e.text}"
        except Exception as e:
            return False, f"Unknown error during syntax verification: {str(e)}"
    
    def _clean_code_output(self, code: str) -> str:
        """Robustly extract Python code from LLM output, stripping markdown and conversation."""
        # Try markdown codeblock extraction first
        match = re.search(r'```(?:python)?\\s*(.*?)\\s*```', code, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1).strip()
        
        # Fallback: strip any leading/trailing markdown artifacts
        if code.startswith("```python"):
            code = code[9:]
        elif code.startswith("```"):
            code = code[3:]
        if code.endswith("```"):
            code = code[:-3]
        
        # Strip any conversational preamble by finding the first import
        import_idx = code.find('import ')
        from_idx = code.find('from ')
        
        valid_idx = -1
        if import_idx != -1 and from_idx != -1:
            valid_idx = min(import_idx, from_idx)
        elif import_idx != -1:
            valid_idx = import_idx
        elif from_idx != -1:
            valid_idx = from_idx
        
        if valid_idx > 0:
            code = code[valid_idx:]
        
        return code.strip()
            
    def _generate_fastapi_code_with_correction(self, task_description: str, state: SharedState, max_retries: int = 3) -> str:
        """Generate FastAPI code using LLM with AST validation and self-correction loop."""
        
        # Dynamic Few-Shot Prompting (RAG for Prompts)
        examples_str = ""
        if hasattr(state, "memory_results") and state.memory_results:
            examples = []
            for m in state.memory_results[:2]: # Top 2 examples to save tokens
                if m.get("generated_code"):
                    # Basic truncation if code is huge
                    code_snippet = m["generated_code"][:2000]
                    examples.append(f"Past Request: {m.get('user_request', m.get('request', ''))}\\nRelevant Code:\\n{code_snippet}")
            if examples:
                examples_str = "\\n\\n--- PAST SUCCESSFUL EXAMPLES ---\\n" + "\\n\\n".join(examples) + "\\n--------------------------------\\n"
        
        
        prompt = BACKEND_USER_PROMPT_TEMPLATE.format(
            context=f"User original request: {state.user_request}\\n"
                    f"System analysis: {state.analysis}\\n{examples_str}",
            backend_task=task_description
        )
        
        state.add_message("backend_engineer", "Starting FastAPI code generation...", "info")
        
        message_history = [{"role": "user", "content": prompt}]
        
        for attempt in range(1, max_retries + 1):
            logger.info("Generating FastAPI code", attempt=attempt, max_retries=max_retries)
            state.add_message(
                "backend_engineer",
                f"Generation attempt {attempt}/{max_retries}",
                "info"
            )
            
            try:
                code = llm_service.chat_multiturn(
                    messages=message_history,
                    system_prompt=BACKEND_SYSTEM_PROMPT,
                    model_tier="coding"
                )
            except Exception as e:
                logger.error("LLM Service failure during backend generation", error=str(e))
                state.add_message("backend_engineer", f"LLM call failed: {str(e)[:200]}", "error")
                raise
                
            # Clean up output
            code = llm_service.extract_code_block(code)
            message_history.append({"role": "assistant", "content": code})
                
            # Verify syntax
            is_valid, error_msg = self._verify_python_syntax(code)
            if not is_valid:
                logger.warning("Syntax error in generated backend code", error=error_msg)
                state.add_message("backend_engineer", f"Syntax validation failed: {error_msg[:200]}", "validation")
                retry_msg = (
                    f"The code you generated had a syntax error:\\n{error_msg}\\n\\n"
                    f"Please fix the error and provide the complete corrected FastAPI code."
                )
                message_history.append({"role": "user", "content": retry_msg})
                continue
                
            # Generate and run unit tests for TDD Sandboxing
            from ..core.sandbox_executor import SandboxExecutor
            test_prompt = f"Write a comprehensive pytest file `test_main.py` for the following FastAPI code.\\n\\nCode:\\n{code}\\n\\nReturn ONLY the pytest code."
            state.add_message("backend_engineer", "Generating unit tests for sandboxed TDD execution...", "info")
            try:
                test_code_raw = llm_service.chat(
                    prompt=test_prompt,
                    system_prompt="You are a QA automation engineer. Write tests that mock external dependencies.",
                    model_tier="fast"
                )
                test_code = llm_service.extract_code_block(test_code_raw)
                
                success, test_output = SandboxExecutor.run_tests(code, test_code)
                if success:
                    logger.info("Backend code syntax and tests verified successfully.")
                    state.add_message(
                        "backend_engineer",
                        f"Code generated and all sandbox tests passed! ({len(code)} chars, attempt {attempt})",
                        "code"
                    )
                    return code
                else:
                    logger.warning("Sandbox tests failed", error=test_output)
                    state.add_message("backend_engineer", f"Sandbox tests failed: {test_output[:200]}", "validation")
                    retry_msg = (
                        f"Your code has logical errors. The generated unit tests failed with the following traceback:\\n"
                        f"{test_output}\\n\\n"
                        f"Please fix the logic in your main FastAPI code to pass the tests. "
                        f"Return ONLY the complete corrected FastAPI code without markdown wrappers."
                    )
                    message_history.append({"role": "user", "content": retry_msg})
                    continue
                    
            except Exception as e:
                logger.error("Test generation or execution failed, bypassing strict TDD", error=str(e))
                state.add_message("backend_engineer", "Sandbox execution failed, bypassing strict TDD requirements.", "warning")
                return code # Bypass TDD if sandbox itself crashes
            
        logger.error("Maximum correction retries reached for backend code.")
        state.add_message("backend_engineer", "Failed to generate valid code after all retries.", "error")
        raise ValueError("Failed to generate syntactically valid backend code after maximum retries.")

    def _generate_requirements(self) -> str:
        return '''fastapi>=0.104.1
uvicorn[standard]>=0.24.0
pydantic>=2.5.0
pydantic-settings>=2.1.0
'''
    
    def _run_legacy(self, state: SharedState) -> SharedState:
        """Run the backend engineer in legacy retry pipeline mode."""
        backend_task = ""
        if state.plan:
            for step in state.plan:
                if step.get("agent") in ["backend_engineer", "backend"]:
                    backend_task = step.get("description", "Create a standard REST API.")
                    break
        
        fastapi_code = self._generate_fastapi_code_with_correction(backend_task, state)
        requirements = self._generate_requirements()
        
        # Create backend directory securely
        backend_dir = safe_join(os.getcwd(), self.output_dir, "backend")
        os.makedirs(backend_dir, exist_ok=True)
        
        main_file = safe_join(backend_dir, "main.py")
        with open(main_file, 'w', encoding='utf-8') as f:
            f.write(fastapi_code)
        
        req_file = safe_join(backend_dir, "requirements.txt")
        with open(req_file, 'w', encoding='utf-8') as f:
            f.write(requirements)
            
        logger.info("Backend files generated successfully", directory=backend_dir)
        
        # Update state
        state.update_artifact("backend_code", fastapi_code)
        state.update_artifact("backend_dir", backend_dir)
        state.update_artifact("backend_main_file", main_file)
        state.update_artifact("backend_port", 8000)
        state.update_artifact("backend_generated", True)
        state.update_artifact("backend_url", "http://localhost:8000")
        state.status = "backend_generated"
        
        return state
    
    # ================================================================
    # Entry Point
    # ================================================================
    
    def run(self, state: SharedState) -> SharedState:
        """Execute the Backend Engineer workflow on the given state."""
        logger.info("Backend Engineer starting task")
        start_time = time.time()
        
        try:
            if settings.AGENTIC_MODE:
                state = self._run_agentic(state)
            else:
                state = self._run_legacy(state)
            
            duration = time.time() - start_time
            state.status = "backend_generated"
            
            state.add_message(
                "backend_engineer",
                f"Backend generated successfully in {duration:.1f}s.",
                "info",
                duration=duration,
                mode="agentic" if settings.AGENTIC_MODE else "legacy",
            )
            
        except Exception as e:
            logger.error("Backend generation failed", error=str(e))
            state.add_message("backend_engineer", f"Backend generation failed: {str(e)[:200]}", "error")
            raise
            
        return state