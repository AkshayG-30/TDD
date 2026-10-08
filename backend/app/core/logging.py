"""Structured logging configuration."""

import logging
import sys
from datetime import datetime, timezone
from typing import Optional

from app.core.config import get_settings


def setup_logging(level: Optional[str] = None) -> logging.Logger:
    """Configure and return the application logger."""
    settings = get_settings()
    log_level = level or settings.log_level

    # Create logger
    logger = logging.getLogger("tkd")
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # Avoid duplicate handlers
    if logger.handlers:
        return logger

    # Console handler with structured format
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger


def get_logger(name: str = "tkd") -> logging.Logger:
    """Get a named logger under the tkd namespace."""
    return logging.getLogger(f"tkd.{name}")


def log_pipeline_event(logger: logging.Logger, stage: str, data: dict) -> None:
    """Log a structured pipeline event. Filters out sensitive fields."""
    safe_data = {k: v for k, v in data.items() if "key" not in k.lower() and "secret" not in k.lower()}
    timestamp = datetime.now(timezone.utc).isoformat()
    logger.info(f"[{stage}] timestamp={timestamp} | {safe_data}")
