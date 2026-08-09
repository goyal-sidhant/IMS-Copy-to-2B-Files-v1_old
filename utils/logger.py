# utils/logger.py
"""Application logging: rotating file log in the app folder."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
LOG_DIR = APP_DIR / "logs"
LOG_FILE = LOG_DIR / "gst_tool.log"

_configured = False


def get_logger(name: str = "gst_tool") -> logging.Logger:
    """Return the app logger, configuring the rotating file handler once."""
    global _configured
    logger = logging.getLogger("gst_tool")
    if not _configured:
        try:
            LOG_DIR.mkdir(exist_ok=True)
            handler = RotatingFileHandler(
                LOG_FILE, maxBytes=1_000_000, backupCount=5, encoding="utf-8"
            )
            handler.setFormatter(logging.Formatter(
                "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
            ))
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
        except OSError:
            # Logging must never break the app (e.g. read-only folder)
            logger.addHandler(logging.NullHandler())
        _configured = True
    if name and name != "gst_tool":
        return logger.getChild(name)
    return logger


def get_log_file() -> Path:
    """Path of the active log file (for the View Log button)."""
    return LOG_FILE
