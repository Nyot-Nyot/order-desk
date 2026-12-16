"""Structured JSON logging with request/correlation context propagation."""

import json
import logging
import sys
from contextvars import ContextVar, Token
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

_REQUEST_ID: ContextVar[str | None] = ContextVar("orderdesk_request_id", default=None)

_STANDARD_RECORD_ATTRS = frozenset(
    {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "message",
        "module",
        "msecs",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "taskName",
        "thread",
        "threadName",
    }
)


def new_request_id() -> str:
    """Generate a new correlation identifier."""
    return uuid4().hex


def bind_request_id(value: str) -> Token[str | None]:
    """Bind a correlation id to the current context and return the reset token."""
    return _REQUEST_ID.set(value)


def reset_request_id(token: Token[str | None]) -> None:
    """Restore the previous correlation id."""
    _REQUEST_ID.reset(token)


def get_request_id() -> str | None:
    """Return the correlation id bound to the current context."""
    return _REQUEST_ID.get()


class JsonLogFormatter(logging.Formatter):
    """Render log records as single-line JSON documents."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None) or get_request_id(),
        }
        for key, value in record.__dict__.items():
            if key in _STANDARD_RECORD_ATTRS or key.startswith("_"):
                continue
            if key == "request_id":
                continue
            payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


class PlainLogFormatter(logging.Formatter):
    """Human-readable formatter used for local development."""

    def format(self, record: logging.LogRecord) -> str:
        base = super().format(record)
        request_id = getattr(record, "request_id", None) or get_request_id()
        return f"[{request_id or '-'}] {base}" if request_id else base


def configure_logging(
    level: str = "INFO",
    *,
    json_output: bool = True,
    force: bool = False,
) -> None:
    """Configure root logging with structured output.

    Existing handlers are preserved unless ``force`` is set, so test harnesses and
    process managers can keep their own capture handlers in place.
    """
    root = logging.getLogger()
    root.setLevel(level.upper())
    if root.handlers and not force:
        return

    for handler in list(root.handlers):
        root.removeHandler(handler)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter() if json_output else PlainLogFormatter())
    root.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    """Return a logger that participates in structured logging."""
    return logging.getLogger(name)
