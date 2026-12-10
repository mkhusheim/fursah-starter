"""Check for workflow.py: the reply has the documented shape, whatever your design.

Run:  python -m pytest checks/test_workflow_contract.py

The check posts a few of the eval queries to /api/v1/discover. The model is a
fake: `ModelClient.complete` is replaced by a canned answer (the same fake as in
test_request_reading.py), so the check needs no key and no network. A design
that calls the model some other way than through `ModelClient` is not covered
here: the 24-case eval (python -m evals.run_eval) covers it.

Depends on other blocks: it builds a store with your prepare(), loads it with
your repository and runs your whole workflow, so it stays red until those work.

It checks the shape only: one of the documented statuses, the request_id echoed,
1 to 3 recommendations when the status is ok, and every recommendation backed
by an opportunity and sources in your store. Whether the answers are the right
ones is the eval's job.
"""
import pytest
from fastapi.testclient import TestClient

from app.infrastructure.config import Settings
from app.infrastructure.dependencies import AppDependencies, get_app_dependencies
from app.infrastructure.tracing import Tracer
from app.llm.client import ModelClient
from app.main import app
from app.repository import OpportunityRepository
from app.schemas import DiscoveryResponse
from app.workflow import application_is_ready

from helpers import IntentModel, prepared_data_dir

CASES = {
    "DEV-01": dict(query="أبحث عن نشاط في إدارة مشروع صغير في مكة المكرمة",
                   constraints={"location_preference": ["مكة المكرمة"]},
                   intent=dict(topic="إدارة مشروع صغير", cities=["مكة المكرمة"])),
    "DEV-07": dict(query="أبحث عن فعالية في تصميم الملصق الثقافي",
                   constraints={"opportunity_types": ["event"]},
                   intent=dict(topic="تصميم الملصق الثقافي", types=["event"])),
    "DEV-10": dict(query="أبحث عن نشاط في تصوير القصص بالهاتف برسوم لا تتجاوز 150 ريال",
                   constraints={"max_budget_sar": 150},
                   intent=dict(topic="تصوير القصص بالهاتف", budget=150)),
    "DEV-16": dict(query="أبحث عن نشاط في لوحات Power BI قبل منتصف نوفمبر 2026",
                   constraints={"available_from": "2026-10-18", "available_to": "2026-11-15"},
                   intent=dict(topic="لوحات Power BI", date_from="2026-10-18", date_to="2026-11-15")),
}


@pytest.fixture(autouse=True)
def forget_the_dependency_override():
    yield
    app.dependency_overrides.pop(get_app_dependencies, None)


def build_deps(monkeypatch) -> AppDependencies:
    """Dependencies over a store built by YOUR prepare(); the model key and name are dummies."""
    data_dir = prepared_data_dir()
    monkeypatch.setenv("OPENROUTER_API_KEY", "contract-check-key")
    monkeypatch.setenv("FURSAH_MODEL", "contract-check-model")
    monkeypatch.setenv("FURSAH_DATA_DIR", str(data_dir))
    dependencies = AppDependencies(settings=Settings(_env_file=None), repository=OpportunityRepository(data_dir), tracer=Tracer(""))
    app.dependency_overrides[get_app_dependencies] = lambda: dependencies
    return dependencies


def post(monkeypatch, case_id: str | None, request_id: str | None = None) -> tuple[AppDependencies, dict, int]:
    deps = build_deps(monkeypatch)
    case = CASES[case_id or "DEV-01"]
    fake = IntentModel(**case["intent"])
    monkeypatch.setattr(ModelClient, "complete", lambda self, *args, **kwargs: fake.complete(*args, **kwargs))
    body = {"query": case["query"], "profile": {"interests": [], "skills": None}, "constraints": case["constraints"]}
    if request_id:
        body["request_id"] = request_id
    reply = TestClient(app).post("/api/v1/discover", json=body)
    data = reply.json()
    if data.get("error_code") == "FURSAH_NOT_IMPLEMENTED":
        raise NotImplementedError("discover")
    assert data.get("status") != "error", (
        f"your design returned an error reply ({data.get('error_code')}) for a plain question with a valid model answer"
    )
    assert reply.status_code == 200, reply.text
    return deps, data, reply.status_code


@pytest.mark.parametrize("case_id", list(CASES))
def test_the_reply_has_one_documented_status_and_echoes_the_request_id(monkeypatch, case_id):
    _, data, _ = post(monkeypatch, case_id, f"contract-{case_id}")
    reply = DiscoveryResponse.model_validate(data)
    assert reply.status.value in {"ok", "no_match", "needs_info"}
    assert reply.request_id == f"contract-{case_id}"
    assert reply.message.strip()


@pytest.mark.parametrize("case_id", list(CASES))
def test_an_ok_reply_has_one_to_three_recommendations_backed_by_the_store(monkeypatch, case_id):
    deps, data, _ = post(monkeypatch, case_id, f"contract-{case_id}")
    reply = DiscoveryResponse.model_validate(data)
    if reply.status.value != "ok":
        assert reply.recommendations == []
        return
    assert 1 <= len(reply.recommendations) <= 3
    for rec in reply.recommendations:
        opportunity = deps.repository.get(rec.opportunity_id)
        assert opportunity is not None, f"{rec.opportunity_id} is not an opportunity in your store"
        assert rec.source_ids and set(rec.source_ids) <= set(opportunity.source_ids)


def test_a_request_without_an_id_gets_one_back(monkeypatch):
    _, data, _ = post(monkeypatch, "DEV-01")
    assert str(data["request_id"]).strip()


def test_the_application_reports_readiness_as_a_plain_bool(monkeypatch):
    assert isinstance(application_is_ready(build_deps(monkeypatch)), bool)
