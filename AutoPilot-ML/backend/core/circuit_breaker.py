"""
Circuit Breaker configuration for AutoPilot-ML using pybreaker.
"""
import pybreaker
from ..logging_config import get_logger
from ..config import settings
from ..exceptions import LLMCircuitOpenError

logger = get_logger(__name__)

class CircuitBreakerListener(pybreaker.CircuitBreakerListener):
    """Listener to log circuit breaker state changes."""
    
    def state_change(self, cb, old_state, new_state):
        msg = f"Circuit breaker state changed from {old_state.name} to {new_state.name}"
        if new_state.name == "open":
            logger.error(msg)
        elif new_state.name == "half-open":
            logger.warning(msg)
        else:
            logger.info(msg)

# Initialize the LLM circuit breaker
llm_circuit_breaker = pybreaker.CircuitBreaker(
    fail_max=settings.CB_FAILURE_THRESHOLD,
    reset_timeout=settings.CB_RECOVERY_TIMEOUT,
    listeners=[CircuitBreakerListener()]
)

def check_llm_circuit():
    """Check if the LLM circuit is open and raise typed error if so."""
    if llm_circuit_breaker.current_state == "open":
        raise LLMCircuitOpenError()
