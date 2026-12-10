"""Check for tools.py: the actions your code or an agent may take.

Run:  python -m pytest checks/test_tools.py

The opportunities are built in the test and handed over through a small fake
repository (only `all()` and `get()`), so the check depends on your rules and
your ranking but not on your store.
"""
import json
from datetime import date, datetime

import pytest

from app.infrastructure.errors import ToolExecutionError
from app.models import Availability, Candidate, ConstraintResult, SearchFilters
from app.schemas import UserProfile
from app.tools import check_deadline, get_opportunity_details, search_opportunities

from helpers import NOW, FakeRepository, make_opportunity

PROFILE = UserProfile(skills=[])
FUTURE = date(2026, 10, 25)
COMMON = dict(opportunity_type="workshop", city="جدة", delivery_mode="in_person", physical_attendance_required=True,
              registration_status="open", deadline_date=FUTURE, start_date=date(2026, 11, 1), end_date=date(2026, 11, 2),
              duration_days=2, required_skills=[], fee_sar=100)


def opp(opportunity_id, title, **changes):
    return make_opportunity(opportunity_id, title=title, **{**COMMON, **changes})


PYTHON = opp("opp-python", "ورشة بايثون للمبتدئين")
WATER = opp("opp-water", "ترشيد المياه في المباني")
CLOSED = opp("opp-closed", "بايثون للمحترفين", registration_status="closed")
LATE = opp("opp-late", "بايثون المتقدم", deadline_date=date(2026, 10, 10))
RIYADH = opp("opp-riyadh", "بايثون في الرياض", city="الرياض")
UNKNOWN_FEE = opp("opp-nofee", "بايثون بدون رسوم معلنة", fee_sar=None)
UNKNOWN_STATUS = opp("opp-nostatus", "بايثون بلا حالة تسجيل", registration_status=None)
REPOSITORY = FakeRepository([PYTHON, WATER, CLOSED, LATE, RIYADH, UNKNOWN_FEE, UNKNOWN_STATUS])


def run(filters, now=NOW, top_k=10):
    return search_opportunities(REPOSITORY, filters, PROFILE, now, top_k)


def by_id(items):
    return {item["opportunity_id"]: item for item in items}


def test_a_search_returns_json_ready_dicts_with_the_documented_keys():
    items = run(SearchFilters(topic="بايثون"))
    assert items
    for item in items:
        assert {"opportunity_id", "title", "source_ids", "availability_state", "availability_reason",
                "constraint_verdict", "unknowns", "score"} <= set(item)
    json.dumps(items)


def test_the_best_match_for_the_topic_comes_first():
    items = run(SearchFilters(topic="ترشيد المياه"))
    assert items[0]["opportunity_id"] == "opp-water"


def test_every_item_names_its_source_ids():
    for item in run(SearchFilters(topic="بايثون")):
        assert item["source_ids"] == REPOSITORY.get(item["opportunity_id"]).source_ids


def test_opportunities_that_cannot_be_registered_for_are_left_out():
    found = by_id(run(SearchFilters(topic="بايثون")))
    assert "opp-closed" not in found, "registration is closed"
    assert "opp-late" not in found, "the deadline has passed"
    assert "opp-python" in found


def test_opportunities_that_fail_a_constraint_are_left_out():
    found = by_id(run(SearchFilters(topic="بايثون", cities=["جدة"])))
    assert "opp-riyadh" not in found
    assert "opp-python" in found


def test_unknown_constraints_are_kept_and_say_so():
    found = by_id(run(SearchFilters(topic="بايثون", max_budget_sar=200)))
    item = found["opp-nofee"]
    assert item["constraint_verdict"] == "unknown"
    assert "fee_sar" in item["unknowns"]
    assert found["opp-python"]["constraint_verdict"] == "fits"


def test_unknown_availability_is_kept_and_says_so():
    item = by_id(run(SearchFilters(topic="بايثون")))["opp-nostatus"]
    assert item["availability_state"] == "unknown"
    assert item["availability_reason"].strip()


def test_the_given_now_decides_what_has_passed():
    earlier = datetime.fromisoformat("2026-10-05T10:00:00+03:00")
    assert "opp-late" in by_id(run(SearchFilters(topic="بايثون"), now=earlier))
    assert "opp-late" not in by_id(run(SearchFilters(topic="بايثون"), now=NOW))


def test_top_k_limits_the_results():
    assert len(run(SearchFilters(topic="بايثون"), top_k=2)) <= 2


def candidate(opportunity) -> Candidate:
    return Candidate(opportunity, Availability("open", "test"), ConstraintResult("fits"))


def test_details_return_each_settled_fact_with_its_quote_and_source():
    details = get_opportunity_details("opp-python", [candidate(PYTHON), candidate(WATER)])
    assert details["opportunity_id"] == "opp-python"
    assert details["source_ids"] == PYTHON.source_ids
    fee = details["facts"]["fee_sar"]
    assert fee["value"] == 100
    assert fee["source_id"] in PYTHON.source_ids
    announcement = next(a for a in PYTHON.announcements if a.source_id == fee["source_id"])
    assert fee["quote"] in announcement.content
    json.dumps(details)


def test_details_write_dates_as_text_and_leave_out_facts_the_data_does_not_state():
    details = get_opportunity_details("opp-nofee", [candidate(UNKNOWN_FEE)])
    assert "fee_sar" not in details["facts"], "an unknown fee must not appear as 0"
    assert details["facts"]["start_date"]["value"] == "2026-11-01"


def test_details_refuse_an_opportunity_that_is_not_among_the_candidates():
    with pytest.raises(ToolExecutionError):
        get_opportunity_details("opp-water", [candidate(PYTHON)])
    with pytest.raises(ToolExecutionError):
        get_opportunity_details("opp-invented", [candidate(PYTHON)])


def test_check_deadline_reports_state_reason_and_sources_for_an_open_one():
    result = check_deadline(REPOSITORY, "opp-python", NOW)
    assert result["opportunity_id"] == "opp-python"
    assert result["state"] == "open" and result["can_register"] is True
    assert result["reason"].strip()
    assert result["source_ids"] == PYTHON.source_ids
    json.dumps(result)


def test_check_deadline_says_a_passed_deadline_cannot_register():
    result = check_deadline(REPOSITORY, "opp-late", NOW)
    assert result["state"] == "deadline_passed" and result["can_register"] is False


def test_check_deadline_says_unknown_when_nothing_is_stated():
    result = check_deadline(REPOSITORY, "opp-nostatus", NOW)
    assert result["state"] == "unknown" and result["can_register"] is None


def test_check_deadline_with_an_unknown_id_raises_a_tool_error():
    with pytest.raises(ToolExecutionError):
        check_deadline(REPOSITORY, "opp-invented", NOW)
