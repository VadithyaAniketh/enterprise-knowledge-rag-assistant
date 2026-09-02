"""Unit tests for centralized logging setup."""

import logging
from src.core.logging import setup_logging


def test_setup_logging_returns_logger() -> None:
    """Verify setup_logging returns a configured logger instance."""
    logger = setup_logging(log_level="DEBUG")
    assert isinstance(logger, logging.Logger)
    assert logger.name == "enterprise_rag"
    assert logger.level == logging.DEBUG


def test_setup_logging_default_level() -> None:
    """Verify setup_logging configures INFO level by default."""
    logger = setup_logging()
    assert logger.level == logging.INFO
