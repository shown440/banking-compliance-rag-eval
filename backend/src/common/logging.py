"""Structured logging with request correlation.

Two formats, chosen by ``LOG_FORMAT``:

``console``  human-readable, aligned, for development.
``json``     one JSON object per line, for production log shipping.

Every record carries a ``request_id`` taken from a :class:`ContextVar`, so
a log line emitted deep inside the reranker can be tied back to the HTTP
request that caused it without threading an id through twenty function
signatures.

Redaction: the formatter strips anything that looks like a secret before
writing. A logger is the most common accidental exfiltration path in a
financial application — someone logs a whole settings object, and the DB
password lands in a shipped log file forever.

গোপন তথ্য লগে যাওয়া সবচেয়ে সাধারণ ভুল — তাই formatter নিজেই মুছে দেয়।
"""

from __future__ import annotations

import json
import logging
import re
import sys
from contextvars import ContextVar
from typing import Any, ClassVar

from src.config import get_settings

#: Correlation id for the in-flight request. Set by the API middleware.
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
#: Authenticated subject, when there is one. Never the password or token.
actor_var: ContextVar[str] = ContextVar("actor", default="-")

#: Keys whose values are replaced with ``***`` wherever they appear.
_SECRET_KEY_PATTERN = re.compile(
    r"(password|passwd|secret|token|api_key|apikey|authorization|cookie|jwt)",
    re.IGNORECASE,
)
#: Bearer tokens and long base64url blobs appearing inside free text.
_SECRET_VALUE_PATTERN = re.compile(r"(Bearer\s+[A-Za-z0-9._\-]{10,}|eyJ[A-Za-z0-9._\-]{20,})")

_RESERVED = frozenset(
    {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "taskName",
        "message",
        "asctime",
    }
)


def redact(value: Any) -> Any:
    """Recursively mask secret-looking keys and values."""
    if isinstance(value, dict):
        return {
            k: ("***" if _SECRET_KEY_PATTERN.search(str(k)) else redact(v))
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    if isinstance(value, str):
        return _SECRET_VALUE_PATTERN.sub("***", value)
    return value


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": redact(record.getMessage()),
            "request_id": request_id_var.get(),
            "actor": actor_var.get(),
        }
        extras = {
            k: v for k, v in record.__dict__.items() if k not in _RESERVED and not k.startswith("_")
        }
        if extras:
            payload["extra"] = redact(extras)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, ensure_ascii=False)


class _ConsoleFormatter(logging.Formatter):
    _COLOURS: ClassVar[dict[str, str]] = {
        "DEBUG": "\033[36m",
        "INFO": "\033[32m",
        "WARNING": "\033[33m",
        "ERROR": "\033[31m",
        "CRITICAL": "\033[1;41m",
    }
    _RESET = "\033[0m"

    def __init__(self, *, colour: bool) -> None:
        super().__init__(datefmt="%H:%M:%S")
        self._colour = colour

    def format(self, record: logging.LogRecord) -> str:
        level = record.levelname
        tint = self._COLOURS.get(level, "") if self._colour else ""
        reset = self._RESET if self._colour and tint else ""
        rid = request_id_var.get()
        suffix = f"  [{rid[:8]}]" if rid != "-" else ""
        name = record.name.replace("src.", "")
        message = redact(record.getMessage())
        line = (
            f"{self.formatTime(record, self.datefmt)} "
            f"{tint}{level:<8}{reset} {name:<28} {message}{suffix}"
        )
        if record.exc_info:
            line += "\n" + self.formatException(record.exc_info)
        return line


def configure_logging(force: bool = False) -> None:
    """Install handlers on the root logger. Idempotent.

    Called once from the API lifespan and from each CLI entry point.
    ``uvicorn``'s own loggers are re-pointed at our handler so a request
    log line and an application log line share one format and one
    correlation id.
    """
    settings = get_settings()
    root = logging.getLogger()
    if root.handlers and not force:
        return
    root.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    if settings.log_format == "json":
        handler.setFormatter(_JsonFormatter())
    else:
        handler.setFormatter(_ConsoleFormatter(colour=sys.stdout.isatty()))

    root.addHandler(handler)
    root.setLevel(settings.log_level)

    # Third-party loggers that are noisy at INFO and say nothing useful.
    for noisy, level in {
        "httpx": logging.WARNING,
        "httpcore": logging.WARNING,
        "urllib3": logging.WARNING,
        "sentence_transformers": logging.WARNING,
        "chromadb": logging.WARNING,
        "sqlalchemy.engine": logging.INFO if settings.db_echo_sql else logging.WARNING,
    }.items():
        logging.getLogger(noisy).setLevel(level)

    for uvicorn_logger in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(uvicorn_logger)
        lg.handlers = [handler]
        lg.propagate = False


def get_logger(name: str) -> logging.Logger:
    """Module-level logger. Always ``get_logger(__name__)``."""
    return logging.getLogger(name)
