"""Check for search/retrieval.py: rank candidates by topic.

Run:  python -m pytest checks/test_retrieval.py

The check searches the 1,000 real announcements. Each one is a Candidate whose
title is the «quoted» phrase of its text that is not the organizer (the
source name), so the check does not depend on your extraction or grouping.
Results are matched to the pool by opportunity_id, so returning a copy of a
candidate (for example with dataclasses.replace) is fine. Needs no other block.
"""
import re
from datetime import datetime
from functools import lru_cache

import pytest

from app.models import Announcement, Availability, Candidate, ConstraintResult, Fact, Opportunity
from app.search.retrieval import search

from helpers import norm, raw_rows


@lru_cache(maxsize=1)
def pool() -> list[Candidate]:
    candidates = []
    for sid, row in raw_rows().items():
        quoted = dict.fromkeys(re.findall("«([^»]+)»", row["content"]))
        (title,) = [phrase for phrase in quoted if phrase != row["source_name"]]
        fact = Fact(title, title)
        announcement = Announcement(sid, datetime.fromisoformat(row["published_at"]), row["content"], {"title": fact})
        opportunity = Opportunity(sid, [sid], [announcement], {"title": fact})
        candidates.append(Candidate(opportunity, Availability("open", "test"), ConstraintResult("fits")))
    return candidates


def title(candidate: Candidate) -> str:
    return norm(candidate.opportunity.value("title"))


TOPICS = [
    ("ترشيد المياه", "ترشيد المياه"),
    ("مقدمة في Python", "python"),
    ("SQL", "sql"),
    ("Power BI", "power bi"),
    ("تحليل البيانات باستخدام Excel", "excel"),
    ("الميزانية الشخصية", "الميزانية الشخصية"),
    ("القراءة مع الأطفال", "القراءة مع الاطفال"),
    ("صياغة سؤال بحثي", "صياغة سؤال بحثي"),
    ("تصميم هوية مبسطة", "تصميم هوية مبسطة"),
    ("رصد المساحات الخضراء", "رصد المساحات الخضراء"),
]


@pytest.mark.parametrize("topic, expected", TOPICS, ids=[t for t, _ in TOPICS])
def test_the_best_matches_are_about_the_topic(topic, expected):
    results = search(topic, pool(), top_k=5)
    assert results, f"no result for {topic!r}"
    off_topic = [title(c) for c in results if norm(expected) not in title(c)]
    assert not off_topic, f"these top-5 results are not about {topic!r}: {off_topic}"


@pytest.mark.parametrize("spelling, plain", [
    ("الميزانيه الشخصيه", "الميزانية الشخصية"),
    ("ادارة مشروع صغير", "إدارة مشروع صغير"),
    ("أدارة مشروع صغير", "إدارة مشروع صغير"),
    ("الْقِرَاءَة مع الأطفال", "القراءة مع الأطفال"),
    ("تصميم الملصـق الثقافي", "تصميم الملصق الثقافي"),
    ("المحادثه الانجليزيه في العمل", "المحادثة الإنجليزية في العمل"),
])
def test_arabic_spelling_variants_find_the_same_opportunities(spelling, plain):
    expected = norm(plain)
    results = search(spelling, pool(), top_k=5)
    assert results, f"{spelling!r} found nothing; normalize alef, ta marbuta, ya, tashkeel and tatweel"
    assert all(expected in title(c) for c in results), [title(c) for c in results]


def test_the_results_are_best_first_with_a_score_and_at_most_top_k():
    results = search("ترشيد المياه", pool(), top_k=7)
    assert 0 < len(results) <= 7
    scores = [c.score for c in results]
    assert all(isinstance(s, (int, float)) for s in scores)
    assert scores == sorted(scores, reverse=True)
    assert scores[0] > 0


def test_top_k_limits_the_number_of_results():
    assert len(search("ترشيد المياه", pool(), top_k=3)) == 3


def test_results_are_candidates_that_were_passed_in():
    candidates = pool()
    ids = {c.opportunity.opportunity_id for c in candidates}
    results = search("Power BI", candidates, top_k=5)
    assert results and all(c.opportunity.opportunity_id in ids for c in results)


def test_a_topic_nothing_matches_returns_no_candidates():
    assert search("رحلات فضائية إلى المريخ", pool(), top_k=5) == []


def test_candidates_with_no_real_match_are_left_out():
    water = next(c for c in pool() if "ترشيد المياه" in title(c))
    python = next(c for c in pool() if "python" in title(c))
    results = search("ترشيد المياه", [python, water], top_k=5)
    assert [c.opportunity.opportunity_id for c in results] == [water.opportunity.opportunity_id]


def test_searching_no_candidates_returns_nothing():
    assert search("ترشيد المياه", [], top_k=5) == []
