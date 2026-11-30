"""
backend/core/logging_config.py

Centralized logging configuration for KnowVex.

Usage:
    from backend.core.logging_config import setup_logging
    setup_logging()   # call once at app startup (main.py lifespan)

Then in every module:
    import logging
    logger = logging.getLogger(__name__)
    logger.info("something happened")

Features:
- Pretty colored dev logs (LOG_FORMAT=pretty, the default)
- JSON structured logs for production (LOG_FORMAT=json)
- Silences noisy third-party loggers (httpx, httpcore, urllib3)
- Sets root level from LOG_LEVEL env var (default: INFO)
"""

from __future__ import annotations

import logging
import os
import sys
from contextvars import ContextVar
from typing import Any

# ---------------------------------------------------------------------------
# Request-scoped context (set by middleware, read by filter)
# ---------------------------------------------------------------------------
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
user_id_var: ContextVar[str | None] = ContextVar("user_id", default=None)

# ANSI color palette for pretty formatter
_COLORS = {
    "DEBUG": "\033[36m",     # cyan
    "INFO": "\033[32m",      # green
    "WARNING": "\033[33m",   # yellow
    "ERROR": "\033[31m",     # red
    "CRITICAL": "\033[1;31m",  # bold red
}
_RESET = "\033[0m"
_DIM = "\033[2m"
_BOLD = "\033[1m"


class _KnowVexFilter(logging.Filter):
    """Inject request_id and user_id into every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get() or "-"  # type: ignore[attr-defined]
        record.user_id = user_id_var.get() or "-"  # type: ignore[attr-defined]
        return True


class _PrettyFormatter(logging.Formatter):
    """Colored, human-readable log lines for dev terminals."""

    def format(self, record: logging.LogRecord) -> str:
        color = _COLORS.get(record.levelname, "")
        level = f"{color}{record.levelname:<8}{_RESET}"

        # Shorten logger name: backend.api.routes.chat → b.a.r.chat
        parts = record.name.split(".")
        if len(parts) > 1:
            short_name = ".".join(p[0] for p in parts[:-1]) + "." + parts[-1]
        else:
            short_name = record.name

        name = f"{_DIM}{short_name}{_RESET}"
        msg = record.getMessage()

        req = getattr(record, "request_id", "-")
        line = f"{level} {name}  {msg}"
        if req != "-":
            line = f"{level} {_DIM}[{req}]{_RESET} {name}  {msg}"

        if record.exc_info and not record.exc_text:
            record.exc_text = self.formatException(record.exc_info)
        if record.exc_text:
            line += "\n" + record.exc_text

        return line


class _JsonFormatter(logging.Formatter):
    """Single-line JSON logs for production / log aggregators."""

    def format(self, record: logging.LogRecord) -> str:
        import json
        import time as _time

        payload: dict[str, Any] = {
            "ts": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        req = getattr(record, "request_id", "-")
        uid = getattr(record, "user_id", "-")
        if req != "-":
            payload["request_id"] = req
        if uid != "-":
            payload["user_id"] = uid

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def setup_logging() -> None:
    """Configure the root logger once. Call from lifespan/startup."""

    log_level = os.environ.get("LOG_LEVEL", "INFO").upper()
    log_format = os.environ.get("LOG_FORMAT", "pretty").lower()

    root = logging.getLogger()
    # Remove existing handlers (uvicorn adds its own)
    root.handlers.clear()
    root.setLevel(getattr(logging, log_level, logging.INFO))

    handler = logging.StreamHandler(sys.stderr)
    handler.addFilter(_KnowVexFilter())

    if log_format == "json":
        handler.setFormatter(_JsonFormatter())
    else:
        handler.setFormatter(_PrettyFormatter())

    root.addHandler(handler)

    # Silence noisy third-party loggers
    for noisy in (
        "httpx",
        "httpcore",
        "urllib3",
        "urllib3.connectionpool",
        "hpack",
        "watchfiles",
        "multipart",
        "multipart.multipart",
    ):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    # Keep uvicorn access log at INFO but suppress its default formatting
    logging.getLogger("uvicorn.access").handlers.clear()
    logging.getLogger("uvicorn.error").handlers.clear()
    logging.getLogger("uvicorn.access").propagate = True
    logging.getLogger("uvicorn.error").propagate = True

    logging.getLogger(__name__).debug(
        "Logging configured: level=%s format=%s", log_level, log_format
    )
