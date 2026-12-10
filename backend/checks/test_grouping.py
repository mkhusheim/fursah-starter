"""Check for data/grouping.py: which announcements are the same opportunity.

Run:  python -m pytest checks/test_grouping.py

data/samples/grouping_pairs.jsonl lists pairs of real announcements. A "same"
pair must end up in one Opportunity; a "different" pair must not. Some "same"
pairs also say how the facts settle (a later update wins) or which fields must
be kept as a conflict. The announcements come with their facts, so this check
does not depend on your extraction.
"""
from datetime import datetime

import pytest

from app.data.grouping import group_announcements
from app.models import Announcement

from helpers import labelled_facts, load_jsonl, python_value, raw_rows

PAIRS = load_jsonl("grouping_pairs.jsonl")
SAME = [p for p in PAIRS if p["relation"] == "same"]
DIFFERENT = [p for p in PAIRS if p["relation"] == "different"]
SETTLED = [p for p in SAME if "settled" in p]
CONFLICTS = [p for p in SAME if "conflicts" in p]


def announcements(pair) -> list[Announcement]:
    return [
        Announcement(a["source_id"], datetime.fromisoformat(a["published_at"]), raw_rows()[a["source_id"]]["content"],
                     labelled_facts(a["facts"]))
        for a in pair["announcements"]
    ]


def ids(pair) -> list[str]:
    return [a["source_id"] for a in pair["announcements"]]


def pair_id(pair) -> str:
    return pair["pair_id"]


@pytest.mark.parametrize("pair", SAME, ids=pair_id)
def test_announcements_about_the_same_opportunity_are_grouped_together(pair):
    result = group_announcements(announcements(pair))
    assert len(result) == 1, f"{ids(pair)} should be one opportunity ({pair['reason']}); you made {len(result)}"
    assert sorted(result[0].source_ids) == sorted(ids(pair))


@pytest.mark.parametrize("pair", DIFFERENT, ids=pair_id)
def test_different_opportunities_stay_apart(pair):
    result = group_announcements(announcements(pair))
    assert len(result) == 2, f"{ids(pair)} are two opportunities ({pair['reason']}); you made {len(result)}"


@pytest.mark.parametrize("pair", PAIRS, ids=pair_id)
def test_every_announcement_belongs_to_exactly_one_opportunity_and_is_kept(pair):
    items = announcements(pair)
    result = group_announcements(items)
    seen = [a.source_id for o in result for a in o.announcements]
    assert sorted(seen) == sorted(ids(pair)), "each announcement must appear in exactly one opportunity"
    for opportunity in result:
        assert sorted(opportunity.source_ids) == sorted(a.source_id for a in opportunity.announcements)
        assert opportunity.opportunity_id
    assert len({o.opportunity_id for o in result}) == len(result), "opportunity ids must be unique"


@pytest.mark.parametrize("pair", SETTLED, ids=pair_id)
def test_a_later_update_wins_and_facts_missing_from_one_post_are_kept(pair):
    (opportunity,) = group_announcements(announcements(pair))
    for key, expected in pair["settled"].items():
        assert opportunity.value(key) == python_value(key, expected), (
            f"{key} should settle to {expected} ({pair['reason']}); got {opportunity.value(key)!r}"
        )
        assert key not in opportunity.conflicts, f"{key} is settled, not a conflict"


@pytest.mark.parametrize("pair", CONFLICTS, ids=pair_id)
def test_facts_that_disagree_without_an_update_are_kept_as_a_conflict(pair):
    (opportunity,) = group_announcements(announcements(pair))
    for key, values in pair["conflicts"].items():
        assert key in opportunity.conflicts, f"{key} disagrees between the posts ({pair['reason']}); put it in `conflicts`"
        kept = {python_value(key, v) if isinstance(v, str) else v for v in values}
        assert set(opportunity.conflict_values.get(key, [])) == kept, (
            f"conflict_values[{key!r}] must hold both values {sorted(map(str, kept))}"
        )
        assert opportunity.value(key) is None, f"do not pick one side of a conflict: {key} must have no settled value"


@pytest.mark.parametrize("pair", PAIRS[:6] + PAIRS[-4:], ids=pair_id)
def test_the_settled_facts_keep_quotes_that_come_from_the_announcements(pair):
    for opportunity in group_announcements(announcements(pair)):
        texts = [a.content for a in opportunity.announcements]
        for key, fact in opportunity.facts.items():
            assert any(fact.quote in text for text in texts), f"{key}: the quote {fact.quote!r} is in none of the announcements"


def test_opportunity_ids_are_the_same_on_every_run_for_the_same_input():
    unique = {}
    for pair in PAIRS:
        for item in announcements(pair):
            unique[item.source_id] = item
    items = list(unique.values())
    key = lambda result: sorted((o.opportunity_id, tuple(sorted(o.source_ids))) for o in result)
    assert key(group_announcements(items)) == key(group_announcements(list(items))), "the same input must give the same ids"


def test_all_the_sample_pairs_together_keep_the_same_and_different_answers():
    items = {}
    for pair in PAIRS:
        for item in announcements(pair):
            items[item.source_id] = item
    result = group_announcements(list(items.values()))
    owner = {sid: o.opportunity_id for o in result for sid in o.source_ids}
    assert set(owner) == set(items)
    for pair in SAME:
        a, b = ids(pair)
        assert owner[a] == owner[b], f"{pair['pair_id']}: {pair['reason']}"
    for pair in DIFFERENT:
        a, b = ids(pair)
        assert owner[a] != owner[b], f"{pair['pair_id']}: {pair['reason']}"
