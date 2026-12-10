"""Worked example: can someone still register for this opportunity today?

This block is complete. Read it before writing your own blocks: it shows the
shape every block follows (a spec, plain rules in order, a typed result with a
reason) and its check is in checks/test_availability.py.

Spec
----
Input:  an Opportunity (facts already settled by your grouping block) and
        `now`, the fixed "today" (deps.now, 18 October 2026 12:00 Riyadh).
Output: an Availability with a state, a reason a person can read, and the
        field that decided it.

Rules, first match wins:
1. The settled status is closed, full or cancelled -> that state.
2. Announcements disagree and one of them says closed, full or cancelled
   -> unknown: a conflict makes the answer uncertain, not one side right.
3. It ended before today -> ended. It started before today and no end date
   is stated -> started.
4. Registration opens after today -> not_open_yet.
5. Registration is paused, and no later announcement reopened it -> paused.
   "not open yet" with no opening date -> not_open_yet.
6. The deadline passed -> deadline_passed. A date-only deadline counts as
   passed from the NEXT day: 18 October is still open on 18 October. A deadline
   with a time passes at that instant. When announcements give different
   deadlines (dates, times or a mix), it has passed only if every one of them
   has passed. A date-only deadline on the same day as a timed one is the same
   deadline stated less precisely, so the time decides.
7. A date in the text could not be read, and the deadline or end date is
   missing -> unknown.
8. Otherwise the stated status (open), or unknown when none is stated.

Example: deadline_date = 2026-10-18, now = 2026-10-18 12:00 -> open.
         deadline_date = 2026-10-17, now = 2026-10-18 12:00 -> deadline_passed.
"""
from __future__ import annotations

from datetime import date, datetime

from ..clock import riyadh_date
from ..models import UNPARSED_DATE, Availability, Opportunity

UNAVAILABLE = {"closed", "full", "cancelled"}


def availability(opp: Opportunity, now: datetime) -> Availability:
    today = riyadh_date(now)
    status = opp.value("registration_status")

    if status in UNAVAILABLE:
        return Availability(status, f"Registration is {status}.", "registration_status")
    if UNAVAILABLE & set(opp.conflict_values.get("registration_status", [])):
        return Availability("unknown", "Announcements disagree on whether registration is still open.",
                            "registration_status")

    start, end = opp.value("start_date"), opp.value("end_date")
    if end and end < today:
        return Availability("ended", f"It ended on {end.isoformat()}.", "end_date")
    if not end and start and start < today:
        return Availability("started", f"It started on {start.isoformat()}.", "start_date")

    opens = opp.value("registration_opens_date")
    if opens and opens > today:
        return Availability("not_open_yet", f"Registration opens on {opens.isoformat()}.",
                            "registration_opens_date")
    if status == "paused":
        paused_on = _last_published_day(opp, "registration_status", "paused")
        if not opens or (paused_on is not None and opens <= paused_on):
            return Availability("paused", "Registration is paused.", "registration_status")
    if status == "not_open_yet" and not opens:
        return Availability("not_open_yet", "Registration has not opened yet.", "registration_status")

    passed = _deadline_passed(opp, now, today)
    if passed:
        return passed

    if any(UNPARSED_DATE in a.warnings for a in opp.announcements) and (
        opp.value("deadline_date") is None or opp.value("end_date") is None
    ):
        return Availability("unknown", "A date in the announcement could not be read.", "deadline_date")

    if status == "open":
        return Availability("open", "Registration is open.", "registration_status")
    return Availability("unknown", "The announcements do not say whether registration is open.", None)


def _deadline_passed(opp: Opportunity, now: datetime, today: date) -> Availability | None:
    instants = opp.conflict_values.get("deadline_instant") or [opp.value("deadline_instant")]
    days = opp.conflict_values.get("deadline_date") or [opp.value("deadline_date")]
    instants = [d for d in instants if d]
    instant_days = {riyadh_date(d) for d in instants}
    days = [d for d in days if d and d not in instant_days]
    if not instants and not days:
        return None
    if all(now >= d for d in instants) and all(today > d for d in days):
        if not days:
            return Availability("deadline_passed", f"The deadline passed at {max(instants).isoformat()}.",
                                "deadline_instant")
        return Availability("deadline_passed", "Every stated deadline has passed.", "deadline_date")
    return None


def _last_published_day(opp: Opportunity, field: str, value: object) -> date | None:
    stating = [a for a in opp.announcements if a.value(field) == value]
    if not stating:
        return None
    return riyadh_date(max(a.published_at for a in stating))
