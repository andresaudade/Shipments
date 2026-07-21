"""HTTP observability middleware."""

import logging
from collections.abc import Awaitable, Callable
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request, Response

from app.core.logging import bind_request_id, reset_request_id


logger = logging.getLogger(__name__)


def register_observability_middleware(app: FastAPI) -> None:
    """Log request lifecycle events without request bodies or credentials."""

    @app.middleware("http")
    async def log_request(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = str(uuid4())
        request.state.request_id = request_id
        token = bind_request_id(request_id)
        started_at = perf_counter()
        logger.info(
            "request_received",
            extra={
                "http_method": request.method,
                "http_path": request.url.path,
            },
        )
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            logger.info(
                "response_completed",
                extra={
                    "http_method": request.method,
                    "http_path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": round((perf_counter() - started_at) * 1000, 3),
                },
            )
            return response
        finally:
            reset_request_id(token)
