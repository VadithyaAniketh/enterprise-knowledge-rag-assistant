"""Centralized logging configuration."""

import logging
import sys
from typing import Optional


def setup_logging(
    log_level: str = "INFO",
    format_string: Optional[str] = None,
) -> logging.Logger:
    """Configure standard root logging with unified formatting.

    Args:
        log_level: Standard log level string (DEBUG, INFO, WARNING, ERROR, CRITICAL).
        format_string: Optional custom log format string.

    Returns:
        Configured root logger instance.
    """
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)

    default_format = (
        "%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d - %(message)s"
    )
    fmt = format_string or default_format

    logging.basicConfig(
        level=numeric_level,
        format=fmt,
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )

    logger = logging.getLogger("enterprise_rag")
    logger.setLevel(numeric_level)
    return logger
