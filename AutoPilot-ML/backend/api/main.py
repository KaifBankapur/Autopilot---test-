"""
FastAPI application for AutoPilot-ML (Local IDE).
"""
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .routes import router
from .ws import ws_router
from .fs_routes import router as fs_router
from .terminal import terminal_router
from .middleware import (
    RequestIDMiddleware,
    TimingMiddleware,
    InputSanitizationMiddleware,
    autopilot_exception_handler,
    global_exception_handler
)
from ..exceptions import AutoPilotError
from ..logging_config import setup_logging, get_logger
from ..config import settings
from ..services.llm_service import llm_service
from ..memory.vector_memory import vector_memory

# Setup structured logging
setup_logging()
logger = get_logger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle events for the FastAPI app."""
    logger.info("Starting AutoPilot-ML...", version=settings.APP_VERSION)
    
    # Pre-flight checks
    if not llm_service.is_available():
        logger.warning("Ollama server is not reachable on startup.")
    else:
        logger.info("Ollama server is reachable.")
        if not llm_service.ensure_model():
            logger.warning(f"Default model {settings.DEFAULT_LLM_MODEL} not found in Ollama.")
            
    if not vector_memory.is_healthy():
        logger.warning("Vector memory is not healthy on startup.")
        
    yield
    
    logger.info("Shutting down AutoPilot-ML...")

app = FastAPI(
    title=settings.APP_NAME,
    description="Offline Agentic Builder API",
    version=settings.APP_VERSION,
    lifespan=lifespan
)

# Register Middleware Stack (Order matters: outer to inner)
app.add_middleware(RequestIDMiddleware)
app.add_middleware(TimingMiddleware)
app.add_middleware(InputSanitizationMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Exception Handlers
app.add_exception_handler(AutoPilotError, autopilot_exception_handler)
app.add_exception_handler(Exception, global_exception_handler)

# Include API routes
app.include_router(router)
app.include_router(ws_router)
app.include_router(fs_router)
app.include_router(terminal_router)

# Ensure directories exist
settings.ensure_directories()
os.makedirs("generated_apps/frontend", exist_ok=True)

# Mount static files for downloads and preview only
app.mount("/downloads", StaticFiles(directory="generated_apps"), name="downloads")
app.mount("/preview", StaticFiles(directory="generated_apps/frontend"), name="preview")