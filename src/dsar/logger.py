"""Configure console and daily file logging for DSAR.

Console output defaults to INFO. General logs include DEBUG and above and are
retained for 30 days; error logs include ERROR and above and are retained for
90 days. Files rotate at midnight, are compressed to ZIP, and use queued writes.

Set ``DISABLE_LOGGING=1`` before import to start without handlers or creating
the log directory. Runtime settings are preserved while logging is disabled.

Example:
    >>> from dsar.logger import logger
    >>> logger.info("Starting DSAR processing")
"""

import os
import sys
from typing import TYPE_CHECKING

from loguru import logger


if TYPE_CHECKING:
    from loguru import Logger


DEFAULT_LOG_DIR = os.path.join(os.getcwd(), "logs")
_logging_enabled = os.environ.get("DISABLE_LOGGING") != "1"
_console_level = "INFO"

_FILE_FORMAT = (
    "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}"
)
_CONSOLE_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
)


def _configure_handlers() -> None:
    """Rebuild handlers using the current settings, respecting disabled logging."""
    logger.remove()
    if not _logging_enabled:
        return

    os.makedirs(DEFAULT_LOG_DIR, exist_ok=True)
    logger.add(
        sys.stderr,
        format=_CONSOLE_FORMAT,
        level=_console_level,
        colorize=True,
    )
    for name, level, retention in (
        ("dsar", "DEBUG", "30 days"),
        ("errors", "ERROR", "90 days"),
    ):
        logger.add(
            os.path.join(DEFAULT_LOG_DIR, f"{name}_{{time:YYYY-MM-DD}}.log"),
            rotation="00:00",
            retention=retention,
            compression="zip",
            format=_FILE_FORMAT,
            level=level,
            enqueue=True,
        )


def get_logger() -> "Logger":
    """Return the shared Loguru logger.

    Returns:
        loguru.Logger: The package-wide logger.

    Example:
        >>> log = get_logger()
    """
    return logger


def set_log_level(level: str) -> None:
    """Set the console level without changing file levels or enabling logging.

    Args:
        level (str): Case-insensitive Loguru level name.

    Raises:
        ValueError: If the level name is unknown; existing settings are preserved.

    Example:
        >>> set_log_level("WARNING")
    """
    global _console_level
    _console_level = logger.level(level.upper()).name
    _configure_handlers()


def set_log_directory(log_dir: str) -> None:
    """Set the file directory, creating it only when logging is enabled.

    Args:
        log_dir (str): Absolute or relative log directory path.

    Example:
        >>> set_log_directory("output/logs")
    """
    global DEFAULT_LOG_DIR
    DEFAULT_LOG_DIR = os.path.abspath(log_dir)
    _configure_handlers()


def disable_logging() -> None:
    """Remove all handlers and disable logging in newly started child processes.

    Example:
        >>> disable_logging()
    """
    global _logging_enabled
    _logging_enabled = False
    os.environ["DISABLE_LOGGING"] = "1"
    logger.remove()


def enable_logging() -> None:
    """Restore handlers with the saved settings if logging is disabled.

    Example:
        >>> enable_logging()
    """
    global _logging_enabled
    if not _logging_enabled:
        _logging_enabled = True
        os.environ.pop("DISABLE_LOGGING", None)
        _configure_handlers()


_configure_handlers()
