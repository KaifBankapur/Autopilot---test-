import os
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, AnyUrl, field_validator

class Settings(BaseSettings):
    """Application settings using pydantic-settings."""
    
    # App Settings
    APP_NAME: str = "AutoPilot-ML API"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = False
    
    # Security
    ALLOWED_ORIGINS: list[str] = Field(default=["*"])
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/autopilot.log"
    
    # Database / Memory Paths
    CHROMA_DB_PATH: str = "memory_data"
    
    # ================================================================
    # Local LLM Settings (Ollama) — Multi-Model Tiered Architecture
    # ================================================================
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    
    # Default model (backward compatible)
    DEFAULT_LLM_MODEL: str = "qwen2.5-coder:1.5b"
    
    # Tiered model routing — use different local models for different tasks
    # Tier 1: Planning & Reasoning (needs best reasoning capability)
    PLANNING_MODEL: str = "qwen2.5-coder:7b"
    
    # Tier 2: Code Generation (needs precise code output)
    CODING_MODEL: str = "qwen2.5-coder:7b"
    
    # Tier 3: Fast/Lightweight tasks (classification, validation, short answers)
    FAST_MODEL: str = "qwen2.5-coder:1.5b"
    
    # Model-specific overrides
    PLANNING_TEMPERATURE: float = 0.3
    CODING_TEMPERATURE: float = 0.1
    FAST_TEMPERATURE: float = 0.0
    
    # Token/context management
    MAX_CONTEXT_TOKENS: int = 16384  # Optimized for 16GB+ RAM / GPU
    MAX_OUTPUT_TOKENS: int = 4096
    CONTEXT_RESERVE_TOKENS: int = 512  # Reserve for system overhead
    
    # Execution sandbox
    SANDBOX_ENABLED: bool = True
    SANDBOX_MODE: str = "venv"  # "docker", "venv", or "disabled"
    SANDBOX_TIMEOUT_SECONDS: int = 300
    SANDBOX_MEMORY_LIMIT_MB: int = 512
    SANDBOX_DOCKER_IMAGE: str = "python:3.10-slim"
    
    # Circuit Breaker
    CB_FAILURE_THRESHOLD: int = 5
    CB_RECOVERY_TIMEOUT: int = 60
    
    # Agent self-correction
    MAX_VALIDATION_RETRIES: int = 3
    MAX_EXECUTION_RETRIES: int = 3
    
    # Autonomy controls
    AUTONOMY_LEVEL: str = "fully_autonomous"  # confirm_every_step, batch_approve, fully_autonomous
    
    # Phase 3: Agentic loop mode
    AGENTIC_MODE: bool = True  # True = tool-calling loop, False = legacy retry pipeline
    AGENTIC_MAX_ITERATIONS: int = 15  # Max tool-call iterations per agent run
    AGENTIC_TOKEN_BUDGET: int = 100_000  # Max tokens per agentic loop run
    MAX_BUDGET_TOKENS: int = 500_000  # Max tokens for the entire workflow run (Phase 6)
    
    # Telemetry
    TELEMETRY_ENABLED: bool = True
    
    # Core directories
    PROJECT_ROOT: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    
    # Read from .env file
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    
    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: str | list[str]) -> list[str] | str:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, list):
            return v
        return v
        
    def ensure_directories(self) -> None:
        """Ensure all required directories exist."""
        os.makedirs(os.path.dirname(self.LOG_FILE) if os.path.dirname(self.LOG_FILE) else "logs", exist_ok=True)
        os.makedirs(self.CHROMA_DB_PATH, exist_ok=True)
        os.makedirs("generated_apps", exist_ok=True)

# Create a global settings instance
settings = Settings()
