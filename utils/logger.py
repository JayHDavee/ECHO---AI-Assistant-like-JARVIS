"""
ECHO — Logger
Structured logging to console + logs/echo.log
"""

import logging
import os
import sys
import io
from logging.handlers import RotatingFileHandler
import config

# Force UTF-8 output on Windows so emoji/arrows don't crash
if sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

os.makedirs(config.LOGS_DIR, exist_ok=True)

_COLORS = {
    "DEBUG":    "\033[94m",   # blue
    "INFO":     "\033[92m",   # green
    "WARNING":  "\033[93m",   # yellow
    "ERROR":    "\033[91m",   # red
    "CRITICAL": "\033[95m",   # magenta
    "RESET":    "\033[0m",
}


class ColorFormatter(logging.Formatter):
    def format(self, record):
        color  = _COLORS.get(record.levelname, "")
        reset  = _COLORS["RESET"]
        record.levelname = f"{color}{record.levelname:8}{reset}"
        return super().format(record)


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    # Console
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG)
    ch.setFormatter(ColorFormatter(
        fmt="%(asctime)s  %(levelname)s  [%(name)s]  %(message)s",
        datefmt="%H:%M:%S"
    ))

    # File
    fh = RotatingFileHandler(
        os.path.join(config.LOGS_DIR, "echo.log"),
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    fh.setLevel(logging.INFO)
    fh.setFormatter(logging.Formatter(
        fmt="%(asctime)s  %(levelname)-8s  [%(name)s]  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))

    logger.addHandler(ch)
    logger.addHandler(fh)
    return logger
