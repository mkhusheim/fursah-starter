"""The supplied server answers in the documented shapes, whatever the blocks do.

These tests replace the student's functions with stand-ins, so they keep passing
once the blocks are built.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import routes
from app.infrastructure.dependencies import get_app_dependencies
from app.infrastructure.errors import EvidenceValidationError
from app.main import app

client = TestClient(app)
BODY = {"request_id": "kit-1", "query": "ورشة", "profile": {}, "constraints": {}}


def test_health_is_ok():
    assert client.get("/health").json() == {"status": "ok", "service": "fursah-api"}


def test_an_unfinished_search_answers_not_implemented_with_the_request_id(monkeypatch):
    async def unfinished(request, deps):
        raise NotImplementedError("discover")

    monkeypatch.setattr(routes, "discover", unfinished)
    r = client.post("/api/v1/discover", json=BODY)
    assert r.status_code == 503
    body = r.json()
    assert body["status"] == "error" and body["error_code"] == "FURSAH_NOT_IMPLEMENTED"
    assert body["request_id"] == "kit-1" and r.headers["x-request-id"] == "kit-1"


def test_a_typed_error_gives_its_code_and_a_user_message(monkeypatch):
    async def invalid(request, deps):
        raise EvidenceValidationError("recommendation 2 names an unknown source")

    monkeypatch.setattr(routes, "discover", invalid)
    body = client.post("/api/v1/discover", json=BODY).json()
    assert body["error_code"] == "FURSAH_VALIDATION_ERROR"
    assert "unknown source" not in body["message"]


@pytest.mark.parametrize("error,status,code", [
    (NotImplementedError("get_details"), 503, "FURSAH_NOT_IMPLEMENTED"),
    (None, 404, "FURSAH_OPPORTUNITY_NOT_FOUND"),
])
def test_details_errors_use_the_error_shape(monkeypatch, error, status, code):
    repo = get_app_dependencies().repository

    def details(opportunity_id, now):
        if error:
            raise error
        return None

    monkeypatch.setattr(repo, "get_details", details)
    r = client.get("/api/v1/opportunities/any")
    assert r.status_code == status and r.json()["error_code"] == code


def test_invalid_request_is_422_and_keeps_the_request_id():
    r = client.post("/api/v1/discover", json={**BODY, "query": ""})
    assert r.status_code == 422 and r.json()["error_code"] == "FURSAH_REQUEST_VALIDATION_ERROR"
    assert r.json()["request_id"] == "kit-1"


def test_unknown_route_is_404_in_the_error_shape():
    r = client.get("/nope")
    assert r.status_code == 404 and r.json()["error_code"] == "FURSAH_ROUTE_NOT_FOUND"


@pytest.mark.parametrize("storage,application,status", [(True, True, 200), (True, False, 503), ("raise", True, 503)])
def test_ready_reflects_the_blocks_and_never_crashes(monkeypatch, storage, application, status):
    import app.workflow as workflow
    repo = get_app_dependencies().repository

    def is_ready():
        if storage == "raise":
            raise RuntimeError("store broken")
        return storage

    monkeypatch.setattr(repo, "is_ready", is_ready)
    monkeypatch.setattr(workflow, "application_is_ready", lambda deps: application)
    r = client.get("/ready")
    assert r.status_code == status
    assert r.json()["status"] == ("ready" if status == 200 else "not_ready")
