"""Check for repository.py: load the store, answer lookups.

Run:  python -m pytest checks/test_repository.py

Depends on another block: most tests need a store, so they build one with your
prepare() in a temporary folder and ask your OpportunityRepository about it.
They stay red until prepare() works. The missing-store test also waits for
prepare(), so that the unfinished repository (whose is_ready() is already False)
does not pass it by accident; it does not use the store prepare() built.
"""
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from app.models import Opportunity
from app.repository import OpportunityRepository
from app.rules.availability import availability
from app.schemas import OpportunityDetailsResponse

from app.clock import RIYADH

from helpers import NOW, prepared_data_dir


def repository() -> OpportunityRepository:
    repo = OpportunityRepository(prepared_data_dir())
    assert repo.is_ready()
    return repo


def iso(value) -> str | None:
    return value.isoformat() if value is not None else None


def test_a_missing_store_is_not_ready_and_never_raises():
    prepared_data_dir()
    empty = Path(tempfile.mkdtemp(prefix="fursah-empty-"))
    assert OpportunityRepository(empty).is_ready() is False


def test_a_prepared_store_is_ready():
    assert repository().is_ready() is True


def test_all_returns_the_opportunities_and_get_finds_each_by_id():
    repo = repository()
    everything = repo.all()
    assert everything and all(isinstance(o, Opportunity) for o in everything)
    sample = everything[len(everything) // 2]
    assert repo.get(sample.opportunity_id).source_ids == sample.source_ids


def test_an_unknown_id_is_none_for_get_and_for_details():
    repo = repository()
    assert repo.get("opp-does-not-exist") is None
    assert repo.get_details("opp-does-not-exist", NOW) is None


def test_skipped_maps_source_ids_to_reasons():
    skipped = repository().skipped()
    assert isinstance(skipped, dict)
    assert all(isinstance(k, str) and isinstance(v, str) for k, v in skipped.items())


def test_a_known_id_returns_details_with_every_source():
    repo = repository()
    opportunity = next((o for o in repo.all() if len(o.source_ids) > 1), repo.all()[0])
    details = repo.get_details(opportunity.opportunity_id, NOW)
    assert isinstance(details, OpportunityDetailsResponse)
    assert details.opportunity_id == opportunity.opportunity_id
    assert sorted(details.source_ids) == sorted(opportunity.source_ids)
    assert details.title == opportunity.value("title")


def test_details_fill_each_field_from_the_settled_facts():
    repo = repository()
    checked = 0
    for opportunity in repo.all()[:200]:
        details = repo.get_details(opportunity.opportunity_id, NOW)
        assert details.location == opportunity.value("city"), opportunity.opportunity_id
        assert details.delivery_mode == opportunity.value("delivery_mode")
        assert details.opportunity_type == opportunity.value("opportunity_type")
        assert details.cost == opportunity.value("fee_sar")
        assert details.start_date == iso(opportunity.value("start_date"))
        assert details.end_date == iso(opportunity.value("end_date"))
        assert details.deadline == iso(opportunity.value("deadline_instant") or opportunity.value("deadline_date"))
        assert details.application_url == opportunity.value("application_url")
        checked += 1
    assert checked


def test_a_fact_the_data_does_not_state_stays_none_in_the_details():
    repo = repository()
    without_fee = next(o for o in repo.all() if o.value("fee_sar") is None)
    without_city = next(o for o in repo.all() if o.value("city") is None)
    assert repo.get_details(without_fee.opportunity_id, NOW).cost is None, "an unknown fee is not 0"
    assert repo.get_details(without_city.opportunity_id, NOW).location is None


def test_the_application_status_comes_from_the_availability_rule():
    repo = repository()
    for opportunity in repo.all()[:200]:
        details = repo.get_details(opportunity.opportunity_id, NOW)
        assert details.application_status == availability(opportunity, NOW).state, opportunity.opportunity_id


def test_details_use_the_now_they_are_given():
    repo = repository()
    for opportunity in repo.all():
        deadline = opportunity.value("deadline_date")
        if deadline is None or opportunity.value("registration_status") != "open":
            continue
        on_the_day = datetime(deadline.year, deadline.month, deadline.day, 9, 0, tzinfo=RIYADH)
        two_days_later = on_the_day + timedelta(days=2)
        if availability(opportunity, on_the_day).state == "open" and availability(opportunity, two_days_later).state == "deadline_passed":
            assert repo.get_details(opportunity.opportunity_id, on_the_day).application_status == "open"
            assert repo.get_details(opportunity.opportunity_id, two_days_later).application_status == "deadline_passed"
            return
    pytest.skip("your store has no opportunity that is open on its deadline day")


def test_conflicting_facts_are_reported_as_data_warnings_in_words():
    repo = repository()
    conflicted = [o for o in repo.all() if o.conflicts]
    if not conflicted:
        pytest.skip("your store has no opportunity with conflicting facts yet")
    details = repo.get_details(conflicted[0].opportunity_id, NOW)
    assert details.data_warnings, "a conflict must show up in data_warnings"
    assert all(isinstance(w, str) and w.strip() for w in details.data_warnings)
    for field in conflicted[0].conflicts:
        assert not any(w.strip() == field for w in details.data_warnings), "say it in words a user understands, not a field name"
