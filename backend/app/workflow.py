"""The design layer: turn a request into a reply, your way.

Call the blocks in any order, directly in code or through one or several
agents that use the tools. Write your choice in backend/DESIGN.md.

Spec
----
async discover(request, deps) -> DiscoveryResponse
    request: DiscoveryRequest (schemas.py): query, profile, constraints,
             request_id, constraint_resolution.
    deps:    AppDependencies: settings, repository, tracer, now (the fixed
             today), extras (yours).
    Reply with exactly one status (schemas.DiscoveryResponse enforces it):
    - ok:         1 to 3 recommendations, each validated (validation.py).
    - no_match:   nothing fits; say why in `message`.
    - needs_info: the query and the form conflict, or a required profile field
                  is missing; list them in `missing_fields`, set
                  constraint_conflict when it is a conflict.
    - error:      raise an error from infrastructure/errors.py instead; the
                  server builds the reply.
    Echo request.request_id. Finish within settings.workflow_timeout_seconds
    (raise WorkflowTimeoutError otherwise). Use deps.now for "today".

application_is_ready(deps) -> bool
    True when your design can answer: for example, the model key is set and
    the repository is ready. The server's /ready check calls it.

Check: the 24 cases in evals/ (python -m evals.run_eval) and
checks/test_workflow_contract.py.
"""
from __future__ import annotations

import asyncio
import json
import time

from .infrastructure.dependencies import AppDependencies
from .infrastructure.observability import start_span
from .infrastructure.errors import ModelKeyRejectedError, WorkflowTimeoutError
from .llm.client import ModelClient
from .clock import riyadh_date
from .models import UNPARSED_DATE, Candidate, SearchFilters
from .repository import OpportunityRepository, evidence_version
from .schemas import DiscoveryRequest, DiscoveryResponse, DiscoveryStatus, Recommendation, UserProfile
from .tools import find_candidates
from .understanding.request_reading import read_request
from .validation import MAX_RECOMMENDATIONS, validate_recommendations

# The design: NO agent. Plain code calls the blocks in a fixed order, and the model is used for one job only:
# reading the Arabic request (read_request). Everything that has a right answer (dates, fees, cities, who can
# still register) is code, and every sentence of the reply is built from settled facts that carry sources.
#
#   read_request (model) -> conflict? -> needs_info
#                         -> find_candidates (availability, constraints, topic ranking)
#                         -> keep the clearly relevant ones, best first -> build recommendations
#                         -> validate_recommendations -> ok / no_match

# The form fields a conflict can be about, written as the paths the frontend knows how to label.
FIELD_PATH = {
    "cities": "constraints.location_preference",
    "opportunity_types": "constraints.opportunity_types",
    "delivery_modes": "constraints.delivery_modes",
    "max_budget_sar": "constraints.max_budget_sar",
    "max_duration_days": "constraints.max_duration_days",
    "available_from": "constraints.available_from",
    "available_to": "constraints.available_to",
}
UNKNOWN_TEXT = {
    "fee_sar": "الرسوم غير مذكورة في الإعلان.",
    "city": "المدينة غير مذكورة في الإعلان.",
    "start_date": "موعد البداية غير مذكور في الإعلان.",
    "end_date": "موعد النهاية غير مذكور في الإعلان.",
    "duration_days": "المدة غير مذكورة في الإعلان.",
    "opportunity_type": "نوع الفرصة غير مذكور في الإعلان.",
    "delivery_mode": "طريقة الحضور غير مذكورة في الإعلان.",
    "physical_attendance_required": "تتعارض معلومات الحضور في الإعلان.",
}
RELEVANCE_WINDOW = 15  # keep only candidates within this many points of the best topic match
MIN_RELEVANCE = 50


def application_is_ready(deps: AppDependencies) -> bool:
    """True when the store loads and the model key and name are set. Fast, and never calls the model."""
    try:
        return bool(deps.repository.is_ready() and deps.settings.openrouter_api_key and deps.settings.model)
    except Exception:
        return False


async def discover(request: DiscoveryRequest, deps: AppDependencies) -> DiscoveryResponse:
    try:
        return await asyncio.wait_for(_discover(request, deps), timeout=deps.settings.workflow_timeout_seconds)
    except asyncio.TimeoutError as exc:
        raise WorkflowTimeoutError("The search ran past its time limit.") from exc


def _model_client(deps: AppDependencies) -> ModelClient:
    if not deps.settings.openrouter_api_key:
        raise ModelKeyRejectedError("No model API key is configured.")
    if "llm" not in deps.extras:
        deps.extras["llm"] = ModelClient(deps.settings.openrouter_api_key, deps.settings.model,
                                         deps.settings.model_timeout_seconds)
    return deps.extras["llm"]


async def _discover(request: DiscoveryRequest, deps: AppDependencies) -> DiscoveryResponse:
    rid = request.request_id
    step = _Stepper(deps, rid)

    # 1. The model reads the Arabic request. It runs in a thread so the server stays responsive meanwhile.
    with start_span("read_request") as span:
        filters = await asyncio.to_thread(read_request, request.query, request.profile, request.constraints,
                                          _model_client(deps), request.constraint_resolution, deps.now)
        span.set_attribute("topic", filters.topic)
        span.set_attribute("cities", filters.cities)
        span.set_attribute("opportunity_types", filters.opportunity_types)
        span.set_attribute("delivery_modes", filters.delivery_modes)
        span.set_attribute("conflicts", filters.conflicts)
        for name in ("max_budget_sar", "max_duration_days"):
            if getattr(filters, name) is not None:
                span.set_attribute(name, getattr(filters, name))
        for name in ("available_from", "available_to"):
            if getattr(filters, name) is not None:
                span.set_attribute(name, getattr(filters, name).isoformat())
    step("read_request", f"topic={filters.topic!r} conflicts={filters.conflicts}")

    # 2. The query and the form contradict each other: only the user can settle that.
    if filters.conflicts:
        return DiscoveryResponse(
            request_id=rid, status=DiscoveryStatus.NEEDS_INFO,
            message="طلبك يختلف عن الخيارات التي حددتها في النموذج. أيّهما تريد اعتماده؟",
            missing_fields=[FIELD_PATH.get(f, f) for f in filters.conflicts],
            missing_explanations=[f"قيمة «{f}» في نص الطلب تختلف عن النموذج." for f in filters.conflicts],
            constraint_conflict=True, interpreted_filters=filters.readable)

    # 3. Rules and ranking (plain code). Recorded as a tool call: what went in, which sources came out.
    with start_span("tool.search_opportunities", **{
            "openinference.span.kind": "TOOL", "tool.name": "search_opportunities",
            "input.value": json.dumps({"topic": filters.topic, "cities": filters.cities,
                                       "max_budget_sar": filters.max_budget_sar}, ensure_ascii=False)}) as span:
        found = find_candidates(deps.repository, filters, request.profile, deps.now, top_k=10)
        span.set_attribute("candidate_count", len(found))
        span.set_attribute("candidate_source_ids", [sid for c in found for sid in c.source_ids])
    step("find_candidates", f"{len(found)} found", [c.opportunity.opportunity_id for c in found])

    with start_span("selection.choose") as span:
        chosen = _choose(found, filters, deps.now)
        span.set_attribute("chosen_source_ids", [sid for c in chosen for sid in c.source_ids])
        span.set_attribute("dropped_by_selection", len(found) - len(chosen))

    if not chosen:
        return DiscoveryResponse(request_id=rid, status=DiscoveryStatus.NO_MATCH,
                                 message="لم نجد فرصة تدعم الأدلة مطابقتها لطلبك.",
                                 interpreted_filters=filters.readable)

    # 4. Every recommendation is checked against the data before it leaves.
    recommendations = [_recommend(c, filters, request.profile, deps.now) for c in chosen]
    with start_span("validation") as span:
        validate_recommendations(recommendations, found)
        span.set_attribute("accepted", len(recommendations))
    step("validate_recommendations", f"{len(recommendations)} accepted", [r.opportunity_id for r in recommendations])
    return DiscoveryResponse(request_id=rid, status=DiscoveryStatus.OK,
                             message=f"وجدنا {len(recommendations)} من الفرص المناسبة لطلبك.",
                             recommendations=recommendations, interpreted_filters=filters.readable)


class _Stepper:
    """One trace line per step, with how long the step took since the previous one."""

    def __init__(self, deps: AppDependencies, request_id: str) -> None:
        self.deps, self.request_id, self.last = deps, request_id, time.perf_counter()

    def __call__(self, name: str, outcome: str, evidence_ids: list[str] | None = None) -> None:
        now = time.perf_counter()
        self.deps.tracer.emit(request_id=self.request_id, step=name, component="workflow", outcome=outcome,
                              elapsed_ms=(now - self.last) * 1000, evidence_ids=evidence_ids)
        self.last = now


def _choose(found: list[Candidate], filters: SearchFilters, now) -> list[Candidate]:
    """The clearly relevant candidates, those that can surely be registered for first, at most three."""
    if filters.max_budget_sar is not None:
        # An unknown fee is not a match for a fee limit. (A fee the announcements DISAGREE about stays: it is
        # shown as uncertain, with the conflict explained.)
        found = [c for c in found if not ("fee_sar" in c.constraints.unknowns and "fee_sar" not in c.opportunity.conflicts)]
    if filters.topic.strip() and found:
        best = max(c.score for c in found)
        found = [c for c in found if c.score >= max(MIN_RELEVANCE, best - RELEVANCE_WINDOW)]

    def order(c: Candidate):
        unknowns = [u for u in c.constraints.unknowns if u != "required_skills"]
        doubtful = c.availability.state != "open" or bool(_open_doubts(c, now))
        return (doubtful, len(unknowns), -c.score, c.opportunity.opportunity_id)

    return sorted(found, key=order)[:MAX_RECOMMENDATIONS]


def _iso(value) -> str | None:
    return value.isoformat() if value is not None else None


def _open_doubts(c: Candidate, now) -> list[str]:
    """Reasons the state is "open" but not established. Only for an open candidate."""
    opp = c.opportunity
    if c.availability.state != "open":
        return []
    doubts = []
    if opp.value("deadline_instant") is None and opp.value("deadline_date") == riyadh_date(now):
        doubts.append("آخر موعد للتقديم هو اليوم ولم يُذكر وقت انتهائه، فقد يكون انتهى.")
    status = opp.facts.get("registration_status")
    if (status and "وقت نشر" in status.quote
            and opp.value("deadline_instant") is None and opp.value("deadline_date") is None):
        doubts.append("ذكر الإعلان أن التسجيل كان مفتوحاً وقت نشره فقط، ولم يُذكر آخر موعد للتقديم.")
    return doubts


def _caveats(c: Candidate, profile: UserProfile, now) -> list[str]:
    opp = c.opportunity
    caveats = _open_doubts(c, now)
    if c.availability.state == "unknown":
        if "registration_status" in opp.conflicts:
            caveats.append("تختلف الإعلانات حول حالة التسجيل، فتحقق منها قبل التقديم.")
        elif any(UNPARSED_DATE in a.warnings for a in opp.announcements):
            caveats.append("ورد في الإعلان تاريخ تعذّرت قراءته، فحالة التسجيل غير مؤكدة.")
        else:
            caveats.append("لم يُذكر في الإعلان هل التسجيل مفتوح، فتحقق منه قبل التقديم.")
    caveats += [UNKNOWN_TEXT[u] for u in c.constraints.unknowns if u in UNKNOWN_TEXT]
    skills = opp.value("required_skills")
    if skills and profile.skills is None:
        caveats.append(f"يتطلب معرفة {'، '.join(skills)}، ولم تحدد مهاراتك بعد.")
    for requirement in opp.value("mandatory_requirements") or []:
        caveats.append(requirement.strip() + ".")  # a stated condition that we cannot check against the profile
    caveats += OpportunityRepository._warnings(opp)  # conflicting facts, in words a user can read
    return list(dict.fromkeys(caveats))


def _reason(c: Candidate, filters: SearchFilters) -> str:
    opp = c.opportunity
    parts = ["يطابق موضوع طلبك"]
    if opp.value("city") and filters.cities:
        parts.append(f"ويُقام في {opp.value('city')}")
    fee = opp.value("fee_sar")
    if fee == 0:
        parts.append("والمشاركة مجانية")
    elif fee is not None and filters.max_budget_sar is not None:
        parts.append(f"ورسومه {fee:g} ريال ضمن ميزانيتك")
    deadline = opp.value("deadline_instant") or opp.value("deadline_date")
    if c.availability.state == "open":
        parts.append(f"والتسجيل مفتوح حتى {_iso(deadline)}" if deadline else "والتسجيل مفتوح")
    return " ".join(parts) + "."


def _recommend(c: Candidate, filters: SearchFilters, profile: UserProfile, now) -> Recommendation:
    opp = c.opportunity
    caveats = _caveats(c, profile, now)
    url = opp.value("application_url")
    deadline = opp.value("deadline_instant") or opp.value("deadline_date")
    if c.availability.state == "open":
        action = f"سجّل عبر {url}" if url else None
    else:
        action = f"تحقق من حالة التسجيل عبر {url}" if url else None
    return Recommendation(
        evidence_version=evidence_version(opp),
        opportunity_id=opp.opportunity_id,
        title=opp.value("title"),
        opportunity_type=opp.value("opportunity_type"),
        location=opp.value("city"),
        delivery_mode=opp.value("delivery_mode"),
        deadline=_iso(deadline),
        application_status=c.availability.state,
        # Confirmed only when nothing is unknown, conflicting or left for the user to check.
        eligibility_status="confirmed" if c.availability.state == "open" and not caveats else "uncertain",
        reason=_reason(c, filters),
        caveats=caveats,
        source_ids=list(opp.source_ids),
        relevance_score=min(100.0, max(0.0, c.score)) if filters.topic.strip() else None,
        next_action=action,
    )
