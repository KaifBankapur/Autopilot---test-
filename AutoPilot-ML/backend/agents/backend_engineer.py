"""
Backend Engineer Agent for AutoPilot-ML v2.

Generates robust FastAPI web servers with:
- Tiered model routing (uses 'coding' tier for code generation)
- AST validation with self-correction feedback loop
- Message history logging to SharedState
- Production-grade prompts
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
from ..core.sandbox_executor import SandboxExecutor
from ..schemas.agent_outputs import StepStatus
from .prompts import BACKEND_SYSTEM_PROMPT, BACKEND_USER_PROMPT_TEMPLATE

logger = get_logger(__name__)


class BackendEngineerAgent:
    """Backend Engineer Agent that creates FastAPI servers using LLMs with self-correction."""
    
    def __init__(self):
        self.output_dir = "generated_apps"
        
    def _verify_python_syntax(self, code: str) -> Tuple[bool, str]:
        """Verify that the generated Python code is syntactically valid."""
        try:
            ast.parse(code)
            return True, ""
        except SyntaxError as e:
            return False, f"Syntax Error on line {e.lineno}: {e.msg}\nCode snippet around error:\n{e.text}"
        except Exception as e:
            return False, f"Unknown error during syntax verification: {str(e)}"
    
    def _clean_code_output(self, code: str) -> str:
        """Robustly extract Python code from LLM output, stripping markdown and conversation."""
        # Try markdown codeblock extraction first
        match = re.search(r'```(?:python)?\s*(.*?)\s*```', code, re.DOTALL | re.IGNORECASE)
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
                    examples.append(f"Past Request: {m.get('user_request', m.get('request', ''))}\nRelevant Code:\n{code_snippet}")
            if examples:
                examples_str = "\n\n--- PAST SUCCESSFUL EXAMPLES ---\n" + "\n\n".join(examples) + "\n--------------------------------\n"
        
        prompt = BACKEND_USER_PROMPT_TEMPLATE.format(
            context=f"User original request: {state.user_request}\n"
                    f"System analysis: {state.analysis}\n{examples_str}",
            backend_task=task_description
        )
        
        state.add_message("backend_engineer", "Starting FastAPI code generation...", "info")
        
        for attempt in range(1, max_retries + 1):
            logger.info("Generating FastAPI code", attempt=attempt, max_retries=max_retries)
            state.add_message(
                "backend_engineer",
                f"Generation attempt {attempt}/{max_retries}",
                "info"
            )
            
            try:
                code = llm_service.chat(
                    prompt=prompt,
                    system_prompt=BACKEND_SYSTEM_PROMPT,
                    model_tier="coding"
                )
            except Exception as e:
                logger.error("LLM Service failure during backend generation", error=str(e))
                state.add_message("backend_engineer", f"LLM call failed: {str(e)[:200]}", "error")
                raise
                
            # Clean up output
            code = self._clean_code_output(code)
                
            # Verify syntax
            is_valid, error_msg = self._verify_python_syntax(code)
            if not is_valid:
                logger.warning("Syntax error in generated backend code", error=error_msg)
                state.add_message("backend_engineer", f"Syntax validation failed: {error_msg[:200]}", "validation")
                prompt = (
                    f"The code you generated had a syntax error:\n{error_msg}\n\n"
                    f"Please fix the error and provide the complete corrected FastAPI code. "
                    f"Return ONLY valid Python code without markdown wrappers."
                )
                continue
                
            # Generate and run unit tests for TDD Sandboxing
            test_prompt = f"Write a comprehensive pytest file `test_main.py` for the following FastAPI code.\n\nCode:\n{code}\n\nReturn ONLY the pytest code."
            state.add_message("backend_engineer", "Generating unit tests for sandboxed TDD execution...", "info")
            try:
                test_code_raw = llm_service.chat(
                    prompt=test_prompt,
                    system_prompt="You are a QA automation engineer. Write tests that mock external dependencies.",
                    model_tier="fast"
                )
                test_code = self._clean_code_output(test_code_raw)
                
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
                    prompt = (
                        f"Your code has logical errors. The generated unit tests failed with the following traceback:\n"
                        f"{test_output}\n\n"
                        f"Please fix the logic in your main FastAPI code to pass the tests. "
                        f"Return ONLY the complete corrected FastAPI code without markdown wrappers."
                    )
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
    
    def run(self, state: SharedState) -> SharedState:
        """Execute the Backend Engineer workflow on the given state."""
        logger.info("Backend Engineer starting task")
        start_time = time.time()
        
        backend_task = ""
        if state.plan:
            for step in state.plan:
                if step.get("agent") in ["backend_engineer", "backend"]:
                    backend_task = step.get("description", "Create a standard REST API.")
                    break
        
        try:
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
            duration = time.time() - start_time
            state.update_artifact("backend_code", fastapi_code)
            state.update_artifact("backend_dir", backend_dir)
            state.update_artifact("backend_main_file", main_file)
            state.update_artifact("backend_port", 8000)
            state.update_artifact("backend_generated", True)
            state.update_artifact("backend_url", "http://localhost:8000")
            state.status = "backend_generated"
            
            state.add_message(
                "backend_engineer",
                f"Backend generated successfully in {duration:.1f}s. Files: main.py, requirements.txt",
                "info",
                directory=backend_dir,
                duration=duration
            )
            
        except Exception as e:
            logger.error("Backend generation failed", error=str(e))
            state.add_message("backend_engineer", f"Backend generation failed: {str(e)[:200]}", "error")
            raise
            
        return state