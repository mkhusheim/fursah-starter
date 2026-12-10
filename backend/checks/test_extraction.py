"""Check for data/extraction.py: raw announcement -> facts, each with its quote.

Run:  python -m pytest checks/test_extraction.py

The labelled sample is data/samples/labelled_announcements.jsonl. Each row names
the facts the text states (value and quote), the facts it leaves unstated, and
sometimes a skill the text says is not required. Only the labelled facts are
compared; anything else you extract is fine as long as its quote is in the text.
"""
from datetime import date, datetime

import pytest

from app.data.extraction import extract_announcement
from app.models import UNPARSED_DATE, RawAnnouncement

from helpers import load_jsonl, norm, python_value, raw_announcement, raw_rows

ROWS = load_jsonl("labelled_announcements.jsonl")
IDS = [row["source_id"] for row in ROWS]
TEXT_KEYS = {"title", "city", "organizer"}


def extract(row):
    return extract_announcement(raw_announcement(row["source_id"]))


def same_value(key, expected, actual) -> bool:
    if key in TEXT_KEYS:
        return norm(expected) == norm(actual)
    if key == "required_skills":
        return sorted(norm(s) for s in expected) == sorted(norm(s) for s in actual or [])
    if key.endswith("_date") and isinstance(actual, datetime):
        actual = actual.date()
    if isinstance(expected, bool) or isinstance(actual, bool):
        return expected is actual
    return expected == actual


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_stated_facts_are_extracted_with_the_right_value(row):
    announcement = extract(row)
    wrong = []
    for key, labelled in row["facts"].items():
        expected = python_value(key, labelled["value"])
        if key not in announcement.facts:
            wrong.append(f"{key}: expected {expected!r}, but the fact is missing")
        elif not same_value(key, expected, announcement.facts[key].value):
            wrong.append(f"{key}: expected {expected!r}, got {announcement.facts[key].value!r}")
    assert not wrong, f"{row['source_id']} ({row['note']})\n  " + "\n  ".join(wrong)


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_unstated_facts_are_left_out_not_guessed(row):
    announcement = extract(row)
    guessed = [f"{key}={announcement.facts[key].value!r}" for key in row["absent"] if key in announcement.facts]
    assert not guessed, (
        f"{row['source_id']} ({row['note']})\n  The text does not state these, so the key must be absent: "
        + ", ".join(guessed)
    )


@pytest.mark.parametrize("row", [r for r in ROWS if "not_required_skills" in r],
                         ids=lambda r: r["source_id"])
def test_a_skill_the_text_calls_optional_is_not_a_required_skill(row):
    announcement = extract(row)
    required = {norm(s) for s in announcement.value("required_skills") or []}
    wrong = [s for s in row["not_required_skills"] if norm(s) in required]
    assert not wrong, f"{row['source_id']}: the text says {wrong} is not required, but it is in required_skills"


@pytest.mark.parametrize("row", [r for r in ROWS if "stated" in r], ids=lambda r: r["source_id"])
def test_requirements_the_text_states_are_extracted(row):
    announcement = extract(row)
    for key in row["stated"]:
        assert announcement.value(key), f"{row['source_id']}: the text states {key} but none was extracted"


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_every_quote_is_copied_exactly_from_the_text(row):
    announcement = extract(row)
    content = raw_rows()[row["source_id"]]["content"]
    assert announcement.content == content, "the announcement must keep the original text unchanged"
    bad = [f"{key}: {fact.quote!r}" for key, fact in announcement.facts.items()
           if not isinstance(fact.quote, str) or not fact.quote or fact.quote not in content]
    assert not bad, f"{row['source_id']}: these quotes are empty or not in the text\n  " + "\n  ".join(bad)


@pytest.mark.parametrize("row", ROWS[:5], ids=IDS[:5])
def test_the_announcement_identity_comes_from_the_row(row):
    raw = raw_announcement(row["source_id"])
    announcement = extract_announcement(raw)
    assert announcement.source_id == raw.source_id
    assert announcement.published_at == datetime.fromisoformat(raw.published_at)
    assert announcement.published_at.utcoffset() is not None


def test_a_free_activity_has_a_fee_of_zero_with_a_quote():
    announcement = extract_announcement(raw_announcement("SRC-0755"))
    assert announcement.facts["fee_sar"].value == 0
    assert "مجان" in announcement.facts["fee_sar"].quote


def test_a_fee_that_is_not_stated_is_unknown_not_free():
    for source_id in ("SRC-0705", "SRC-0913", "SRC-0080"):
        assert "fee_sar" not in extract_announcement(raw_announcement(source_id)).facts, source_id


def test_a_date_with_no_time_gives_no_deadline_instant():
    announcement = extract_announcement(raw_announcement("SRC-0755"))
    assert announcement.value("deadline_date") == date(2026, 10, 23)
    assert "deadline_instant" not in announcement.facts


def _edited(source_id: str, old: str, new: str) -> RawAnnouncement:
    raw = raw_announcement(source_id)
    assert old in raw.content
    return RawAnnouncement(raw.source_id, raw.source_type, raw.source_name, raw.published_at, raw.content.replace(old, new))


def test_a_deadline_with_a_time_is_an_aware_datetime_in_riyadh_time():
    raw = _edited("SRC-0755", "آخر يوم للتقديم 23 أكتوبر 2026", "آخر يوم للتقديم 23 أكتوبر 2026 الساعة 17:00 بتوقيت الرياض")
    announcement = extract_announcement(raw)
    instant = announcement.value("deadline_instant")
    assert instant == datetime.fromisoformat("2026-10-23T17:00:00+03:00")
    assert announcement.value("deadline_date") == date(2026, 10, 23)
    assert announcement.facts["deadline_instant"].quote in raw.content


def test_a_date_that_cannot_be_read_is_not_guessed_and_is_flagged():
    raw = _edited("SRC-0755", "آخر يوم للتقديم 23 أكتوبر 2026", "آخر يوم للتقديم 31 فبراير 2026")
    announcement = extract_announcement(raw)
    assert "deadline_date" not in announcement.facts, "an impossible date must not become a deadline"
    assert UNPARSED_DATE in announcement.warnings
