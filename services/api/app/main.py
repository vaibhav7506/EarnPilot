from __future__ import annotations

import logging
import os
import re
from collections.abc import Awaitable, Callable
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.system import router as system_router
from app.api.v1 import router as v1_router
from app.core.errors import DomainError
from app.core.logging import (
    configure_logging,
    current_request_id,
    current_trace_id,
    reset_request_id,
    reset_trace_id,
    set_request_id,
    set_trace_id,
)

TRACE_HEADER = "x-trace-id"
REQUEST_HEADER = "x-request-id"
TRACE_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    configure_logging("api", os.environ.get("LOG_LEVEL", "INFO"))
    application = FastAPI(
        title="EarnPilot Control Plane",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
    )

    def error_response(error: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=error.status_code,
            content={
                "error": {
                    "code": error.code,
                    "message": error.message,
                    "details": error.details,
                    "request_id": current_request_id(),
                    "trace_id": current_trace_id(),
                }
            },
        )

    @application.exception_handler(DomainError)
    async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
        return error_response(exc)

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return error_response(
            DomainError(
                "request_validation_failed",
                "request validation failed",
                422,
                {
                    "errors": [
                        {key: value for key, value in item.items() if key not in {"ctx", "url"}}
                        for item in exc.errors()
                    ]
                },
            )
        )

    @application.middleware("http")
    async def trace_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        candidate = request.headers.get(TRACE_HEADER, "")
        trace_id = candidate if TRACE_PATTERN.fullmatch(candidate) else str(uuid4())
        request_candidate = request.headers.get(REQUEST_HEADER, "")
        request_id = (
            request_candidate if TRACE_PATTERN.fullmatch(request_candidate) else str(uuid4())
        )
        trace_token = set_trace_id(trace_id)
        request_token = set_request_id(request_id)
        started = perf_counter()
        try:
            response = await call_next(request)
            response.headers[TRACE_HEADER] = trace_id
            response.headers[REQUEST_HEADER] = request_id
            logger.info(
                "request.completed",
                extra={
                    "fields": {
                        "method": request.method,
                        "path": request.url.path,
                        "status_code": response.status_code,
                        "duration_ms": round((perf_counter() - started) * 1000, 3),
                    }
                },
            )
            return response
        finally:
            reset_request_id(request_token)
            reset_trace_id(trace_token)

    application.include_router(system_router)
    application.include_router(v1_router)
    return application


app = create_app()
