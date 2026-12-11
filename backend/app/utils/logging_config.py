"""structlog JSON logging that always writes to the *current* sys.stdout (capsys-safe).

Every log line carries the mandatory observability fields; `poc_id`, `phase` and
`associate_id` are read from the environment at emit time.
"""
import logging
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager

import structlog

from app.config import get_associate_id, get_log_level, get_phase, get_poc_id


class _DynamicStdout:
    """File-like proxy that resolves sys.stdout on every write (pytest capsys swaps it)."""

    def write(self, s: str) -> int:
        return sys.stdout.write(s)

    def flush(self) -> None:
        sys.stdout.flush()


def _filter_by_level(logger, method_name: str, event_dict: dict) -> dict:
    threshold = logging.getLevelName(get_log_level())
    level = logging.getLevelName(method_name.upper())
    if isinstance(threshold, int) and isinstance(level, int) and level < threshold:
        raise structlog.DropEvent
    return event_dict


def _add_mandatory_fields(logger, method_name: str, event_dict: dict) -> dict:
    event_dict.setdefault("poc_id", get_poc_id())
    event_dict.setdefault("phase", get_phase())
    event_dict.setdefault("associate_id", get_associate_id())
    event_dict.setdefault("operation", event_dict.get("event"))
    event_dict.setdefault("duration_ms", None)
    event_dict.setdefault("status", "error" if method_name in ("error", "exception", "critical") else "success")
    event_dict.setdefault("error", None)
    event_dict.setdefault("request_id", None)
    return event_dict


_configured = False


def configure_logging(force: bool = False) -> None:
    global _configured
    if _configured and not force:
        return
    structlog.configure(
        processors=[
            _filter_by_level,
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True, key="timestamp"),
            _add_mandatory_fields,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(default=str),
        ],
        logger_factory=structlog.PrintLoggerFactory(file=_DynamicStdout()),
        cache_logger_on_first_use=False,
    )
    _configured = True


def get_logger(name: str | None = None):
    configure_logging()
    return structlog.get_logger(name)


@contextmanager
def log_operation(operation: str, **fields) -> Iterator[dict]:
    """Time a block and emit one success/error log line for it.

    The yielded dict can be filled with extra fields known only after the work runs.
    """
    logger = get_logger("app.operation")
    extra: dict = {}
    start = time.perf_counter()
    try:
        yield extra
    except Exception as exc:
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.warning(
            operation, operation=operation, duration_ms=duration_ms, status="error",
            error=getattr(exc, "message", None) or getattr(exc, "detail", None) or str(exc), **fields, **extra,
        )
        raise
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.info(operation, operation=operation, duration_ms=duration_ms, status="success", **fields, **extra)
