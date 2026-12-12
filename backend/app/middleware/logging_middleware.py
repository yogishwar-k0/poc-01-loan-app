"""Request-ID propagation plus request entry/exit structured logs."""
import re
import time
import uuid

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.utils.logging_config import get_logger

REQUEST_ID_HEADER = "X-Request-ID"
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        supplied = request.headers.get(REQUEST_ID_HEADER, "")
        # Client-supplied IDs end up in every log line and the response header, so accept only a short safe token.
        request_id = supplied if _VALID_REQUEST_ID.match(supplied) else f"req_{uuid.uuid4().hex[:12]}"
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        logger = get_logger("app.request")
        operation = f"{request.method} {request.url.path}"
        start = time.perf_counter()
        logger.info("request_started", operation=operation, method=request.method, path=request.url.path)
        try:
            response = await call_next(request)
        except Exception as exc:
            logger.exception(
                "request_failed",
                operation=operation,
                duration_ms=round((time.perf_counter() - start) * 1000, 2),
                status="error",
                error=str(exc),
            )
            raise
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.info(
            "request_completed",
            operation=operation,
            duration_ms=duration_ms,
            status="success" if response.status_code < 400 else "error",
            error=f"HTTP {response.status_code}" if response.status_code >= 400 else None,
            status_code=response.status_code,
        )
        response.headers[REQUEST_ID_HEADER] = request_id
        structlog.contextvars.clear_contextvars()
        return response
