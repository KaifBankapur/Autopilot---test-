"""
Middleware and exception handlers for AutoPilot-ML.
"""
import time
import uuid
from typing import Callable, Awaitable
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from ..logging_config import get_logger
from ..exceptions import AutoPilotError, ValidationError, SanitizationError

logger = get_logger(__name__)

class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.state.request_id = request_id
        
        # Add to structlog context
        import structlog
        structlog.contextvars.bind_contextvars(request_id=request_id)
        
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

class TimingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        start_time = time.time()
        response = await call_next(request)
        process_time = time.time() - start_time
        response.headers["X-Process-Time"] = str(process_time)
        return response

class InputSanitizationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        if request.method in ["POST", "PUT", "PATCH"]:
            body = await request.body()
            if b"\x00" in body:
                return JSONResponse(
                    status_code=400,
                    content={"error": "SanitizationError", "message": "Null bytes not allowed in request body."}
                )
            if len(body) > 100_000: # 100KB limit
                return JSONResponse(
                    status_code=413,
                    content={"error": "RequestTooLongError", "message": "Request body too large."}
                )
        return await call_next(request)

async def autopilot_exception_handler(request: Request, exc: AutoPilotError):
    """Handle custom AutoPilot errors."""
    logger.error("AutoPilotError handled", error=exc.__class__.__name__, message=exc.message, details=exc.details)
    
    status_code = 500
    if isinstance(exc, (ValidationError, SanitizationError)):
        status_code = 400
        
    return JSONResponse(
        status_code=status_code,
        content={
            "error": exc.__class__.__name__,
            "message": exc.message,
            "details": exc.details,
            "request_id": getattr(request.state, "request_id", None)
        }
    )

async def global_exception_handler(request: Request, exc: Exception):
    """Fallback handler for unhandled exceptions."""
    logger.error("Unhandled exception", error=str(exc), exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "InternalServerError",
            "message": "An unexpected error occurred.",
            "request_id": getattr(request.state, "request_id", None)
        }
    )
