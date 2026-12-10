"""Check for understanding/request_reading.py: the model reads the Arabic request.

Run:  python -m pytest checks/test_request_reading.py

The model here is a fake with canned answers (see helpers.IntentModel), so the
check needs no key and no network. The fake answers the schema YOUR code sends.
It recognizes your schema's property names by these words: topic, type, city,
mode, budget, duration, from, to. For example: `topic`, `opportunity_types`,
`cities`, `delivery_modes`, `max_budget_sar`, `max_duration_days`,
`available_from`, `available_to`.
"""
import json
from datetime import date

import pytest

from app.infrastructure.errors import InvalidModelOutputError
from app.models import SearchFilters
from app.schemas import SearchConstraints, UserProfile
from app.understanding.request_reading import read_request

from helpers import DATA, IntentModel, SLOT_WORDS

QUERY = "ورشة بايثون حضورية في جدة"
CATALOG_CITIES = json.loads((DATA / "profile-options.json").read_text(encoding="utf-8"))["CITIES"]
PROFILE = UserProfile(city="الرياض", interests=["بيانات"])
NO_FORM = SearchConstraints()


def read(model, query=QUERY, form=NO_FORM, profile=PROFILE, resolution=None) -> SearchFilters:
    return read_request(query, profile, form, model, resolution)


def python_workshop_in_jeddah(**more) -> IntentModel:
    return IntentModel(topic="بايثون", types=["workshop"], modes=["in_person"], cities=["جدة"], **more)


def test_the_query_is_read_into_filters():
    filters = read(python_workshop_in_jeddah())
    assert isinstance(filters, SearchFilters)
    assert "بايثون" in filters.topic
    assert filters.opportunity_types == ["workshop"]
    assert filters.delivery_modes == ["in_person"]
    assert filters.cities == ["جدة"]
    assert filters.conflicts == []


def test_the_model_is_asked_once_with_the_query_and_a_json_schema():
    model = python_workshop_in_jeddah()
    read(model)
    assert len(model.calls) == 1, "read the request with a single model call"
    messages, schema = model.calls[0]
    assert any(QUERY in m["content"] for m in messages if m["role"] == "user"), "the user's query must be in a user message"
    assert isinstance(schema, dict) and schema.get("properties"), "send a JSON Schema object with properties"


def test_dates_budget_and_duration_in_the_query_become_typed_filters():
    model = python_workshop_in_jeddah(date_from="2026-11-01", date_to="2026-11-30", budget=250, duration=7)
    filters = read(model)
    assert filters.available_from == date(2026, 11, 1), f"no filter for a start date: your schema needs a property with 'from' ({SLOT_WORDS})"
    assert filters.available_to == date(2026, 11, 30)
    assert filters.max_budget_sar == 250
    assert filters.max_duration_days == 7


def test_what_the_query_does_not_mention_stays_empty_and_the_profile_city_is_not_borrowed():
    filters = read(IntentModel(topic="بايثون"), query="أبحث عن بايثون")
    assert filters.cities == [], "the user did not ask for a city"
    assert filters.opportunity_types == [] and filters.delivery_modes == []
    assert filters.max_budget_sar is None and filters.max_duration_days is None
    assert filters.available_from is None and filters.available_to is None


def test_a_form_value_the_query_does_not_contradict_is_kept():
    form = SearchConstraints(location_preference=["الدمام"], opportunity_types=["course"], delivery_modes=["online"],
                             max_budget_sar=100, max_duration_days=14,
                             available_from=date(2026, 11, 1), available_to=date(2026, 12, 1))
    filters = read(IntentModel(topic="بايثون"), query="أبحث عن بايثون", form=form)
    assert filters.cities == ["الدمام"]
    assert filters.opportunity_types == ["course"]
    assert filters.delivery_modes == ["online"]
    assert filters.max_budget_sar == 100 and filters.max_duration_days == 14
    assert (filters.available_from, filters.available_to) == (date(2026, 11, 1), date(2026, 12, 1))
    assert filters.conflicts == []


def test_a_query_and_a_form_that_agree_are_not_a_conflict():
    form = SearchConstraints(location_preference=["جدة"], opportunity_types=["workshop"])
    filters = read(python_workshop_in_jeddah(), form=form)
    assert filters.cities == ["جدة"] and filters.conflicts == []


@pytest.mark.parametrize("field, intent, form", [
    ("cities", dict(cities=["الرياض"]), SearchConstraints(location_preference=["جدة"])),
    ("opportunity_types", dict(types=["workshop"]), SearchConstraints(opportunity_types=["course"])),
    ("delivery_modes", dict(modes=["online"]), SearchConstraints(delivery_modes=["in_person"])),
    ("max_budget_sar", dict(budget=50), SearchConstraints(max_budget_sar=500)),
])
def test_a_query_that_contradicts_the_form_is_reported_as_a_conflict(field, intent, form):
    filters = read(IntentModel(topic="بايثون", **intent), form=form)
    assert field in filters.conflicts, f"the query and the form disagree about {field}; put '{field}' in `conflicts`"


@pytest.mark.parametrize("resolution, winner", [("query", ["الرياض"]), ("profile", ["جدة"])])
def test_after_the_user_chooses_a_side_the_conflict_is_settled(resolution, winner):
    form = SearchConstraints(location_preference=["جدة"])
    filters = read(IntentModel(topic="بايثون", cities=["الرياض"]), form=form, resolution=resolution)
    assert filters.cities == winner
    assert filters.conflicts == []


def test_the_filters_are_described_in_plain_words():
    filters = read(python_workshop_in_jeddah())
    assert filters.readable and all(isinstance(line, str) and line.strip() for line in filters.readable)
    assert any("جدة" in line for line in filters.readable), "the readable list should mention the city asked for"


@pytest.mark.parametrize("corrupt", ["empty", "missing_key", "wrong_type", "unknown_city"])
def test_a_malformed_model_answer_raises_a_typed_error(corrupt):
    model = python_workshop_in_jeddah()
    model.corrupt = corrupt
    with pytest.raises(InvalidModelOutputError):
        read(model)


def test_only_cities_from_the_profile_options_are_accepted():
    assert "جدة" in CATALOG_CITIES
    with pytest.raises(InvalidModelOutputError):
        read(IntentModel(topic="بايثون", cities=["مدينة غير موجودة في القائمة"]))
