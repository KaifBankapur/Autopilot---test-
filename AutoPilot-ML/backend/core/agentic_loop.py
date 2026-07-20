"""
Agentic Loop Runner — The core architecture that makes AutoPilot-ML work like Cursor/Claude.

Instead of: generate_full_file → validate → regenerate_full_file_with_error (retry loop)
This does:  think → call_tool(read_file) → think → call_tool(apply_patch) → think → call_tool(run_tests) → done

The LLM decides what to do next based on real results. It can:
- Read existing files to understand context
- Write new files or apply targeted patches
- Run commands (tests, linters) to verify its work
- Search the codebase for patterns and examples
- Inspect datasets to understand data structure

Key design decisions:
1. Uses Ollama's native tool calling (not regex parsing)
2. Maintains full conversation history for multi-turn reasoning
3. Has a hard iteration ceiling (circuit breaker) to prevent runaway loops
4. Token budget tracking to prevent cost overruns
5. Tool results are automatically added back as tool-result messages
6. Falls back gracefully if tool calling is not supported by the model
"""
from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional, Set, Callable
from dataclasses import dataclass, field
from enum import Enum

from ..services.llm_service import llm_service
from ..logging_config import get_logger
from ..config import settings

logger = get_logger(__name__)


class LoopStatus(str, Enum):
    """Terminal states for the agentic loop."""
    SUCCESS = "success"
    MAX_ITERATIONS = "max_iterations"
    BUDGET_EXCEEDED = "budget_exceeded"
    ERROR = "error"
    TOOL_CALL_UNSUPPORTED = "tool_call_unsupported"


@dataclass
class LoopResult:
    """Result of running an agentic loop."""
    status: LoopStatus
    final_message: str = ""
    messages: List[Dict[str, Any]] = field(default_factory=list)
    tool_calls_made: int = 0
    total_iterations: int = 0
    total_tokens_used: int = 0
    duration_seconds: float = 0.0
    artifacts: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def succeeded(self) -> bool:
        return self.status == LoopStatus.SUCCESS


@dataclass
class LoopConfig:
    """Configuration for an agentic loop run."""
    max_iterations: int = 15
    max_tokens: int = 100_000  # Token budget for the entire loop
    model_tier: str = "coding"
    tool_names: Optional[Set[str]] = None  # None = all tools
    on_message: Optional[Callable[[str, str], None]] = None  # callback(role, content)
    on_tool_call: Optional[Callable[[str, Dict], None]] = None  # callback(tool_name, args)
    enable_reviewer: bool = False  # If True, runs ReviewerAgent before accepting completion


def run_agentic_loop(
    system_prompt: str,
    task: str,
    config: LoopConfig = None,
) -> LoopResult:
    """
    Run a tool-calling agentic loop.
    
    This is the core function that replaces the old retry loops in all agents.
    The LLM is given a system prompt, task, and access to tools. It iteratively:
    1. Thinks about what to do next
    2. Calls one or more tools
    3. Receives tool results
    4. Decides whether to call more tools or finish
    
    The loop ends when:
    - The LLM sends a message without tool calls (it's done)
    - Max iterations are reached
    - Token budget is exceeded
    
    Args:
        system_prompt: The agent's persona and instructions.
        task: The user's request / task description.
        config: Loop configuration (defaults are sensible).
    
    Returns:
        LoopResult with final message, conversation history, and metrics.
    """
    config = config or LoopConfig()
    start_time = time.time()
    
    # Import tools here to avoid circular imports
    from ..tools.registry import tool_registry
    # Trigger tool auto-registration by importing all tool modules
    _ensure_tools_registered()
    
    # Get available tools for this loop
    available_tools = tool_registry.get_ollama_tools(subset=config.tool_names)
    
    if not available_tools:
        logger.warning("No tools available for agentic loop — running in text-only mode")
    
    # Build initial messages
    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": task},
    ]
    
    total_tool_calls = 0
    total_tokens = 0
    result_artifacts: Dict[str, Any] = {}
    
    for iteration in range(1, config.max_iterations + 1):
        logger.info(f"Agentic loop iteration {iteration}/{config.max_iterations}")
        
        # Check token budget
        estimated_tokens = sum(
            llm_service._estimate_tokens(m.get("content") or "")
            for m in messages
        ) + llm_service._estimate_tokens(json.dumps(available_tools))
        if estimated_tokens > config.max_tokens:
            logger.warning("Token budget exceeded", tokens=estimated_tokens, budget=config.max_tokens)
            return LoopResult(
                status=LoopStatus.BUDGET_EXCEEDED,
                final_message=f"Token budget exceeded ({estimated_tokens}/{config.max_tokens})",
                messages=messages,
                tool_calls_made=total_tool_calls,
                total_iterations=iteration,
                total_tokens_used=estimated_tokens,
                duration_seconds=round(time.time() - start_time, 2),
                artifacts=result_artifacts,
            )
        
        # Call LLM with tools
        try:
            response = llm_service.chat_with_tools(
                messages=messages,
                tools=available_tools,
                model_tier=config.model_tier,
            )
        except NotImplementedError:
            # Model doesn't support tool calling — fall back to text-only
            logger.warning("Tool calling not supported by model. Falling back to text-only.")
            text_response = llm_service.chat_multiturn(
                messages=messages,
                model_tier=config.model_tier,
            )
            return LoopResult(
                status=LoopStatus.TOOL_CALL_UNSUPPORTED,
                final_message=text_response,
                messages=messages + [{"role": "assistant", "content": text_response}],
                tool_calls_made=0,
                total_iterations=iteration,
                duration_seconds=round(time.time() - start_time, 2),
                artifacts=result_artifacts,
            )
        except Exception as e:
            logger.error("LLM call failed in agentic loop", error=str(e))
            return LoopResult(
                status=LoopStatus.ERROR,
                final_message=f"LLM error: {str(e)[:500]}",
                messages=messages,
                tool_calls_made=total_tool_calls,
                total_iterations=iteration,
                duration_seconds=round(time.time() - start_time, 2),
                artifacts=result_artifacts,
            )
        
        # Parse the response
        assistant_message = response.get("message", {})
        content = assistant_message.get("content", "")
        tool_calls = assistant_message.get("tool_calls", [])
        
        # Fallback for models returning tool calls as text (Bug 5 fix)
        if not tool_calls and content and "{" in content and '"name"' in content:
            import re
            json_blocks = re.findall(r'```(?:json)?\s*(\{.*?\})\s*```', content, re.DOTALL)
            blocks_to_try = json_blocks if json_blocks else [content]
            
            for block in blocks_to_try:
                start_idx = block.find('{')
                end_idx = block.rfind('}')
                if start_idx != -1 and end_idx != -1:
                    try:
                        parsed = json.loads(block[start_idx:end_idx+1])
                        if isinstance(parsed, dict) and "name" in parsed and parsed.get("name") in tool_registry.tool_names:
                            tool_calls = [{"function": {"name": parsed["name"], "arguments": parsed.get("arguments", {})}}]
                            assistant_message["tool_calls"] = tool_calls
                            break
                    except json.JSONDecodeError:
                        pass
        
        # Add assistant message to history
        messages.append(assistant_message)
        
        if config.on_message and content:
            config.on_message("assistant", content)
        
        # If no tool calls, the model is done
        if not tool_calls:
            # Phase 4 Reviewer Integration
            if config.enable_reviewer:
                from ..agents.reviewer_agent import ReviewerAgent
                logger.info(f"Agent finished. Running Reviewer on {len(result_artifacts)} modified files.")
                
                if config.on_message:
                    config.on_message("system", "Running ReviewerAgent verification...")
                    
                reviewer = ReviewerAgent()
                review_result = reviewer.review_agentic_loop(task, result_artifacts)
                
                if review_result.approved:
                    logger.info("Reviewer approved the changes.")
                    if config.on_message:
                        config.on_message("system", "Code approved by ReviewerAgent.")
                else:
                    logger.info(f"Reviewer rejected: {review_result.feedback}")
                    if config.on_message:
                        config.on_message("system", f"Reviewer rejected. Feedback: {review_result.feedback}")
                    
                    # Add reviewer feedback as a user message and continue the loop
                    messages.append({
                        "role": "user",
                        "content": f"REVIEWER FEEDBACK:\nThe reviewer rejected your changes with the following feedback:\n{review_result.feedback}\n\nPlease use tools to fix these issues before finishing."
                    })
                    continue  # Resume the agentic loop
                    
            logger.info(f"Agentic loop completed after {iteration} iterations ({total_tool_calls} tool calls)")
            return LoopResult(
                status=LoopStatus.SUCCESS,
                final_message=content,
                messages=messages,
                tool_calls_made=total_tool_calls,
                total_iterations=iteration,
                total_tokens_used=estimated_tokens,
                duration_seconds=round(time.time() - start_time, 2),
                artifacts=result_artifacts,
            )
        
        # Execute each tool call
        for tool_call in tool_calls:
            func_info = tool_call.get("function", {})
            tool_name = func_info.get("name", "")
            tool_args = func_info.get("arguments", {})
            
            # Parse arguments if they're a string
            if isinstance(tool_args, str):
                try:
                    tool_args = json.loads(tool_args)
                except json.JSONDecodeError:
                    tool_args = {}
            
            logger.info(f"Executing tool: {tool_name}", args=str(tool_args)[:200])
            
            if config.on_tool_call:
                config.on_tool_call(tool_name, tool_args)
            
            # Execute the tool
            tool_result = tool_registry.execute(tool_name, **tool_args)
            total_tool_calls += 1
            
            # Track artifacts produced by file-modifying tools
            if tool_name in ["write_file", "replace_lines", "apply_patch"] and tool_result.success:
                path = tool_args.get("path", "")
                if path:
                    result_artifacts[path] = tool_result.metadata.get("path", path)
            
            # Add tool result to messages
            # Ollama expects tool results as a "tool" role message
            messages.append({
                "role": "tool",
                "content": tool_result.to_message_content(),
            })
            
            logger.info(
                f"Tool {tool_name} completed",
                success=tool_result.success,
                duration=tool_result.duration_seconds,
            )
    
    # If we get here, max iterations were reached
    logger.warning(f"Agentic loop hit max iterations ({config.max_iterations})")
    return LoopResult(
        status=LoopStatus.MAX_ITERATIONS,
        final_message=f"Max iterations reached ({config.max_iterations}). Last tool calls may not have fully resolved the task.",
        messages=messages,
        tool_calls_made=total_tool_calls,
        total_iterations=config.max_iterations,
        duration_seconds=round(time.time() - start_time, 2),
        artifacts=result_artifacts,
    )


def _ensure_tools_registered():
    """Import all tool modules to trigger auto-registration.
    
    Each tool module registers itself at import time.
    This function ensures they're all loaded.
    """
    from ..tools.registry import tool_registry
    if len(tool_registry) > 0:
        return  # Already registered
    
    # Import each tool module to trigger registration
    try:
        from ..tools import read_file  # noqa: F401
        from ..tools import write_file  # noqa: F401
        from ..tools import apply_patch  # noqa: F401
        from ..tools import replace_lines  # noqa: F401
        from ..tools import run_command  # noqa: F401
        from ..tools import search_codebase  # noqa: F401
        from ..tools import inspect_dataset  # noqa: F401
        from ..tools import list_directory  # noqa: F401
    except ImportError as e:
        logger.warning(f"Some tools failed to load: {e}")
