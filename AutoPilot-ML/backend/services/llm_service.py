"""
LLM Service v2 — Multi-Model Router for Local Ollama.

Supports tiered model routing (planning, coding, fast) with:
- Pydantic output validation and self-correction
- Token-aware context management
- Per-call telemetry
- Circuit breaker resilience
"""
import json
import re
import time
import contextvars
from typing import Optional, Dict, Any, List, Type, TypeVar, Callable
import httpx
import ollama
from pydantic import BaseModel, ValidationError
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type

from ..config import settings
from ..logging_config import get_logger
from ..core.circuit_breaker import llm_circuit_breaker
from ..core.resilient_json import ResilientJSONParser
from ..schemas.agent_outputs import LLMCallMetrics
from ..exceptions import (
    LLMConnectionError,
    LLMModelNotFoundError,
    LLMResponseError,
    LLMTimeoutError
)

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)

# Context variable for thread-safe streaming callbacks
_stream_callback = contextvars.ContextVar('stream_callback', default=None)

def set_stream_callback(callback: Optional[Callable[[str], None]]):
    """Set a streaming callback for the current context/thread."""
    _stream_callback.set(callback)


class LLMService:
    """
    Multi-model Ollama LLM service with validation and telemetry.
    
    Usage:
        # Simple text generation
        text = llm_service.chat("Write hello world", model_tier="coding")
        
        # Structured output with Pydantic validation
        result = llm_service.chat_structured(
            prompt="Analyze this request...",
            output_schema=AnalysisResult,
            model_tier="planning"
        )
    """
    
    # Model tier mapping
    TIER_MAP = {
        "planning": "PLANNING_MODEL",
        "coding": "CODING_MODEL",
        "fast": "FAST_MODEL",
        "default": "DEFAULT_LLM_MODEL",
    }
    
    TEMPERATURE_MAP = {
        "planning": "PLANNING_TEMPERATURE",
        "coding": "CODING_TEMPERATURE",
        "fast": "FAST_TEMPERATURE",
    }
    
    def __init__(self):
        self.client = ollama.Client(host=settings.OLLAMA_BASE_URL)
        self.default_model = settings.DEFAULT_LLM_MODEL
        # Telemetry accumulator (per-session, reset on workflow start)
        self._call_history: List[LLMCallMetrics] = []
        
    def _get_model(self, tier: str = "default") -> str:
        """Resolve model name from tier."""
        attr = self.TIER_MAP.get(tier, "DEFAULT_LLM_MODEL")
        return getattr(settings, attr, self.default_model)
    
    def _get_temperature(self, tier: str = "default", override: Optional[float] = None) -> float:
        """Resolve temperature from tier or override."""
        if override is not None:
            return override
        attr = self.TEMPERATURE_MAP.get(tier)
        if attr:
            return getattr(settings, attr, 0.7)
        return 0.7

    def is_available(self) -> bool:
        """Check if Ollama server is reachable."""
        try:
            response = httpx.get(settings.OLLAMA_BASE_URL, timeout=2.0)
            return response.status_code == 200
        except Exception:
            return False
            
    def ensure_model(self, model_name: Optional[str] = None) -> bool:
        """Check if the model exists locally."""
        model = model_name or self.default_model
        try:
            models_response = self.client.list()
            if hasattr(models_response, 'models'):
                models = models_response.models
            else:
                models = models_response.get("models", [])
            for m in models:
                m_name = None
                if hasattr(m, 'model'):
                    m_name = m.model
                elif hasattr(m, 'name'):
                    m_name = m.name
                elif isinstance(m, dict):
                    m_name = m.get("model") or m.get("name")
                
                if m_name and (m_name == model or m_name.startswith(f"{model}:")):
                    return True
            return False
        except Exception as e:
            logger.warning(f"Failed to fetch model list from Ollama: {str(e)}")
            return False

    def _estimate_tokens(self, text: str) -> int:
        """
        Rough token estimation for local models.
        Uses the ~4 chars per token heuristic (works well for English + code).
        """
        return len(text) // 4

    def _truncate_context(self, messages: List[Dict], max_tokens: int) -> List[Dict]:
        """
        Truncate message content to fit within context window.
        Preserves system message fully, truncates user messages from the front.
        """
        total = sum(self._estimate_tokens(m.get("content", "")) for m in messages)
        if total <= max_tokens:
            return messages
        
        logger.warning(
            "Context too large, truncating",
            estimated_tokens=total,
            max_tokens=max_tokens
        )
        
        truncated = []
        budget = max_tokens
        
        # System messages get full budget priority
        for msg in messages:
            if msg["role"] == "system":
                tokens = self._estimate_tokens(msg["content"])
                budget -= tokens
                truncated.append(msg)
        
        # User messages share remaining budget
        for msg in messages:
            if msg["role"] != "system":
                tokens = self._estimate_tokens(msg["content"])
                if tokens <= budget:
                    truncated.append(msg)
                    budget -= tokens
                else:
                    # Truncate the content to fit
                    chars_allowed = max(budget * 4, 200)  # At least 200 chars
                    truncated_content = msg["content"][:chars_allowed] + "\n\n[... content truncated to fit context window ...]"
                    truncated.append({**msg, "content": truncated_content})
                    budget = 0
        
        return truncated

    @llm_circuit_breaker
    @retry(
        wait=wait_exponential(multiplier=1, min=2, max=10),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type((LLMConnectionError, LLMTimeoutError, LLMResponseError))
    )
    def chat(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        format_json: bool = False,
        json_schema: Optional[Dict] = None,
        model_tier: str = "default"
    ) -> str:
        """
        Send a chat completion request to the local LLM.
        
        Args:
            prompt: User message content.
            system_prompt: Optional system message.
            temperature: Override temperature (uses tier default if None).
            format_json: Whether to force JSON output mode.
            model_tier: One of 'planning', 'coding', 'fast', 'default'.
            
        Returns:
            Raw text response from the LLM.
        """
        model = self._get_model(model_tier)
        temp = self._get_temperature(model_tier, temperature)
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        # Context window management
        max_ctx = settings.MAX_CONTEXT_TOKENS - settings.CONTEXT_RESERVE_TOKENS
        messages = self._truncate_context(messages, max_ctx)
        
        options = {"temperature": temp}
        kwargs = {
            "model": model,
            "messages": messages,
            "options": options
        }
        if json_schema:
            kwargs["format"] = json_schema
        elif format_json:
            kwargs["format"] = "json"
            
        start_time = time.time()
        success = True
        error_msg = None
        
        try:
            callback = _stream_callback.get()
            
            if callback and not format_json:
                # Streaming mode
                kwargs["stream"] = True
                response_stream = self.client.chat(**kwargs)
                content = ""
                for chunk in response_stream:
                    chunk_text = ""
                    if hasattr(chunk, 'message'):
                        chunk_text = chunk.message.content
                    elif isinstance(chunk, dict) and "message" in chunk:
                        chunk_text = chunk["message"].get("content", "")
                        
                    content += chunk_text
                    if chunk_text:
                        try:
                            callback(chunk_text)
                        except Exception as e:
                            logger.error(f"Stream callback failed: {e}")
            else:
                # Non-streaming mode
                response = self.client.chat(**kwargs)
                if hasattr(response, 'message'):
                    content = response.message.content
                else:
                    content = response.get("message", {}).get("content", "")
            
            # Output Sanity Check: Repetition detection
            if len(content) > 500:
                # Check for repeated blocks (e.g. LLM getting stuck in a loop)
                words = content.split()
                if len(words) > 100:
                    last_50_words = " ".join(words[-50:])
                    first_half = " ".join(words[:-50])
                    if first_half.count(last_50_words) > 3:
                        logger.warning("LLM repetition loop detected. Aborting response.")
                        raise LLMResponseError(details={"original_error": "Repetition loop detected in output", "model": model})
            
            return content
            
        except httpx.TimeoutException as e:
            success = False
            error_msg = str(e)
            logger.error("LLM timeout", error=error_msg, model=model)
            raise LLMTimeoutError(details={"original_error": error_msg, "model": model})
        except httpx.ConnectError as e:
            success = False
            error_msg = str(e)
            logger.error("LLM connection error", error=error_msg, model=model)
            raise LLMConnectionError(details={"original_error": error_msg, "model": model})
        except ollama.ResponseError as e:
            success = False
            error_msg = str(e)
            if "not found" in error_msg.lower():
                logger.error("LLM model not found", model=model)
                raise LLMModelNotFoundError(details={"model": model})
            logger.error("LLM response error", error=error_msg, model=model)
            raise LLMResponseError(details={"original_error": error_msg, "model": model})
        except Exception as e:
            success = False
            error_msg = str(e)
            logger.error("LLM unknown error", error=error_msg, model=model)
            raise LLMResponseError(details={"original_error": error_msg, "model": model})
        finally:
            # Record telemetry
            elapsed = time.time() - start_time
            prompt_text = " ".join(m.get("content", "") for m in messages)
            metrics = LLMCallMetrics(
                model=model,
                prompt_tokens=self._estimate_tokens(prompt_text),
                completion_tokens=self._estimate_tokens(content if success else ""),
                total_tokens=self._estimate_tokens(prompt_text) + self._estimate_tokens(content if success else ""),
                latency_seconds=round(elapsed, 3),
                success=success,
                error=error_msg
            )
            self._call_history.append(metrics)
            if settings.TELEMETRY_ENABLED:
                logger.info(
                    "LLM call completed",
                    model=model,
                    tier=model_tier,
                    tokens=metrics.total_tokens,
                    latency=f"{elapsed:.2f}s",
                    success=success
                )
    
    def chat_json(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        model_tier: str = "default"
    ) -> str:
        """Send a chat request forcing JSON response. Returns cleaned JSON string."""
        sys_prompt = (system_prompt or "") + "\n\nRespond ONLY with a valid JSON object or array."
        
        response = self.chat(
            prompt, system_prompt=sys_prompt,
            temperature=temperature, format_json=True,
            model_tier=model_tier
        )
        content = response.strip()
        
        # Cleanup potential markdown wrapper
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
            
        return content.strip()
    
    def chat_structured(
        self,
        prompt: str,
        output_schema: Type[T],
        system_prompt: Optional[str] = None,
        model_tier: str = "default",
        max_retries: int = None
    ) -> T:
        """
        Generate structured output validated against a Pydantic schema.
        
        If validation fails, the error is fed back to the LLM for self-correction
        (up to max_retries attempts). This replaces the old pattern of
        json.loads() + except: use_fallback().
        
        Args:
            prompt: The user prompt.
            output_schema: Pydantic model class to validate against.
            system_prompt: Optional system prompt (schema info is auto-appended).
            model_tier: Which model tier to use.
            max_retries: Max validation retry attempts (defaults to config).
            
        Returns:
            Validated Pydantic model instance.
            
        Raises:
            LLMResponseError: If validation fails after all retries.
        """
        retries = max_retries if max_retries is not None else settings.MAX_VALIDATION_RETRIES
        
        schema_dict = output_schema.model_json_schema()
        schema_json = json.dumps(schema_dict, indent=2)
        schema_instruction = (
            f"\n\nYou MUST respond with a JSON object that exactly matches this schema:\n"
            f"```json\n{schema_json}\n```\n"
            f"Return ONLY the JSON object. No markdown, no explanation."
        )
        
        full_system = (system_prompt or "") + schema_instruction
        current_prompt = prompt
        last_error = None
        
        for attempt in range(1, retries + 1):
            try:
                # Use native constrained decoding by passing the schema dict
                raw_json = self.chat(
                    prompt=current_prompt,
                    system_prompt=full_system,
                    json_schema=schema_dict,
                    model_tier=model_tier
                )
                
                # Cleanup potential markdown wrapper just in case
                content = raw_json.strip()
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                raw_json = content.strip()
                
                # Parse and validate
                parsed = ResilientJSONParser.parse(raw_json)
                
                # Handle case where LLM wraps in a key matching the model name
                model_name_lower = output_schema.__name__.lower()
                if isinstance(parsed, dict) and model_name_lower in parsed:
                    parsed = parsed[model_name_lower]
                
                result = output_schema.model_validate(parsed)
                
                if attempt > 1:
                    logger.info(
                        "Structured output succeeded after retry",
                        schema=output_schema.__name__,
                        attempt=attempt
                    )
                
                return result
                
            except json.JSONDecodeError as e:
                last_error = f"Invalid JSON: {str(e)}"
                logger.warning(
                    "LLM returned invalid JSON, retrying",
                    schema=output_schema.__name__,
                    attempt=attempt,
                    error=last_error
                )
            except ValidationError as e:
                last_error = f"Schema validation failed: {e.errors()}"
                logger.warning(
                    "LLM output failed schema validation, retrying",
                    schema=output_schema.__name__,
                    attempt=attempt,
                    error=last_error
                )
            except Exception as e:
                last_error = str(e)
                logger.warning(
                    "Unexpected error in structured output",
                    schema=output_schema.__name__,
                    attempt=attempt,
                    error=last_error
                )
            
            if attempt < retries:
                # Feed error back for self-correction
                current_prompt = (
                    f"Your previous response had an error:\n{last_error}\n\n"
                    f"Please fix the issue and respond again with a valid JSON object "
                    f"matching the required schema.\n\n"
                    f"Original request: {prompt}"
                )
        
        raise LLMResponseError(
            message=f"Structured output validation failed after {retries} attempts for {output_schema.__name__}",
            details={"last_error": last_error, "schema": output_schema.__name__}
        )
    
    # ================================================================
    # Telemetry
    # ================================================================
    
    def get_call_history(self) -> List[LLMCallMetrics]:
        """Get all LLM call metrics for this session."""
        return self._call_history
    
    def get_session_stats(self) -> Dict[str, Any]:
        """Get aggregated session statistics."""
        if not self._call_history:
            return {"total_calls": 0}
        
        total_tokens = sum(m.total_tokens for m in self._call_history)
        total_latency = sum(m.latency_seconds for m in self._call_history)
        failures = sum(1 for m in self._call_history if not m.success)
        
        return {
            "total_calls": len(self._call_history),
            "total_tokens": total_tokens,
            "total_latency_seconds": round(total_latency, 2),
            "avg_latency_seconds": round(total_latency / len(self._call_history), 2),
            "failure_count": failures,
            "success_rate": round((len(self._call_history) - failures) / len(self._call_history), 3),
            "models_used": list(set(m.model for m in self._call_history))
        }
    
    def reset_session_stats(self):
        """Reset telemetry for a new workflow run."""
        self._call_history = []


# Singleton instance
llm_service = LLMService()
