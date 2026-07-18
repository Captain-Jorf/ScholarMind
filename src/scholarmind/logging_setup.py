"""Logging configuration for ScholarMind."""

import sys

from loguru import logger

from scholarmind.config import get_settings


def configure_logging() -> None:
    """Configure the loguru logger based on application settings."""
    settings = get_settings()
    logger.remove()
    logger.add(
        sys.stdout,
        level=settings.app_log_level,
        backtrace=False,
        diagnose=False,
        enqueue=False,
    )