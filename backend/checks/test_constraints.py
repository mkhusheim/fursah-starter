"""Check for rules/constraints.py: does an opportunity fit the request and the profile?

Run:  python -m pytest checks/test_constraints.py

Each test is one "rule of meaning" from the docstring. The opportunities are
built in the test, so this check does not depend on your other blocks.
"""
from datetime import date

import pytest

from app.models import ConstraintResult, SearchFilters
from app.rules.constraints import check_constraints
from app.schemas import Skill, UserProfile

from helpers import make_opportunity

BASE = dict(opportunity_type="workshop", city="جدة", delivery_mode="in_person", physical_attendance_required=True,
            start_date=date(2026, 11, 1), end_date=date(2026, 11, 3), duration_days=3, fee_sar=100, required_skills=[])
NO_SKILLS_SAID = UserProfile(skills=[])


def opp(**changes):
    """A workshop that fits everything; pass a key as None to leave that fact out."""
    return make_opportunity(**{**BASE, **changes})


def check(opportunity, filters=None, profile=None) -> ConstraintResult:
    return check_constraints(opportunity, filters or SearchFilters(), profile or NO_SKILLS_SAID)


def skills(*names) -> UserProfile:
    return UserProfile(skills=[Skill(name=n) for n in names])


def test_an_opportunity_that_matches_everything_fits():
    result = check(opp(), SearchFilters(cities=["جدة"], opportunity_types=["workshop"], delivery_modes=["in_person"],
                                        max_budget_sar=200, max_duration_days=5,
                                        available_from=date(2026, 10, 30), available_to=date(2026, 11, 5)))
    assert isinstance(result, ConstraintResult)
    assert result.verdict == "fits"
    assert not result.unknowns and not result.missing_profile_fields


# --- city -----------------------------------------------------------------

def test_a_city_the_user_asked_for_fits():
    assert check(opp(), SearchFilters(cities=["الرياض", "جدة"])).verdict == "fits"


def test_a_different_city_fails_for_an_in_person_opportunity():
    result = check(opp(), SearchFilters(cities=["الرياض"]))
    assert result.verdict == "fails" and result.reasons


def test_an_online_opportunity_can_be_joined_from_the_asked_city():
    assert check(opp(delivery_mode="online", city=None, physical_attendance_required=None),
                 SearchFilters(cities=["الرياض"])).verdict == "fits"


def test_an_online_opportunity_fits_whatever_city_it_names():
    assert check(opp(delivery_mode="online", physical_attendance_required=None),
                 SearchFilters(cities=["الرياض"])).verdict == "fits"


def test_remote_participation_without_required_attendance_fits_another_city():
    remote_ok = opp(delivery_mode="hybrid", remote_participation_allowed=True, physical_attendance_required=False)
    assert check(remote_ok, SearchFilters(cities=["الرياض"])).verdict == "fits"


def test_remote_participation_does_not_help_when_attendance_is_required():
    required = opp(delivery_mode="hybrid", remote_participation_allowed=True, physical_attendance_required=True)
    assert check(required, SearchFilters(cities=["الرياض"])).verdict == "fails"


def test_no_city_stated_and_not_remote_is_unknown_not_fits():
    result = check(opp(city=None), SearchFilters(cities=["الرياض"]))
    assert result.verdict == "unknown" and "city" in result.unknowns


def test_a_missing_city_does_not_matter_when_no_city_was_asked():
    assert check(opp(city=None)).verdict == "fits"


# --- type and delivery mode -----------------------------------------------

def test_the_type_must_be_one_the_user_asked_for():
    assert check(opp(), SearchFilters(opportunity_types=["course"])).verdict == "fails"
    assert check(opp(), SearchFilters(opportunity_types=["course", "workshop"])).verdict == "fits"


def test_an_excluded_type_fails():
    result = check(opp(), SearchFilters(excluded_types=["workshop"]))
    assert result.verdict == "fails" and result.reasons


def test_any_type_fits_when_none_was_asked():
    assert check(opp(opportunity_type="competition")).verdict == "fits"


def test_the_delivery_mode_must_be_one_the_user_asked_for():
    assert check(opp(), SearchFilters(delivery_modes=["online"])).verdict == "fails"
    assert check(opp(), SearchFilters(delivery_modes=["online", "in_person"])).verdict == "fits"


# --- dates ------------------------------------------------------------------

def test_an_opportunity_inside_the_window_fits():
    window = SearchFilters(available_from=date(2026, 11, 1), available_to=date(2026, 11, 3))
    assert check(opp(), window).verdict == "fits"


def test_an_opportunity_that_starts_before_the_window_fails():
    assert check(opp(), SearchFilters(available_from=date(2026, 11, 2))).verdict == "fails"


def test_an_opportunity_that_ends_after_the_window_fails():
    assert check(opp(), SearchFilters(available_to=date(2026, 11, 2))).verdict == "fails"


def test_a_missing_start_date_is_unknown_when_a_start_was_asked_for():
    result = check(opp(start_date=None), SearchFilters(available_from=date(2026, 10, 1)))
    assert result.verdict == "unknown" and "start_date" in result.unknowns


def test_a_missing_end_date_is_unknown_when_an_end_was_asked_for():
    result = check(opp(end_date=None), SearchFilters(available_to=date(2026, 12, 31)))
    assert result.verdict == "unknown" and "end_date" in result.unknowns


def test_missing_dates_do_not_matter_when_no_window_was_asked():
    assert check(opp(start_date=None, end_date=None)).verdict == "fits"


# --- budget and duration ------------------------------------------------------

def test_a_fee_over_the_budget_fails():
    assert check(opp(fee_sar=300), SearchFilters(max_budget_sar=200)).verdict == "fails"


def test_a_fee_equal_to_the_budget_fits():
    assert check(opp(fee_sar=200), SearchFilters(max_budget_sar=200)).verdict == "fits"


def test_a_free_opportunity_fits_any_budget_even_zero():
    assert check(opp(fee_sar=0), SearchFilters(max_budget_sar=0)).verdict == "fits"


def test_unknown_fee_is_not_free():
    result = check(opp(fee_sar=None), SearchFilters(max_budget_sar=200))
    assert result.verdict == "unknown", "a missing fee must not count as 0"
    assert "fee_sar" in result.unknowns


def test_a_missing_fee_does_not_matter_when_no_budget_was_asked():
    assert check(opp(fee_sar=None)).verdict == "fits"


def test_a_duration_over_the_limit_fails_and_equal_fits():
    assert check(opp(duration_days=10), SearchFilters(max_duration_days=5)).verdict == "fails"
    assert check(opp(duration_days=5), SearchFilters(max_duration_days=5)).verdict == "fits"


def test_a_missing_duration_is_unknown_when_a_limit_was_asked():
    result = check(opp(duration_days=None), SearchFilters(max_duration_days=5))
    assert result.verdict == "unknown" and "duration_days" in result.unknowns


# --- skills -----------------------------------------------------------------

def test_an_empty_required_skills_list_means_no_skills_are_needed():
    assert check(opp(required_skills=[]), profile=UserProfile(skills=None)).verdict == "fits"


def test_required_skills_not_stated_is_unknown_not_none_needed():
    result = check(opp(required_skills=None), profile=skills("Python"))
    assert result.verdict == "unknown" and "required_skills" in result.unknowns


def test_a_required_skill_the_profile_lacks_fails():
    result = check(opp(required_skills=["Python"]), profile=skills("Excel"))
    assert result.verdict == "fails" and result.reasons


def test_a_required_skill_the_profile_has_fits_whatever_the_letter_case():
    assert check(opp(required_skills=["Python"]), profile=skills("python")).verdict == "fits"


def test_every_required_skill_is_needed():
    assert check(opp(required_skills=["Python", "SQL"]), profile=skills("Python")).verdict == "fails"
    assert check(opp(required_skills=["Python", "SQL"]), profile=skills("Python", "SQL")).verdict == "fits"


def test_a_profile_that_says_it_has_no_skills_fails_a_skill_requirement():
    assert check(opp(required_skills=["Python"]), profile=UserProfile(skills=[])).verdict == "fails"


def test_a_profile_that_has_not_said_its_skills_is_a_missing_profile_field_not_a_failure():
    result = check(opp(required_skills=["Python"]), profile=UserProfile(skills=None))
    assert "skills" in result.missing_profile_fields
    assert result.verdict == "unknown"


# --- eligibility is not registration status -----------------------------------

@pytest.mark.parametrize("status", ["closed", "full", "cancelled", "not_open_yet"])
def test_registration_status_is_not_checked_here(status):
    assert check(opp(registration_status=status)).verdict == "fits"


# --- conflicts ----------------------------------------------------------------

def test_a_conflicting_city_makes_a_city_filter_unknown():
    conflicted = opp(city=None, conflicts={"city"}, conflict_values={"city": ["جدة", "الرياض"]})
    result = check(conflicted, SearchFilters(cities=["جدة"]))
    assert result.verdict == "unknown" and "city" in result.unknowns


def test_a_conflicting_fee_makes_a_budget_filter_unknown():
    conflicted = opp(fee_sar=None, conflicts={"fee_sar"}, conflict_values={"fee_sar": [100, 300]})
    assert check(conflicted, SearchFilters(max_budget_sar=500)).verdict == "unknown"


def test_a_conflicting_start_date_makes_a_date_filter_unknown():
    conflicted = opp(start_date=None, conflicts={"start_date"},
                     conflict_values={"start_date": [date(2026, 11, 1), date(2026, 11, 8)]})
    assert check(conflicted, SearchFilters(available_from=date(2026, 10, 1))).verdict == "unknown"


def test_a_conflict_in_a_field_no_filter_depends_on_changes_nothing():
    conflicted = opp(fee_sar=None, conflicts={"fee_sar", "deadline_date"},
                     conflict_values={"fee_sar": [100, 300], "deadline_date": [date(2026, 10, 20), date(2026, 10, 22)]})
    assert check(conflicted, SearchFilters(cities=["جدة"])).verdict == "fits"


# --- putting the answers together ---------------------------------------------

def test_any_failure_beats_an_unknown():
    result = check(opp(city=None, fee_sar=300), SearchFilters(cities=["الرياض"], max_budget_sar=200))
    assert result.verdict == "fails"


def test_an_unknown_without_a_failure_is_unknown():
    assert check(opp(fee_sar=None), SearchFilters(cities=["جدة"], max_budget_sar=200)).verdict == "unknown"


def test_a_failure_says_why_and_an_unknown_names_the_missing_field():
    failed = check(opp(), SearchFilters(cities=["الرياض"]))
    unknown = check(opp(fee_sar=None), SearchFilters(max_budget_sar=100))
    assert failed.reasons and all(isinstance(r, str) and r.strip() for r in failed.reasons)
    assert unknown.unknowns == ["fee_sar"]
