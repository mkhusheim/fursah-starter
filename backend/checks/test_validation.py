"""Check for validation.py: reject what the data does not support.

Run:  python -m pytest checks/test_validation.py

Recommendations and candidates are built in the test. A recommendation matches
its candidate when its title, location (the city), delivery_mode and deadline
(an ISO date or date-time, text) are exactly the candidate's settled facts, and
None where the data says nothing.
"""
from datetime import date

import pytest

from app.infrastructure.errors import EvidenceValidationError
from app.models import Availability, Candidate, ConstraintResult
from app.schemas import Recommendation
from app.validation import validate_recommendations

from helpers import make_opportunity


def candidate(opportunity_id="opp-a", state="open", **changes) -> Candidate:
    facts = dict(title=f"فرصة {opportunity_id}", city="جدة", delivery_mode="in_person", deadline_date=date(2026, 10, 25))
    facts.update(changes)
    opportunity = make_opportunity(opportunity_id, **facts)
    return Candidate(opportunity, Availability(state, "test"), ConstraintResult("fits"))


def rec(c: Candidate, **changes) -> Recommendation:
    o = c.opportunity
    deadline = o.value("deadline_instant") or o.value("deadline_date")
    values = dict(opportunity_id=o.opportunity_id, title=o.value("title"), location=o.value("city"),
                  delivery_mode=o.value("delivery_mode"), deadline=deadline.isoformat() if deadline else None,
                  eligibility_status="confirmed", reason="يطابق طلبك.", source_ids=list(o.source_ids))
    values.update(changes)
    return Recommendation(**values)


A, B, C, D = candidate("opp-a"), candidate("opp-b"), candidate("opp-c"), candidate("opp-d")
ALL = [A, B, C, D]


def rejected(recs, candidates=ALL) -> str:
    with pytest.raises(EvidenceValidationError) as caught:
        validate_recommendations(recs, candidates)
    return str(caught.value)


def test_recommendations_backed_by_the_data_are_returned_unchanged():
    recs = [rec(A), rec(B)]
    assert validate_recommendations(recs, ALL) == recs


def test_three_recommendations_are_allowed():
    recs = [rec(A), rec(B), rec(C)]
    assert validate_recommendations(recs, ALL) == recs


def test_an_invented_opportunity_id_is_rejected_and_named():
    assert "opp-invented" in rejected([rec(A, opportunity_id="opp-invented")])


def test_a_source_id_that_belongs_to_another_candidate_is_rejected():
    rejected([rec(A, source_ids=list(B.opportunity.source_ids))])


def test_an_invented_source_id_is_rejected():
    rejected([rec(A, source_ids=["SRC-9999"])])


def test_one_good_and_one_invented_source_is_still_rejected():
    rejected([rec(A, source_ids=[*A.opportunity.source_ids, "SRC-9999"])])


@pytest.mark.parametrize("field, wrong", [
    ("title", "عنوان لا يطابق"), ("location", "الرياض"), ("delivery_mode", "online"), ("deadline", "2026-12-31"),
])
def test_a_title_location_mode_or_deadline_that_differs_from_the_data_is_rejected(field, wrong):
    rejected([rec(A, **{field: wrong})])


def test_a_fact_the_data_does_not_state_must_be_none():
    silent = candidate("opp-silent", city=None, deadline_date=None)
    assert validate_recommendations([rec(silent)], [silent]) == [rec(silent)]
    rejected([rec(silent, location="جدة")], [silent])
    rejected([rec(silent, deadline="2026-10-25")], [silent])


def test_leaving_out_a_fact_the_data_states_does_not_match_it():
    rejected([rec(A, location=None)])


def test_a_date_time_deadline_is_compared_as_its_iso_text():
    from datetime import datetime
    from app.clock import RIYADH

    timed = candidate("opp-timed", deadline_date=date(2026, 10, 25),
                      deadline_instant=datetime(2026, 10, 25, 17, 0, tzinfo=RIYADH))
    assert validate_recommendations([rec(timed)], [timed]) == [rec(timed)]


def test_the_same_opportunity_twice_is_rejected():
    rejected([rec(A), rec(A)])


def test_more_than_three_recommendations_are_rejected():
    rejected([rec(A), rec(B), rec(C), rec(D)])


@pytest.mark.parametrize("state", ["closed", "cancelled", "full", "deadline_passed", "ended", "started", "not_open_yet", "paused"])
def test_a_candidate_that_cannot_be_registered_for_is_never_shown(state):
    closed = candidate("opp-x", state=state)
    rejected([rec(closed)], [closed])


def test_an_unknown_availability_must_be_shown_as_uncertain_with_a_caveat():
    unknown = candidate("opp-u", state="unknown")
    caveat = "لم يُذكر في الإعلان هل التسجيل مفتوح."
    ok = rec(unknown, eligibility_status="uncertain", caveats=[caveat])
    assert validate_recommendations([ok], [unknown]) == [ok]
    rejected([rec(unknown, eligibility_status="confirmed", caveats=[caveat])], [unknown])
    rejected([rec(unknown, eligibility_status="uncertain", caveats=[])], [unknown])


def test_the_rejection_message_says_which_recommendation_and_why():
    message = rejected([rec(A), rec(B, title="عنوان لا يطابق")])
    assert "opp-b" in message and "title" in message.lower()


def test_validation_does_not_change_the_list_it_is_given():
    recs = [rec(A), rec(B)]
    snapshot = list(recs)
    validate_recommendations(recs, ALL)
    assert recs == snapshot
