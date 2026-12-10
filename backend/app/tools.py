"""Block: the actions your code or an agent may take.

Every tool returns plain JSON-ready dicts and names the source_ids behind
what it returns, so a later step (or a grader) can check them. An agent sees
only what a tool returns: put the facts it needs, with their quotes, in the
result.

Spec
----
search_opportunities(repository, filters, profile, now, top_k=10) -> list[dict]
    Run the rules and the ranking: availability (rules.availability),
    constraints (rules.constraints), then search.retrieval on filters.topic.
    Leave out what cannot be registered for or fails a constraint; keep
    "unknown" ones and say so. Each item: opportunity_id, title, source_ids,
    availability state and reason, constraint verdict, unknowns, score. Use
    these exact keys: opportunity_id, title, source_ids, availability_state,
    availability_reason, constraint_verdict, unknowns, score.

get_opportunity_details(opportunity_id, candidates) -> dict
    The settled facts of one candidate, each with its quote and source_id.
    An opportunity_id that is not among `candidates` (the ones this request
    found) raises ToolExecutionError: a tool never reaches outside the search.
    Shape: opportunity_id, source_ids and facts, where facts maps a field name
    to {value, quote, source_id}. Dates are written as ISO text. A field the
    data does not state is left out of facts: an unknown fee is not 0.

check_deadline(repository, opportunity_id, now) -> dict
    opportunity_id, state, reason, can_register, source_ids.
    An unknown ID raises ToolExecutionError.

Check: checks/test_tools.py.
"""
from __future__ import annotations

from datetime import date, datetime

from .infrastructure.errors import ToolExecutionError
from .models import Candidate, Opportunity, SearchFilters
from .repository import OpportunityRepository
from .rules.availability import availability
from .rules.constraints import check_constraints
from .schemas import UserProfile
from .search.retrieval import search

REGISTRABLE = {"open", "unknown"}  # any other state means nobody can register


def find_candidates(repository: OpportunityRepository, filters: SearchFilters, profile: UserProfile,
                    now: datetime, top_k: int = 10) -> list[Candidate]:
    """The same work as search_opportunities, but returns the Candidate objects the workflow needs."""
    candidates = []
    for opp in repository.all():
        state = availability(opp, now)
        if state.state not in REGISTRABLE:
            continue  # closed, full, cancelled, past its deadline...: never shown
        constraints = check_constraints(opp, filters, profile)
        if constraints.verdict == "fails":
            continue
        candidates.append(Candidate(opp, state, constraints))
    if filters.topic.strip():
        return search(filters.topic, candidates, top_k)
    # No subject was named (for example "a workshop in Jeddah"): every survivor is equally on topic.
    return sorted(candidates, key=lambda c: c.opportunity.opportunity_id)[:top_k]


def search_opportunities(repository: OpportunityRepository, filters: SearchFilters, profile: UserProfile,
                         now: datetime, top_k: int = 10) -> list[dict]:
    return [
        {
            "opportunity_id": c.opportunity.opportunity_id,
            "title": c.opportunity.value("title"),
            "source_ids": list(c.source_ids),
            "availability_state": c.availability.state,
            "availability_reason": c.availability.reason,
            "constraint_verdict": c.constraints.verdict,
            "unknowns": list(c.constraints.unknowns),
            "missing_profile_fields": list(c.constraints.missing_profile_fields),
            "score": c.score,
        }
        for c in find_candidates(repository, filters, profile, now, top_k)
    ]


def _plain(value):
    """JSON-ready: dates become ISO text."""
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def _source_of(opp: Opportunity, name: str, quote: str) -> str:
    """The announcement a settled fact came from: the newest one that states it with this quote."""
    for announcement in sorted(opp.announcements, key=lambda a: a.published_at, reverse=True):
        fact = announcement.facts.get(name)
        if fact is not None and fact.quote == quote:
            return announcement.source_id
    for announcement in opp.announcements:  # a quote that is only found in the text
        if quote in announcement.content:
            return announcement.source_id
    return opp.source_ids[0]


def get_opportunity_details(opportunity_id: str, candidates: list[Candidate]) -> dict:
    candidate = next((c for c in candidates if c.opportunity.opportunity_id == opportunity_id), None)
    if candidate is None:  # a tool never reaches outside this request's search
        raise ToolExecutionError(f"{opportunity_id} is not one of this request's candidates.")
    opp = candidate.opportunity
    return {
        "opportunity_id": opp.opportunity_id,
        "source_ids": list(opp.source_ids),
        # A fact the data does not state is simply not here: unknown is not 0 and not "".
        "facts": {name: {"value": _plain(f.value), "quote": f.quote, "source_id": _source_of(opp, name, f.quote)}
                  for name, f in sorted(opp.facts.items())},
        # Facts the announcements disagree about have no settled value: the agent must see that.
        "conflicts": {name: _plain(opp.conflict_values.get(name, [])) for name in sorted(opp.conflicts)},
    }


def check_deadline(repository: OpportunityRepository, opportunity_id: str, now: datetime) -> dict:
    opp = repository.get(opportunity_id)
    if opp is None:
        raise ToolExecutionError(f"{opportunity_id} is not an opportunity in the store.")
    state = availability(opp, now)
    return {
        "opportunity_id": opportunity_id,
        "state": state.state,
        "reason": state.reason,
        "can_register": state.can_register,
        "source_ids": list(opp.source_ids),
    }
