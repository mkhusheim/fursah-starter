"""Block: check every recommendation against the evidence before it is shown.

Spec
----
validate_recommendations(recs, candidates) -> list[Recommendation]

Input:  the Recommendations your workflow (or agent) wants to show, and the
        Candidates this request actually found.
Output: the same recommendations, unchanged, when every one is backed by the
        data. Otherwise raise EvidenceValidationError with a log message that
        says which recommendation and why.

Rules:
- opportunity_id must be one of the candidates.
- every source_id must belong to that same candidate's opportunity.
- title, location, delivery_mode and deadline must match the candidate's
  settled facts (None where the data says nothing).
- no opportunity recommended twice; at most 3 recommendations.
- a candidate whose availability is not "open" or "unknown" is never shown;
  an "unknown" one is shown only with eligibility_status "uncertain" and a
  caveat that says what is unknown.

A model can invent an ID, a source or a fact; this is where you catch it.

Check: checks/test_validation.py.
"""
from __future__ import annotations

from .infrastructure.errors import EvidenceValidationError
from .models import Candidate
from .schemas import Recommendation

MAX_RECOMMENDATIONS = 3


def _deadline_text(candidate: Candidate) -> str | None:
    """The deadline as ISO text: a time of day if the data has one, else the date, else None."""
    opp = candidate.opportunity
    deadline = opp.value("deadline_instant") or opp.value("deadline_date")
    return deadline.isoformat() if deadline else None


def validate_recommendations(recs: list[Recommendation], candidates: list[Candidate]) -> list[Recommendation]:
    """Return `recs` unchanged if the data backs every one; otherwise raise and say which and why."""
    if len(recs) > MAX_RECOMMENDATIONS:
        raise EvidenceValidationError(f"{len(recs)} recommendations; at most {MAX_RECOMMENDATIONS} are allowed.")

    by_id = {c.opportunity.opportunity_id: c for c in candidates}
    seen: set[str] = set()
    for rec in recs:
        who = rec.opportunity_id

        def reject(why: str) -> None:
            raise EvidenceValidationError(f"{who}: {why}")

        candidate = by_id.get(who)
        if candidate is None:
            reject("this opportunity is not among the candidates found for this request.")
        if who in seen:
            reject("it is recommended more than once.")
        seen.add(who)

        foreign = [sid for sid in rec.source_ids if sid not in candidate.opportunity.source_ids]
        if foreign:
            reject(f"source_ids {foreign} do not belong to this opportunity.")

        opp = candidate.opportunity
        expected = {"title": opp.value("title"), "location": opp.value("city"),
                    "delivery_mode": opp.value("delivery_mode"), "deadline": _deadline_text(candidate)}
        for field, truth in expected.items():
            if getattr(rec, field) != truth:
                reject(f"{field} is {getattr(rec, field)!r} but the data says {truth!r}.")

        state = candidate.availability.state
        if state not in ("open", "unknown"):
            reject(f"registration is not possible (availability is {state!r}); it must never be shown.")
        if state == "unknown" and (rec.eligibility_status.value != "uncertain" or not any(c.strip() for c in rec.caveats)):
            reject("availability is unknown, so it must be shown as 'uncertain' with a caveat saying what is unknown.")
    return recs
