"""Block: load your prepared store and answer lookups.

Spec
----
OpportunityRepository(data_dir)        data_dir is the project's data/ folder;
                                       your store is in data_dir / "prepared".
  is_ready() -> bool                   True when the store loads. The server's
                                       /ready check calls it; never raise here.
  all() -> list[Opportunity]           every opportunity.
  skipped() -> dict[str, str]          source_id -> why it is not in any
                                       opportunity (may be empty).
  get(opportunity_id) -> Opportunity | None
  get_details(opportunity_id, now) -> OpportunityDetailsResponse | None
                                       what the details page shows; None for an
                                       unknown ID (the server answers 404).

Rules:
- Load once and keep it in memory; the server creates one repository.
- get_details fills OpportunityDetailsResponse (schemas.py) from the settled
  facts: unknown fields stay None, `source_ids` lists every announcement,
  `application_status` comes from rules.availability, `data_warnings` lists
  conflicts in words a user understands.

Check: checks/test_repository.py.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from pathlib import Path

from .data.store import load_store
from .models import UNPARSED_DATE, Opportunity
from .rules.availability import availability
from .schemas import EligibilityRequirements, OpportunityDetailsResponse

# How each conflicting field is named in a sentence for the user.
FIELD_NAMES = {
    "fee_sar": "الرسوم",
    "deadline_date": "آخر موعد للتقديم",
    "deadline_instant": "آخر موعد للتقديم",
    "start_date": "تاريخ البداية",
    "end_date": "تاريخ النهاية",
    "registration_opens_date": "موعد فتح التسجيل",
    "registration_status": "حالة التسجيل",
    "city": "المدينة",
    "delivery_mode": "طريقة الحضور",
    "opportunity_type": "نوع الفرصة",
}
STATUS_NAMES = {
    "open": "مفتوح", "closed": "مغلق", "full": "اكتملت المقاعد", "cancelled": "ملغى",
    "paused": "متوقف مؤقتاً", "not_open_yet": "لم يبدأ بعد", "unknown": "غير معروف",
}


def evidence_version(opp: Opportunity) -> str:
    """A fingerprint of the facts (with their quotes), the sources and the conflicts behind an opportunity.

    The recommendation and the details page both use it, so the frontend can tell that they describe the same
    evidence. It changes when a fact, a quote, a source or a conflict changes; the order is stable."""
    facts = {k: [str(f.value), f.quote] for k, f in sorted(opp.facts.items())}
    blob = json.dumps({"facts": facts, "sources": sorted(opp.source_ids), "conflicts": sorted(opp.conflicts)},
                      ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:16]


def _iso(value) -> str | None:
    return value.isoformat() if value is not None else None


def _show(field: str, value) -> str:
    if field == "fee_sar":
        return f"{value:g} ريال"
    if field == "registration_status":
        return STATUS_NAMES.get(value, str(value))
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return str(value)


class OpportunityRepository:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self._opportunities: dict[str, Opportunity] = {}
        self._skipped: dict[str, str] = {}
        self._ready = False
        try:  # load once; a missing or broken store means "not ready", never an exception
            opportunities, self._skipped = load_store(self.data_dir / "prepared")
            self._opportunities = {o.opportunity_id: o for o in opportunities}
            self._ready = bool(self._opportunities)
        except Exception:
            self._opportunities, self._skipped, self._ready = {}, {}, False

    def is_ready(self) -> bool:
        return self._ready

    def all(self) -> list[Opportunity]:
        return list(self._opportunities.values())

    def skipped(self) -> dict[str, str]:
        return dict(self._skipped)

    def get(self, opportunity_id: str) -> Opportunity | None:
        return self._opportunities.get(opportunity_id)

    def get_details(self, opportunity_id: str, now: datetime) -> OpportunityDetailsResponse | None:
        opp = self.get(opportunity_id)
        if opp is None:
            return None
        mandatory = [s for fact in [opp.facts.get("mandatory_requirements")] if fact for s in fact.value]
        preferred = [s for fact in [opp.facts.get("preferred_requirements")] if fact for s in fact.value]
        return OpportunityDetailsResponse(
            evidence_version=evidence_version(opp),
            opportunity_id=opp.opportunity_id,
            title=opp.value("title"),
            opportunity_type=opp.value("opportunity_type"),
            location=opp.value("city"),
            delivery_mode=opp.value("delivery_mode"),
            start_date=_iso(opp.value("start_date")),
            end_date=_iso(opp.value("end_date")),
            remote_participation_allowed=opp.value("remote_participation_allowed"),
            physical_attendance_required=opp.value("physical_attendance_required"),
            duration=opp.value("duration_days"),
            application_url=opp.value("application_url"),
            deadline=_iso(opp.value("deadline_instant") or opp.value("deadline_date")),
            application_status=availability(opp, now).state,
            eligibility_requirements=(EligibilityRequirements(mandatory=mandatory or None, preferred=preferred or None)
                                      if mandatory or preferred else None),
            required_skills=opp.value("required_skills"),
            cost=opp.value("fee_sar"),  # None when the fee is not stated: unknown is not free
            source_ids=opp.source_ids,
            data_warnings=self._warnings(opp),
        )

    @staticmethod
    def _warnings(opp: Opportunity) -> list[str]:
        """Conflicts and unreadable dates, in sentences a user can read."""
        warnings = []
        for field in sorted(opp.conflicts):
            values = " و".join(_show(field, v) for v in opp.conflict_values.get(field, []))
            warnings.append(f"تختلف الإعلانات في {FIELD_NAMES.get(field, field)}: {values}.")
        if any(UNPARSED_DATE in a.warnings for a in opp.announcements):
            warnings.append("ورد في الإعلان تاريخ تعذّرت قراءته.")
        return warnings
