"""Record types the building blocks pass to each other.

These are the shared shapes that the supplied checks use. You may add fields
and helper methods. Do not remove or rename the fields below, or the checks
for your blocks cannot run.

Unknown is a value: when an announcement does not state a fact, keep `None`.
Never fill a missing fee with 0, a missing city with the user's city, or a
missing deadline with a guess.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal

OpportunityType = Literal["course", "workshop", "internship", "volunteering", "event", "competition"]
DeliveryMode = Literal["in_person", "online", "hybrid"]
RegistrationStatus = Literal["open", "closed", "cancelled", "full", "not_open_yet", "paused", "unknown"]


@dataclass(frozen=True)
class RawAnnouncement:
    """One row of data/raw/raw_opportunities.csv, unchanged."""

    source_id: str
    source_type: str
    source_name: str
    published_at: str
    content: str


@dataclass(frozen=True)
class Fact:
    """One stated fact and the exact text it came from.

    `quote` must be a substring of the announcement's `content`, so anyone can
    check where the value came from.
    """

    value: Any
    quote: str


@dataclass
class Announcement:
    """What one announcement states, fact by fact.

    Keys of `facts` you are expected to extract, when the text states them:
    title, opportunity_type, city, delivery_mode, physical_attendance_required,
    remote_participation_allowed, registration_status, registration_opens_date,
    start_date, end_date, deadline_date, deadline_instant, fee_sar,
    duration_days, mandatory_requirements, preferred_requirements,
    required_skills, application_url, organizer.

    A key is absent when the announcement does not state that fact.
    """

    source_id: str
    published_at: datetime
    content: str
    facts: dict[str, Fact] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def value(self, name: str) -> Any:
        fact = self.facts.get(name)
        return fact.value if fact else None


@dataclass
class Opportunity:
    """One real opportunity, built from one or more announcements.

    `facts` holds the value you settled on for each field, with its quote.
    When announcements disagree and you cannot settle it from their dates,
    put the field name in `conflicts` and its competing values in
    `conflict_values`: a conflict makes the result uncertain, not one side
    right.
    """

    opportunity_id: str
    source_ids: list[str]
    announcements: list[Announcement]
    facts: dict[str, Fact] = field(default_factory=dict)
    conflicts: set[str] = field(default_factory=set)
    conflict_values: dict[str, list[Any]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def value(self, name: str) -> Any:
        fact = self.facts.get(name)
        return fact.value if fact else None


AvailabilityState = Literal[
    "open", "closed", "cancelled", "full", "deadline_passed", "started", "ended", "not_open_yet", "paused", "unknown"
]

UNPARSED_DATE = "unparsed_date"
"""Warning to add to an Announcement when its text mentions a date you could not read."""


@dataclass(frozen=True)
class Availability:
    """Whether someone can still register, and why."""

    state: AvailabilityState
    reason: str
    field: str | None = None

    @property
    def can_register(self) -> bool | None:
        if self.state == "open":
            return True
        if self.state == "unknown":
            return None
        return False


@dataclass
class SearchFilters:
    """What the user asked for, from the query and the form together.

    `None` or an empty list means the user did not ask for it.
    """

    topic: str = ""
    opportunity_types: list[str] = field(default_factory=list)
    excluded_types: list[str] = field(default_factory=list)
    cities: list[str] = field(default_factory=list)
    delivery_modes: list[str] = field(default_factory=list)
    available_from: date | None = None
    available_to: date | None = None
    max_budget_sar: float | None = None
    max_duration_days: int | None = None
    conflicts: list[str] = field(default_factory=list)
    readable: list[str] = field(default_factory=list)


Verdict = Literal["fits", "fails", "unknown"]


@dataclass
class ConstraintResult:
    """How one opportunity measures against the filters and the profile."""

    verdict: Verdict
    reasons: list[str] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)
    missing_profile_fields: list[str] = field(default_factory=list)


@dataclass
class Candidate:
    """An opportunity that survived the rules, ready to rank or recommend."""

    opportunity: Opportunity
    availability: Availability
    constraints: ConstraintResult
    score: float = 0.0

    @property
    def source_ids(self) -> list[str]:
        return self.opportunity.source_ids
