"""Structured logging utility for all platform modules."""

import logging
from pathlib import Path
from typing import Optional

from config.settings import LOGS_DIR


def get_logger(name: str, log_file: Optional[str] = "platform.log", level: int = logging.INFO) -> logging.Logger:
    """Create or retrieve a configured logger with console and file handlers.

    Args:
        name: Logger name, typically ``__name__``.
        log_file: Optional log filename inside ``logs/``. Pass ``None`` to log to console only.
        level: Logging severity level (e.g., ``logging.INFO``).

    Returns:
        Configured ``logging.Logger`` instance.
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(level)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    if log_file:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        file_path: Path = LOGS_DIR / log_file
        file_handler = logging.FileHandler(file_path, encoding="utf-8")
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    logger.propagate = False
    return logger
