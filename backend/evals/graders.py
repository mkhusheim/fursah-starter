"""Day 4 · 2.3: code graders, one per component from your 2.1 audit.

Every grader has the same signature:

    grader(case, response, spans) -> Grade | None

case      one line of dev_cases.jsonl. Its "expected" block holds:
            status                 "ok" or "no_match"
            acceptable_source_ids  recommending ANY source of these opportunities is correct
            excluded_source_ids    {source_id: reason}: recommending these is wrong, even
                                   next to an acceptable source in the same recommendation
            uncertain_source_ids   {source_id: reason}: availability unknown; a recommendation
                                   made only of these is not graded (always empty in no_match cases)
response  the DiscoveryResponse your workflow.discover() returned
spans     {span name: attributes} for this case's trace; the last span wins when a name
          repeats. spans.all(name) returns every span with that name, in order.

Return None when the case has nothing to check for this metric (e.g. no acceptable IDs).
Put the expected and the actual value in `reason`: it is printed under every failing case.
"""
from __future__ import annotations

import json
from dataclasses import dataclass


@dataclass
class Grade:
    metric: str
    score: float  # 0..1
    reason: str = ""  # "expected X, got Y"


def tool_inputs(spans, tool_name: str) -> list[dict]:
    """Arguments of every call to `tool_name`, for any framework that records tool spans.

    LangChain, LangGraph and PydanticAI all record `tool.name` and the arguments as JSON in
    `input.value`. Without a framework, record them yourself on a custom span with the same keys.
    Exception: LangChain records a tool with ONE argument as the bare value, not JSON; that
    call comes back as {"raw": value}. Print tool_inputs(...) once to see what yours returns.
    """
    calls = []
    for attributes in spans.all_spans():
        if attributes.get("tool.name") == tool_name:
            value = attributes.get("input.value") or "{}"
            try:
                parsed = json.loads(value)
            except json.JSONDecodeError:
                parsed = None
            calls.append(parsed if isinstance(parsed, dict) else {"raw": value})
    return calls


# --- Given: is the outcome right? ---------------------------------------------------

def grade_status(case, response, spans):
    expected = case["expected"]["status"]
    got = response.status.value
    return Grade("e2e.status", float(got == expected), f"expected {expected!r}, got {got!r}")


# --- Given: are the recommended sources the labelled ones? ---


def grade_sources(case, response, spans):
    if response.status.value != "ok":
        return None
    expected = case["expected"]
    accepted = set(expected["acceptable_source_ids"])
    excluded = set(expected["excluded_source_ids"])
    uncertain = set(expected["uncertain_source_ids"])
    seen_accepted = False
    problems = []
    for rec in response.recommendations:
        ids = set(rec.source_ids)
        unrecognized = ids - accepted - excluded - uncertain
        if ids & excluded:
            problems.append("excluded: " + ", ".join(sorted(ids & excluded)))
        if unrecognized:
            problems.append("unrecognized: " + ", ".join(sorted(unrecognized)))
        if ids & accepted and not ids & excluded and not unrecognized:
            seen_accepted = True
    if accepted and not seen_accepted:
        problems.append("no labeled acceptable source returned")
    return Grade("e2e.source_evidence", float(not problems), "; ".join(problems))



# --- Your graders: add one per component of YOUR design (Day 4), then list it above. ---


# --- Mine (Day 4 · 2.3): one grader per component of my design -------------------------------------
# My design has no agent: read_request (model) -> find_candidates (rules + ranking) -> selection -> validation.
# Each grader reads the span that component recorded in workflow.py, and returns None when it does not apply.

def grade_reading(case, response, spans):
    """read_request: the topic is only the subject. It must not repeat the city or the fee the form already gave."""
    span = spans.get("read_request")
    constraints = case.get("constraints") or {}
    if span is None or not span.get("topic"):
        return Grade("reading.topic", 0.0, "expected a topic, got none") if span is not None else None
    leaked = [c for c in constraints.get("location_preference") or [] if c in span["topic"]]
    if "ريال" in span["topic"]:
        leaked.append("ريال")
    return Grade("reading.topic", float(not leaked), f"expected a topic without {leaked}, got {span['topic']!r}")


def grade_recall(case, response, spans):
    """find_candidates: an acceptable source must survive the rules and the ranking."""
    acceptable = set(case["expected"]["acceptable_source_ids"])
    span = spans.get("tool.search_opportunities")
    if not acceptable or span is None:
        return None
    found = set(span.get("candidate_source_ids") or [])
    return Grade("retrieval.recall", float(bool(found & acceptable)),
                 f"expected one of {sorted(acceptable)} among the candidates, got {sorted(found)[:6]}")


def grade_selection(case, response, spans):
    """selection: nothing labelled 'excluded' may be among the sources my design chose to show."""
    span = spans.get("selection.choose")
    excluded = case["expected"]["excluded_source_ids"]
    if span is None or not excluded:
        return None
    wrong = {sid: excluded[sid] for sid in span.get("chosen_source_ids") or [] if sid in excluded}
    return Grade("selection.excluded", float(not wrong), f"expected none of the excluded sources, got {wrong}")


def grade_uncertain(case, response, spans):
    """answer: a recommendation built from uncertain sources must say 'uncertain' and give a caveat."""
    uncertain = set(case["expected"]["uncertain_source_ids"])
    shown = [r for r in response.recommendations if set(r.source_ids) & uncertain]
    if not shown:
        return None
    bad = [r.opportunity_id for r in shown if r.eligibility_status.value != "uncertain" or not r.caveats]
    return Grade("answer.uncertainty", float(not bad), f"expected 'uncertain' with a caveat, got a problem in {bad}")


def grade_validation(case, response, spans):
    """validation: it ran on every recommendation that was returned."""
    span = spans.get("validation")
    if response.status.value != "ok" or span is None:
        return None
    return Grade("validation.coverage", float(span.get("accepted") == len(response.recommendations)),
                 f"expected {len(response.recommendations)} validated, got {span.get('accepted')}")


GRADERS = [grade_status, grade_sources, grade_reading, grade_recall, grade_selection, grade_uncertain, grade_validation]
