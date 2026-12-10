"""The fixed "today" for FURSAH.

The announcements are from September and October 2026, and the 24 eval cases
expect "today" to be 18 October 2026 at 12:00 Riyadh time. Every deadline,
start date and registration rule is judged against this instant.

Do not read the computer's clock (`datetime.now`, `date.today`, `time.time`)
anywhere in your code: use `deps.now` in a request, or `CLASSROOM_NOW` in
scripts. `checks/test_clock.py` fails if any of your files reads the clock.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

RIYADH = timezone(timedelta(hours=3), "Asia/Riyadh")
CLASSROOM_NOW = datetime(2026, 10, 18, 12, 0, tzinfo=RIYADH)


def riyadh_date(instant: datetime) -> date:
    """The calendar day of `instant` in Riyadh."""
    return instant.astimezone(RIYADH).date()
