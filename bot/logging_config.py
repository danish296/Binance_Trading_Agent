"""Structured logging setup -- file + stderr console output."""

import logging
import os
import sys
from datetime import datetime

from .config import Settings


def setup_logging(settings: Settings | None = None) -> logging.Logger:
    """Configure logging to both a timestamped file and stderr.

    Returns the root 'trading_bot' logger used across all modules.
    """
    log_dir = settings.log_dir if settings else "logs"
    log_level = settings.log_level if settings else "DEBUG"

    os.makedirs(log_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = os.path.join(log_dir, f"trade_{timestamp}.log")

    logger = logging.getLogger("trading_bot")
    logger.setLevel(getattr(logging, log_level.upper(), logging.DEBUG))

    if logger.handlers:
        return logger

    file_fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(file_fmt)

    console_fmt = logging.Formatter("%(levelname)-8s | %(message)s")
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(console_fmt)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    logger.info("Logging initialised -> %s", log_file)
    return logger
