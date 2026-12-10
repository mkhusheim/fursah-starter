from __future__ import annotations

from contextlib import asynccontextmanager
import inspect
import logging
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from opentelemetry import trace
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import routes
from .infrastructure.config import get_settings
from .infrastructure.dependencies import get_app_dependencies
from .infrastructure.errors import ErrorCode
from .infrastructure.observability import setup_observability, start_span
from .infrastructure.tracing import valid_request_id
from .schemas import ApiErrorDetail, ApiErrorResponse

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app):
    setup_observability()
    yield


app = FastAPI(title="FURSAH API", version="1.0.0", lifespan=lifespan)


async def _call_with_error_boundary(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception as exc:
        request.state.failure = type(exc).__name__
        logger.exception("Unhandled error for request_id=%s", request.state.request_id)
        handler = request.app.exception_handlers.get(
            Exception, unexpected_error_handler
        )
        handled = handler(request, exc)
        return await handled if inspect.isawaitable(handled) else handled


@app.middleware("http")
async def trace_api_request(request, call_next):
    header_id = request.headers.get("x-request-id")
    request.state.request_id = (
        header_id if valid_request_id(header_id) else str(uuid4())
    )
    path = request.url.path
    if request.method == "POST" and path == "/api/v1/discover":
        name = "POST /api/v1/discover"
    elif request.method == "GET" and path.startswith("/api/v1/opportunities/"):
        name = "GET /api/v1/opportunities/{id}"
    else:
        response = await _call_with_error_boundary(request, call_next)
        response.headers["x-request-id"] = request.state.request_id
        return response
    with start_span(name, **{"openinference.span.kind": "CHAIN"}) as span:
        request.state.span = span
        parent_id = request.headers.get("x-discovery-request-id", "")
        if name.startswith("GET") and valid_request_id(parent_id):
            span.set_attribute("discovery_request_id", parent_id)
        response = await _call_with_error_boundary(request, call_next)
        rid = request.state.request_id
        response.headers["x-request-id"] = rid
        span.set_attribute("request_id", rid)
        span.set_attribute("http.status_code", response.status_code)
        if response.status_code >= 400:
            span.set_attribute(
                "stop_reason", getattr(request.state, "failure", "http_error")
            )
            span.set_status(trace.StatusCode.ERROR)
        return response


# Registered after trace_api_request so CORS headers apply to 500 responses too.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["x-request-id"],
)


app.include_router(routes.router)


@app.exception_handler(RequestValidationError)
async def request_validation_handler(request: Request, exc: RequestValidationError):
    body = exc.body if isinstance(exc.body, dict) else {}
    body_id = body.get("request_id") if isinstance(body.get("request_id"), str) else None
    request_id = (
        body_id.strip() if valid_request_id((body_id or "").strip()) else None
    ) or getattr(request.state, "request_id", None) or str(uuid4())
    request.state.request_id = request_id
    request.state.failure = "invalid_request"
    details: list[ApiErrorDetail] = []

    for item in exc.errors():
        loc = [str(part) for part in item.get("loc", []) if part != "body"]
        details.append(
            ApiErrorDetail(
                field=".".join(loc) or None,
                message=item.get("msg", "Invalid value."),
            )
        )

    payload = ApiErrorResponse(
        request_id=request_id,
        error_code=ErrorCode.REQUEST_VALIDATION,
        message="Some of the information sent is not valid.",
        details=details,
    )
    return JSONResponse(status_code=422, content=payload.model_dump(mode="json"))


HTTP_ERRORS = {
    404: (ErrorCode.ROUTE_NOT_FOUND, "This page was not found."),
    405: (ErrorCode.METHOD_NOT_ALLOWED, "This request is not supported."),
}


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    """An unknown route or a wrong method answers in the same shape as every other error.

    Only the router raises a bare Starlette HTTPException; the app's own errors are FursahError
    and a route's HTTPException is FastAPI's subclass, which keeps its detail in FastAPI's usual
    {"detail": ...} body.
    """
    if type(exc) is not StarletteHTTPException or exc.status_code not in HTTP_ERRORS:
        return await http_exception_handler(request, exc)
    code, message = HTTP_ERRORS[exc.status_code]
    request.state.failure = code
    payload = ApiErrorResponse(request_id=request.state.request_id, error_code=code, message=message, details=[])
    return JSONResponse(status_code=exc.status_code, content=payload.model_dump(mode="json"), headers=exc.headers)


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    header_id = request.headers.get("x-request-id")
    request_id = (
        getattr(request.state, "request_id", None)
        or (header_id if valid_request_id(header_id) else None)
        or str(uuid4())
    )
    payload = ApiErrorResponse(
        request_id=request_id,
        error_code=ErrorCode.INTERNAL,
        message="Something went wrong. Please try again later.",
        details=[],
    )
    return JSONResponse(status_code=500, content=payload.model_dump(mode="json"))
