"""Block: does an opportunity fit what the user asked for and who they are?

Spec
----
check_constraints(opp, filters, profile) -> ConstraintResult

Input:  an Opportunity, the SearchFilters from understanding, and the
        UserProfile from the request (schemas.py).
Output: verdict "fits", "fails" or "unknown", with `reasons` (why it fails),
        `unknowns` (which fields the data does not state) and
        `missing_profile_fields` (what the user would need to tell us).

Rules of meaning (the check tests each one):
- City: fits when the city is one the user asked for, or the opportunity can be
  joined remotely (online, or remote participation allowed and attendance not
  required). No city stated and not remote -> unknown.
- Type and delivery mode: must be one asked for, when any were asked for.
  A type in `excluded_types` fails.
- Dates: the opportunity must fall inside available_from..available_to when
  either is given. A missing start or end date -> unknown, not fits.
- Budget: an unknown fee is not free. fee_sar missing -> unknown; fee_sar over
  max_budget_sar -> fails; 0 fits any budget.
- Duration: over max_duration_days fails; missing -> unknown.
- Skills: required_skills `[]` means none are needed -> fits. `None` means the
  announcement does not say -> unknown. A required skill the profile lacks
  fails; profile.skills None means the user has not said -> put "skills" in
  missing_profile_fields.
- Eligibility (who may apply) is not registration status. Registration is the
  availability block's job; do not check it here.
- A field in `opp.conflicts` that a filter depends on -> unknown.
- Overall: any fail -> "fails"; else any unknown -> "unknown"; else "fits".

Check: checks/test_constraints.py.
"""
from __future__ import annotations

import re
import unicodedata

from ..models import ConstraintResult, Opportunity, SearchFilters
from ..schemas import UserProfile


def _norm(text) -> str:
    """Compare names loosely: letter case, spaces, and the common Arabic spelling variants."""
    text = unicodedata.normalize("NFKC", str(text or "")).casefold()
    text = re.sub("[ً-ٰٟـ]", "", text)
    return " ".join(text.translate(str.maketrans("أإآٱىة", "اااايه")).split())


def _remote_access(opp: Opportunity) -> bool | None:
    """Can the user take part from another city? True / False, or None when the facts contradict.

    Online means yes, unless the announcement also says attendance is required (a contradiction: we
    cannot tell, so the caller reports unknown). Otherwise remote participation must be allowed
    and attendance must not be required.
    """
    mode = opp.value("delivery_mode")
    attendance = opp.value("physical_attendance_required")
    if mode == "online":
        return None if attendance is True else True
    return opp.value("remote_participation_allowed") is True and attendance is not True


def check_constraints(opp: Opportunity, filters: SearchFilters, profile: UserProfile) -> ConstraintResult:
    reasons: list[str] = []
    unknowns: list[str] = []
    missing_profile: list[str] = []

    def known(field: str):
        """The settled value, or None. A field in conflict has no settled value, so it is unknown too."""
        value = opp.value(field)
        if value is None and field not in unknowns:
            unknowns.append(field)
        return value

    # --- city: only when the user asked for one ---
    if filters.cities:
        remote = _remote_access(opp)
        if remote is None:
            unknowns.append("physical_attendance_required")
        elif not remote:
            city = known("city")
            if city is not None and _norm(city) not in {_norm(c) for c in filters.cities}:
                reasons.append(f"It is in {city}, not in {' or '.join(filters.cities)}, and cannot be joined remotely.")

    # --- type and delivery mode ---
    if filters.opportunity_types or filters.excluded_types:
        kind = known("opportunity_type")
        if kind is not None:
            if filters.opportunity_types and kind not in filters.opportunity_types:
                reasons.append(f"It is a {kind}, not one of: {', '.join(filters.opportunity_types)}.")
            if kind in filters.excluded_types:
                reasons.append(f"It is a {kind}, which the user excluded.")
    if filters.delivery_modes:
        mode = known("delivery_mode")
        if mode is not None and mode not in filters.delivery_modes:
            reasons.append(f"Its delivery mode is {mode}, not one of: {', '.join(filters.delivery_modes)}.")

    # --- dates: it must start on or after available_from and end on or before available_to ---
    if filters.available_from:
        start = known("start_date")
        if start is not None and start < filters.available_from:
            reasons.append(f"It starts on {start.isoformat()}, before {filters.available_from.isoformat()}.")
    if filters.available_to:
        end = known("end_date")
        if end is not None and end > filters.available_to:
            reasons.append(f"It ends on {end.isoformat()}, after {filters.available_to.isoformat()}.")

    # --- budget and duration. An unknown fee is not free. ---
    if filters.max_budget_sar is not None:
        fee = known("fee_sar")
        if fee is not None and fee > filters.max_budget_sar:
            reasons.append(f"The fee is {fee:g} SAR, over the limit of {filters.max_budget_sar:g} SAR.")
    if filters.max_duration_days is not None:
        days = known("duration_days")
        if days is not None and days > filters.max_duration_days:
            reasons.append(f"It lasts {days} days, over the limit of {filters.max_duration_days} days.")

    # --- skills: checked against the profile, whether or not the user filtered on them ---
    required = known("required_skills")
    if required:  # [] means none are needed, so there is nothing to check
        if profile.skills is None:  # the user has not said what they know: that is not a failure
            missing_profile.append("skills")
        else:
            have = {_norm(skill.name) for skill in profile.skills}
            lacking = [name for name in required if _norm(name) not in have]
            if lacking:
                reasons.append(f"It requires {', '.join(lacking)}, which the profile does not list.")

    if reasons:
        verdict = "fails"
    elif unknowns or missing_profile:
        verdict = "unknown"
    else:
        verdict = "fits"
    return ConstraintResult(verdict, reasons, unknowns, missing_profile)
