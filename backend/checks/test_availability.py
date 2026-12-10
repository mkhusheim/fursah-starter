"""Check for rules/availability.py, the worked example. It passes as supplied.

Run:  python -m pytest checks/test_availability.py

Each test is one rule from the docstring in app/rules/availability.py. Read the
tests next to the rules: your own checks for the other blocks can look the same.
"""
from datetime import date, datetime, timedelta

import pytest

from app.clock import CLASSROOM_NOW, RIYADH
from app.models import UNPARSED_DATE, Availability
from app.rules.availability import availability

from helpers import make_announcement, make_opportunity

NOW = CLASSROOM_NOW  # 18 October 2026, 12:00 in Riyadh
TODAY, YESTERDAY, TOMORROW = date(2026, 10, 18), date(2026, 10, 17), date(2026, 10, 19)


def state(**kwargs) -> str:
    return availability(make_opportunity(**kwargs), NOW).state


@pytest.mark.parametrize("status", ["closed", "full", "cancelled"])
def test_a_closed_full_or_cancelled_status_is_that_state(status):
    assert state(registration_status=status, deadline_date=TOMORROW) == status


def test_the_status_beats_every_later_rule():
    assert state(registration_status="closed", deadline_date=YESTERDAY, end_date=YESTERDAY) == "closed"


@pytest.mark.parametrize("status", ["closed", "full", "cancelled"])
def test_announcements_that_disagree_about_a_closed_status_make_it_unknown(status):
    opp = make_opportunity(start_date=YESTERDAY, conflicts={"registration_status"},
                           conflict_values={"registration_status": ["open", status]})
    result = availability(opp, NOW)
    assert result.state == "unknown" and result.can_register is None


def test_it_ended_before_today():
    assert state(registration_status="open", end_date=YESTERDAY) == "ended"


def test_it_ends_today_is_not_ended_yet():
    assert state(registration_status="open", end_date=TODAY) == "open"


def test_it_started_before_today_with_no_end_date_is_started():
    assert state(registration_status="open", start_date=YESTERDAY) == "started"


def test_it_started_before_today_but_has_an_end_date_in_the_future_is_open():
    assert state(registration_status="open", start_date=YESTERDAY, end_date=TOMORROW) == "open"


def test_it_starts_today_is_not_started_yet():
    assert state(registration_status="open", start_date=TODAY) == "open"


def test_registration_that_opens_after_today_is_not_open_yet():
    result = availability(make_opportunity(registration_opens_date=TOMORROW, registration_status="open"), NOW)
    assert result.state == "not_open_yet" and result.field == "registration_opens_date"


def test_registration_that_opened_today_is_open():
    assert state(registration_opens_date=TODAY, registration_status="open") == "open"


def test_not_open_yet_without_an_opening_date_stays_not_open_yet():
    assert state(registration_status="not_open_yet") == "not_open_yet"


def test_registration_paused_with_no_reopening_is_paused():
    assert state(registration_status="paused", deadline_date=TOMORROW) == "paused"


def test_a_pause_that_a_later_opening_date_ended_is_not_paused_any_more():
    paused = make_opportunity(registration_status="paused", registration_opens_date=date(2026, 10, 9),
                              published="2026-10-05T10:00:00+03:00", deadline_date=TOMORROW)
    assert availability(paused, NOW).state != "paused"


def test_a_pause_announced_after_the_opening_date_is_still_paused():
    paused = make_opportunity(registration_status="paused", registration_opens_date=date(2026, 10, 9),
                              published="2026-10-12T10:00:00+03:00", deadline_date=TOMORROW)
    assert availability(paused, NOW).state == "paused"


def test_a_date_only_deadline_is_still_open_on_that_day():
    assert state(registration_status="open", deadline_date=TODAY) == "open"


def test_a_date_only_deadline_has_passed_from_the_next_day():
    result = availability(make_opportunity(registration_status="open", deadline_date=YESTERDAY), NOW)
    assert result.state == "deadline_passed" and result.field == "deadline_date"


def test_the_date_only_deadline_is_judged_by_the_riyadh_day():
    just_before_midnight = datetime(2026, 10, 18, 23, 59, tzinfo=RIYADH)
    just_after_midnight = just_before_midnight + timedelta(minutes=2)
    opp = make_opportunity(registration_status="open", deadline_date=TODAY)
    assert availability(opp, just_before_midnight).state == "open"
    assert availability(opp, just_after_midnight).state == "deadline_passed"


def test_a_deadline_with_a_time_passes_at_that_instant():
    deadline = datetime(2026, 10, 18, 12, 0, tzinfo=RIYADH)
    opp = make_opportunity(registration_status="open", deadline_instant=deadline, deadline_date=TODAY)
    assert availability(opp, deadline - timedelta(seconds=1)).state == "open"
    assert availability(opp, deadline).state == "deadline_passed"
    assert availability(opp, deadline + timedelta(seconds=1)).state == "deadline_passed"


def test_a_deadline_with_a_time_beats_the_date_of_the_same_day():
    deadline = datetime(2026, 10, 18, 9, 0, tzinfo=RIYADH)
    opp = make_opportunity(registration_status="open", deadline_instant=deadline, deadline_date=TODAY)
    assert availability(opp, NOW).state == "deadline_passed"


def test_conflicting_deadlines_have_passed_only_when_every_one_has_passed():
    open_one = make_opportunity(registration_status="open", conflicts={"deadline_date"},
                                conflict_values={"deadline_date": [YESTERDAY, TOMORROW]})
    both_passed = make_opportunity(registration_status="open", conflicts={"deadline_date"},
                                   conflict_values={"deadline_date": [date(2026, 10, 10), YESTERDAY]})
    assert availability(open_one, NOW).state == "open"
    assert state(registration_status="open", conflicts={"deadline_date"},
                 conflict_values={"deadline_date": [YESTERDAY, TODAY]}) == "open"
    assert availability(both_passed, NOW).state == "deadline_passed"


def test_conflicting_deadline_times_have_passed_only_when_every_one_has_passed():
    earlier, later = datetime(2026, 10, 18, 9, 0, tzinfo=RIYADH), datetime(2026, 10, 18, 18, 0, tzinfo=RIYADH)
    opp = make_opportunity(registration_status="open", conflicts={"deadline_instant"},
                           conflict_values={"deadline_instant": [earlier, later]})
    assert availability(opp, NOW).state == "open"
    assert availability(opp, later).state == "deadline_passed"


def test_a_passed_deadline_time_and_a_later_conflicting_date_is_still_open():
    passed_time = datetime(2026, 10, 17, 17, 0, tzinfo=RIYADH)
    mixed = make_opportunity(registration_status="open", conflicts={"deadline_instant", "deadline_date"},
                             conflict_values={"deadline_instant": [passed_time], "deadline_date": [TOMORROW]})
    assert availability(mixed, NOW).state == "open"
    all_passed = make_opportunity(registration_status="open", conflicts={"deadline_instant", "deadline_date"},
                                  conflict_values={"deadline_instant": [passed_time], "deadline_date": [YESTERDAY]})
    assert availability(all_passed, NOW).state == "deadline_passed"


def test_two_passed_deadline_times_on_today_have_passed_even_with_the_shared_date_settled():
    t1, t2 = datetime(2026, 10, 18, 11, 0, tzinfo=RIYADH), datetime(2026, 10, 18, 12, 0, tzinfo=RIYADH)
    opp = make_opportunity(registration_status="open", deadline_date=TODAY, conflicts={"deadline_instant"},
                           conflict_values={"deadline_instant": [t1, t2]})
    assert availability(opp, NOW).state == "deadline_passed"


def test_a_date_only_deadline_on_the_same_day_as_a_passed_time_is_the_same_deadline():
    t1 = datetime(2026, 10, 18, 11, 0, tzinfo=RIYADH)
    opp = make_opportunity(registration_status="open", conflicts={"deadline_instant", "deadline_date"},
                           conflict_values={"deadline_instant": [t1], "deadline_date": [TODAY]})
    assert availability(opp, NOW).state == "deadline_passed"


def test_a_date_the_text_mentions_but_could_not_be_read_makes_it_unknown():
    opp = make_opportunity(registration_status="open", warnings=[UNPARSED_DATE],
                           announcements=[make_announcement("SRC-1", registration_status="open", warnings=[UNPARSED_DATE])])
    result = availability(opp, NOW)
    assert result.state == "unknown" and result.can_register is None


def test_an_unreadable_date_does_not_matter_when_deadline_and_end_date_are_both_known():
    opp = make_opportunity(registration_status="open", deadline_date=TOMORROW, end_date=date(2026, 12, 1),
                           announcements=[make_announcement("SRC-1", registration_status="open", warnings=[UNPARSED_DATE],
                                                            deadline_date=TOMORROW, end_date=date(2026, 12, 1))])
    assert availability(opp, NOW).state == "open"


def test_a_passed_deadline_is_reported_even_when_another_date_is_unreadable():
    opp = make_opportunity(registration_status="open", deadline_date=YESTERDAY,
                           announcements=[make_announcement("SRC-1", registration_status="open", warnings=[UNPARSED_DATE],
                                                            deadline_date=YESTERDAY)])
    assert availability(opp, NOW).state == "deadline_passed"


def test_open_status_with_an_upcoming_deadline_is_open_and_can_register():
    result = availability(make_opportunity(registration_status="open", deadline_date=TOMORROW), NOW)
    assert result == Availability("open", result.reason, "registration_status") and result.can_register is True


def test_no_status_stated_is_unknown_not_open():
    result = availability(make_opportunity(deadline_date=TOMORROW), NOW)
    assert result.state == "unknown" and result.can_register is None


def test_unknown_is_not_closed_and_closed_cannot_register():
    assert availability(make_opportunity(registration_status="closed"), NOW).can_register is False
    assert availability(make_opportunity(), NOW).can_register is None


def test_every_result_explains_itself_in_words():
    for facts in ({"registration_status": "closed"}, {"registration_status": "open", "deadline_date": YESTERDAY}, {}):
        assert availability(make_opportunity(**facts), NOW).reason.strip()
