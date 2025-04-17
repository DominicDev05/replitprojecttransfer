"""
Structured Logger Module

Provides structured logging capabilities using structlog.
"""

import sys
import logging
import structlog
from typing import Dict, Any, Optional

from solana_token_discovery.config.settings import settings

# Configure standard logging
logging.basicConfig(
    format="%(message)s",
    stream=sys.stdout,
    level=getattr(logging, settings.logging.log_level)
)

# Configure structlog
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer() if settings.logging.log_format.lower() == "json"
        else structlog.dev.ConsoleRenderer(),
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

def get_logger(name: str, **kwargs: Any) -> structlog.stdlib.BoundLogger:
    """
    Get a structured logger with the given name and context.
    
    Args:
        name: Logger name (usually the module name)
        **kwargs: Additional context to be included in all log messages
        
    Returns:
        Structured logger instance
    """
    # Add environment to context
    context = {"environment": settings.environment}
    context.update(kwargs)
    
    # Create logger
    logger = structlog.get_logger(name)
    
    # Bind context
    for key, value in context.items():
        logger = logger.bind(**{key: value})
    
    return logger

class Logger:
    """Logger class that provides structured logging capabilities"""
    
    def __init__(self, name: str, **kwargs: Any):
        """
        Initialize the logger.
        
        Args:
            name: Logger name (usually the module name)
            **kwargs: Additional context to be included in all log messages
        """
        self.logger = get_logger(name, **kwargs)
    
    def debug(self, message: str, **kwargs: Any) -> None:
        """Log a debug message"""
        self.logger.debug(message, **kwargs)
    
    def info(self, message: str, **kwargs: Any) -> None:
        """Log an info message"""
        self.logger.info(message, **kwargs)
    
    def warning(self, message: str, **kwargs: Any) -> None:
        """Log a warning message"""
        self.logger.warning(message, **kwargs)
    
    def error(self, message: str, **kwargs: Any) -> None:
        """Log an error message"""
        self.logger.error(message, **kwargs)
    
    def critical(self, message: str, **kwargs: Any) -> None:
        """Log a critical message"""
        self.logger.critical(message, **kwargs)
    
    def exception(self, message: str, exc_info: Any = True, **kwargs: Any) -> None:
        """Log an exception with traceback"""
        self.logger.exception(message, exc_info=exc_info, **kwargs)
    
    def with_context(self, **kwargs: Any) -> 'Logger':
        """Create a new logger with additional context"""
        return Logger(self.logger.name, **kwargs)

# Create global logger instance
logger = Logger("solana_token_discovery")