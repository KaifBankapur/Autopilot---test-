"""
Structured logging configuration using structlog.
"""
import logging
import logging.handlers
import sys
import structlog
from .config import settings

def setup_logging():
    """Configure structured logging."""
    settings.ensure_directories()
    
    # Configure standard logging to route to structlog
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    
    # File handler with rotation (10MB, 5 backups)
    file_handler = logging.handlers.RotatingFileHandler(
        filename=settings.LOG_FILE,
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8"
    )
    file_handler.setLevel(log_level)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    
    # Basic config
    logging.basicConfig(
        format="%(message)s",
        level=log_level,
        handlers=[file_handler, console_handler]
    )

    # Structlog config
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            # Conditional formatting: JSON for files, ConsoleRenderer for console
            # For simplicity here we just use JSONRenderer and route everything through standard logging
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    # Configure formatters for handlers
    formatter_json = structlog.stdlib.ProcessorFormatter(
        processor=structlog.processors.JSONRenderer()
    )
    formatter_console = structlog.stdlib.ProcessorFormatter(
        processor=structlog.dev.ConsoleRenderer(colors=settings.DEBUG)
    )
    
    file_handler.setFormatter(formatter_json)
    console_handler.setFormatter(formatter_console)

def get_logger(name: str):
    """Get a structured logger."""
    return structlog.get_logger(name)
