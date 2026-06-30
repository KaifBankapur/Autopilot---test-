"""
Security module for AutoPilot-ML.
Handles Authentication, Path Traversal Protection, and Rate Limiting logic.
"""
import os
from pathlib import Path
from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader
from ..config import settings
from ..exceptions import SanitizationError

# Simple API Key Header
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

def verify_api_key(api_key: str = Security(api_key_header)) -> bool:
    """Verify the API key if authentication is enabled."""
    # In a local IDE setting, we might not strictly enforce this if an API key isn't set
    # But as a professional system, we check if one is configured in env.
    configured_key = os.environ.get("AUTOPILOT_API_KEY")
    if configured_key:
        if api_key != configured_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API Key",
            )
    return True

def safe_join(base_directory: str, *paths: str) -> str:
    """
    Safely join a base directory with subpaths, preventing path traversal.
    Also enforces the global sandbox filesystem jail.
    """
    from ..services.sandbox import sandbox
    
    base_path = Path(base_directory).resolve()
    # Join paths
    target_path = base_path.joinpath(*paths).resolve()
    
    # Check if target is inside base
    try:
        target_path.relative_to(base_path)
    except ValueError:
        raise SanitizationError("Path traversal detected! Attempted to access files outside the allowed directory.")
        
    # Global Sandbox Jail check
    sandbox.assert_safe_path(str(target_path))
        
    return str(target_path)
