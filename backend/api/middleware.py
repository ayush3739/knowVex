"""
backend/api/middleware.py

FastAPI middleware for request logging and request-id propagation.

Adds:
- X-Request-ID header (generated if missing)
- Sets request_id_var / user_id_var for the logging filter
- Logs every request with method, path, status, and latency
"""

from __future__ import annotations

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from backend.core.logging_config import request_id_var, user_id_var

logger = logging.getLogger("backend.api.request")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log every HTTP request with timing and attach X-Request-ID."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # 1. Resolve or generate request ID
        req_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        token_rid = request_id_var.set(req_id)

        # 2. Try to extract user_id from already-decoded auth (if available)
        user_id = None
        if hasattr(request.state, "user_id"):
            user_id = str(request.state.user_id)
        token_uid = user_id_var.set(user_id)

        # 3. Skip logging for noisy endpoints
        path = request.url.path
        skip_log = path in ("/health", "/", "/docs", "/openapi.json", "/favicon.ico")

        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            elapsed_ms = (time.perf_counter() - started) * 1000
            logger.exception(
                "%s %s → 500 (%.0fms)", request.method, path, elapsed_ms
            )
            raise
        else:
            elapsed_ms = (time.perf_counter() - started) * 1000
            if not skip_log:
                log_fn = logger.info if response.status_code < 400 else logger.warning
                log_fn(
                    "%s %s → %d (%.0fms)",
                    request.method,
                    path,
                    response.status_code,
                    elapsed_ms,
                )
        finally:
            request_id_var.reset(token_rid)
            user_id_var.reset(token_uid)

        response.headers["X-Request-ID"] = req_id
        return response
