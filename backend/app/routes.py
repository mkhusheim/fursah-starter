from __future__ import annotations

import logging
import time
from dataclasses import replace
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .clock import CLASSROOM_NOW
from .infrastructure.dependencies import AppDependencies, get_app_dependencies
from .infrastructure.errors import ErrorCode, FursahError, RecordNotFound
from .infrastructure.tracing import Tracer, valid_request_id
from .schemas import (
    ApiErrorResponse,
    DiscoveryRequest,
    DiscoveryResponse,
    DiscoveryStatus,
    HealthResponse,
    OpportunityDetailsResponse,
    ReadinessResponse,
)
from .workflow import discover

logger = logging.getLogger(__name__)
router = APIRouter()
NOT_AVAILABLE = "This service is not available yet. Please try again later."
Dependencies = Annotated[AppDependencies, Depends(get_app_dependencies)]


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service="fursah-api")


@router.get("/ready", response_model=ReadinessResponse)
def ready(
    deps: Dependencies,
):
    checks, details = deps.readiness()
    is_ready = all(checks.values())
    payload = ReadinessResponse(
        status="ready" if is_ready else "not_ready",
        checks=checks,
        details=details,
    )
    if is_ready:
        return payload
    return JSONResponse(status_code=503, content=payload.model_dump(mode="json"))


def _error_response(request_id: str, code: str, message: str, status_code: int = 503):
    payload = DiscoveryResponse(
        request_id=request_id,
        status=DiscoveryStatus.ERROR,
        message=message,
        recommendations=[],
        missing_fields=[],
        error_code=code,
    )
    return JSONResponse(
        status_code=status_code, content=payload.model_dump(mode="json")
    )


@router.post("/api/v1/discover", response_model=DiscoveryResponse)
async def discover_route(
    body: DiscoveryRequest,
    request: Request,
    deps: Dependencies,
):
    deps = replace(deps, tracer=Tracer(deps.settings.trace_jsonl_path), now=CLASSROOM_NOW)
    request_id = (
        body.request_id
        if valid_request_id(body.request_id)
        else request.state.request_id
    )
    request.state.request_id = request_id
    request.state.span.set_attribute("now", deps.now.isoformat())
    body = body.model_copy(update={"request_id": request_id})
    started = time.perf_counter()

    deps.tracer.emit(
        request_id=request_id,
        step="request_received",
        component="api",
        outcome="success",
    )

    try:
        result = await discover(body, deps)
    except NotImplementedError as exc:
        logger.warning("request_id=%s not implemented yet: %s", request_id, exc)
        elapsed = (time.perf_counter() - started) * 1000
        deps.tracer.emit(
            request_id=request_id,
            step="request_failed",
            component="service",
            outcome="not_implemented",
            elapsed_ms=elapsed,
        )
        return _error_response(
            request_id,
            ErrorCode.NOT_IMPLEMENTED,
            NOT_AVAILABLE,
        )
    except FursahError as exc:
        request.state.failure = type(exc).__name__
        logger.warning("request_id=%s %s: %s", request_id, type(exc).__name__, exc)
        elapsed = (time.perf_counter() - started) * 1000
        deps.tracer.emit(
            request_id=request_id,
            step="request_failed",
            component="service",
            outcome=exc.public_code,
            elapsed_ms=elapsed,
        )
        return _error_response(
            request_id,
            exc.public_code,
            exc.public_message,
            status_code=exc.http_status,
        )
    except Exception:
        deps.tracer.emit(
            request_id=request_id,
            step="request_failed",
            component="service",
            outcome=ErrorCode.INTERNAL,
            elapsed_ms=(time.perf_counter() - started) * 1000,
        )
        raise

    elapsed = (time.perf_counter() - started) * 1000
    deps.tracer.emit(
        request_id=request_id,
        step="response_ready",
        component="api",
        outcome=result.status.value,
        elapsed_ms=elapsed,
        evidence_ids=[
            source_id for rec in result.recommendations for source_id in rec.source_ids
        ],
    )
    span = request.state.span
    span.set_attribute("outcome", result.status.value)
    span.set_attribute("recommendation_count", len(result.recommendations))
    span.set_attribute(
        "stop_reason",
        "constraint_conflict" if result.constraint_conflict else result.status.value,
    )
    return result


@router.get(
    "/api/v1/opportunities/{opportunity_id}",
    response_model=OpportunityDetailsResponse,
)
def opportunity_details(
    opportunity_id: str,
    request: Request,
    deps: Dependencies,
):
    request_id = request.state.request_id
    try:
        result = deps.repository.get_details(
            opportunity_id, CLASSROOM_NOW
        )
        if result is None:
            raise RecordNotFound()
        request.state.span.set_attribute("opportunity_id", result.opportunity_id)
        return result
    except RecordNotFound as exc:
        payload = ApiErrorResponse(
            request_id=request_id,
            error_code=exc.public_code,
            message=exc.public_message,
            details=[],
        )
        return JSONResponse(status_code=404, content=payload.model_dump(mode="json"))
    except NotImplementedError as exc:
        logger.warning("request_id=%s not implemented yet: %s", request_id, exc)
        payload = ApiErrorResponse(
            request_id=request_id,
            error_code=ErrorCode.NOT_IMPLEMENTED,
            message=NOT_AVAILABLE,
            details=[],
        )
        return JSONResponse(status_code=503, content=payload.model_dump(mode="json"))

    except FursahError as exc:
        logger.warning("request_id=%s %s: %s", request_id, type(exc).__name__, exc)
        payload = ApiErrorResponse(
            request_id=request_id,
            error_code=exc.public_code,
            message=exc.public_message,
            details=[],
        )
        return JSONResponse(
            status_code=exc.http_status, content=payload.model_dump(mode="json")
        )
