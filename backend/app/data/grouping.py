"""Block: decide which announcements describe the same opportunity.

Spec
----
group_announcements(items) -> list[Opportunity]

Input:  every Announcement from extraction.
Output: one Opportunity per real opportunity. Each announcement belongs to
        exactly one Opportunity.

Rules:
- Announcements are the same opportunity when they describe the same thing by
  the same organizer (a repost, an update, a correction, a translation).
  Same topic is not enough: two Python workshops in different cities or months
  are two opportunities.
- `opportunity_id` is stable: the same input gives the same IDs every run.
- Settle each field in `facts`. When a later announcement updates an earlier
  one (a new deadline, "registration closed"), the later one wins. When they
  disagree and you cannot tell which is newer or which is right, put the field
  in `conflicts` and both values in `conflict_values`. Never average or pick
  one at random.
- Keep every announcement and its quotes: details and recommendations cite them.

Check: checks/test_grouping.py uses data/samples/grouping_pairs.jsonl: pairs
that must end up together and pairs that must stay apart.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata

from ..models import Announcement, Fact, Opportunity

CANNOT_REGISTER = {"closed", "full", "cancelled"}

# An announcement that corrects an earlier one starts "تحديث من <organizer> بتاريخ ... لفرصة «...»".
UPDATE = re.compile(r"تحديث من[^.\n]*لفرصة")


def _norm(text) -> str:
    """Compare Arabic names loosely: one alef, one ya, one ta marbuta, no diacritics or extra spaces."""
    text = unicodedata.normalize("NFKC", str(text or "")).casefold()
    text = re.sub("[ً-ٰٟـ]", "", text)
    text = text.translate(str.maketrans("أإآٱىة", "اااايه"))
    return " ".join(text.split())


def _is_update(item: Announcement) -> bool:
    return bool(UPDATE.search(item.content))


def _same_thing(a: Announcement, b: Announcement) -> bool:
    """Same organizer and title are not enough if the type or city is stated and different:
    the same workshop in two cities is two opportunities."""
    for key in ("opportunity_type", "city"):
        x, y = a.value(key), b.value(key)
        if x is not None and y is not None and _norm(x) != _norm(y):
            return False
    return True


def _clusters(items: list[Announcement]) -> list[list[Announcement]]:
    """Announcements with the same organizer and title, split when type or city tell them apart."""
    by_name: dict[tuple, list[Announcement]] = {}
    for item in items:
        organizer, title = _norm(item.value("organizer")), _norm(item.value("title"))
        # Without both names we cannot say it repeats anything, so it stands alone.
        key = (organizer, title) if organizer and title else ("alone", item.source_id)
        by_name.setdefault(key, []).append(item)

    clusters = []
    for members in by_name.values():
        group: list[list[Announcement]] = []
        for item in sorted(members, key=lambda a: (a.published_at, a.source_id)):
            home = next((g for g in group if all(_same_thing(item, other) for other in g)), None)
            if home is None:
                group.append([item])
            else:
                home.append(item)
        clusters.extend(group)
    return clusters


def _opportunity_id(members: list[Announcement], salt: str = "") -> str:
    """Stable: built from what the opportunity is (organizer and title), not from which posts exist."""
    organizer, title = _norm(members[0].value("organizer")), _norm(members[0].value("title"))
    parts = [organizer, title] if organizer and title else ["alone", members[0].source_id]
    return "OPP-" + hashlib.sha1("|".join(parts + [salt]).encode("utf-8")).hexdigest()[:10]


def _settle(members: list[Announcement], opp: Opportunity) -> None:
    """Walk the posts oldest to newest and settle every fact (see the spec above)."""
    names = {key for m in members for key in m.facts}
    for name in sorted(names):
        candidates: list[Fact] = []  # distinct values that nothing newer has overruled
        for item in members:
            fact = item.facts.get(name)
            if fact is None:
                continue  # a post that is silent keeps what the others said
            if _is_update(item):
                candidates = [fact]  # the organizer corrected itself: the later post wins
                continue
            same = next((i for i, c in enumerate(candidates) if c.value == fact.value), None)
            if same is None:
                candidates.append(fact)
            else:
                candidates[same] = fact  # same value again: keep the latest wording as the quote
        # "full" and "closed" disagree on the word but agree that nobody can register: the newest one stands.
        if name == "registration_status" and len(candidates) > 1 and all(c.value in CANNOT_REGISTER for c in candidates):
            candidates = candidates[-1:]
        if len(candidates) == 1:
            opp.facts[name] = candidates[0]
        elif len(candidates) > 1:  # they disagree and nothing says which is right
            opp.conflicts.add(name)
            opp.conflict_values[name] = [c.value for c in candidates]


def group_announcements(items: list[Announcement]) -> list[Opportunity]:
    clusters = _clusters(items)
    ids = [_opportunity_id(members) for members in clusters]
    opportunities = []
    for members, opp_id in zip(clusters, ids):
        if ids.count(opp_id) > 1:  # the same name was split by type or city: tell the parts apart
            opp_id = _opportunity_id(members, salt=members[0].source_id)
        opp = Opportunity(opportunity_id=opp_id, source_ids=[m.source_id for m in members],
                          announcements=list(members))
        _settle(members, opp)
        opp.warnings = sorted({w for m in members for w in m.warnings})
        opportunities.append(opp)
    return sorted(opportunities, key=lambda o: o.opportunity_id)
