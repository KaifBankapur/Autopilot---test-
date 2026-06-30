"""
Custom exceptions for AutoPilot-ML.
"""
from typing import Optional, Dict, Any

class AutoPilotError(Exception):
    """Base exception for all AutoPilot-ML errors."""
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None, recoverable: bool = False):
        super().__init__(message)
        self.message = message
        self.details = details or {}
        self.recoverable = recoverable

# === LLM Errors ===

class LLMConnectionError(AutoPilotError):
    def __init__(self, message: str = "Failed to connect to LLM provider.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, details, recoverable=True)

class LLMModelNotFoundError(AutoPilotError):
    def __init__(self, message: str = "Requested LLM model not found.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, details, recoverable=False)

class LLMResponseError(AutoPilotError):
    def __init__(self, message: str = "Invalid or unparsable response from LLM.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, details, recoverable=True)

class LLMTimeoutError(AutoPilotError):
    def __init__(self, message: str = "LLM request timed out.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, details, recoverable=True)

class LLMCircuitOpenError(AutoPilotError):
    def __init__(self, message: str = "LLM circuit breaker is OPEN.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, details, recoverable=False)

# === Memory Errors ===

class MemoryConnectionError(AutoPilotError):
    def __init__(self, message: str = "Failed to connect to Vector DB.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, details, recoverable=True)

class MemoryStoreError(AutoPilotError):
    def __init__(self, message: str = "Failed to store project in memory.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, details, recoverable=True)

class MemoryQueryError(AutoPilotError):
    def __init__(self, message: str = "Failed to query memory.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, details, recoverable=True)

# === Agent Errors ===

class AgentError(AutoPilotError):
    def __init__(self, message: str = "General agent error.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, details, recoverable=True)

class AnalysisError(AutoPilotError):
    def __init__(self, message: str = "Failed to analyze user request.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, details, recoverable=True)

class PlanningError(AutoPilotError):
    def __init__(self, message: str = "Failed to generate project plan.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, details, recoverable=True)

# === API / System Errors ===

class ValidationError(AutoPilotError):
    def __init__(self, message: str = "Input validation failed.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, details, recoverable=False)

class RequestTooLongError(AutoPilotError):
    def __init__(self, message: str = "Request length exceeds maximum allowed.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, details, recoverable=False)

class SanitizationError(AutoPilotError):
    def __init__(self, message: str = "Input contains invalid or malicious characters.", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, details, recoverable=False)
