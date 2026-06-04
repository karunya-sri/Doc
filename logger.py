"""
logger.py - Centralised logging for the verification system.
Writes structured logs to both console and an in-memory list so
Streamlit can show live log output to the user.
"""

import logging
import threading
from collections import deque
from typing import Deque, List

from config import LOG_FORMAT, LOG_DATEFMT

# ── Thread-safe in-memory log buffer ─────────────────────────────────────────
_log_buffer: Deque[str] = deque(maxlen=500)
_lock = threading.Lock()


class _BufferHandler(logging.Handler):
    """Appends formatted log records to the shared in-memory buffer."""

    def emit(self, record: logging.LogRecord) -> None:
        msg = self.format(record)
        with _lock:
            _log_buffer.append(msg)


def get_logger(name: str) -> logging.Logger:
    """Return (and lazily configure) a named logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.DEBUG)

        # Console handler
        ch = logging.StreamHandler()
        ch.setLevel(logging.INFO)
        ch.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=LOG_DATEFMT))
        logger.addHandler(ch)

        # In-memory buffer handler
        bh = _BufferHandler()
        bh.setLevel(logging.DEBUG)
        bh.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=LOG_DATEFMT))
        logger.addHandler(bh)

        logger.propagate = False
    return logger


def get_log_lines(last_n: int = 100) -> List[str]:
    """Return the most-recent *last_n* log lines from the in-memory buffer."""
    with _lock:
        lines = list(_log_buffer)
    return lines[-last_n:]


def clear_logs() -> None:
    """Flush the in-memory log buffer (e.g. before a new scan run)."""
    with _lock:
        _log_buffer.clear()
