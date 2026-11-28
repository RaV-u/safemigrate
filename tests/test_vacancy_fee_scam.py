"""Tests for vacancy lookup, fee limit comparison, and scam pattern detection."""

from carrer_agent.repositories import InMemorySafeMigrateRepository
from carrer_agent.tools.vacancy_fee import (
    check_fee,
    detect_scam_patterns,
    lookup_vacancy,
)


def test_lookup_vacancy_matches_approved_job_order() -> None:
    """Approved job order matches by country, job category, and agency."""
    repo = InMemorySafeMigrateRepository()
    res = lookup_vacancy(
        repo,
        country="UAE",
        job_title="Hospitality",
        employer="Al Noor Hospitality",
        agency_id="ag-001",
    )
    assert res.found is True
    assert len(res.matched_job_orders) == 1


def test_lookup_vacancy_returns_not_found_for_unknown_job() -> None:
    """Unapproved country/job combination returns found=False."""
    repo = InMemorySafeMigrateRepository()
    res = lookup_vacancy(repo, country="UAE", job_title="Software Architect")
    assert res.found is False


def test_check_fee_flags_overcharge_and_outdated_formula() -> None:
    """Fee above published limit is flagged with outdated formula warning."""
    repo = InMemorySafeMigrateRepository()
    res = check_fee(repo, country="UAE", job_category="Hospitality", amount_lkr=250000.0)
    assert res.status == "above_limit"
    assert res.difference_lkr == 155000.0
    assert res.outdated_warning is True


def test_check_fee_returns_could_not_verify_when_missing() -> None:
    """Missing country/category limit returns could_not_verify."""
    repo = InMemorySafeMigrateRepository()
    res = check_fee(repo, country="Poland", job_category="Factory", amount_lkr=300000.0)
    assert res.status == "could_not_verify"


def test_detect_scam_patterns_flags_personal_account_and_passport() -> None:
    """Known scam indicators produce structured findings."""
    findings = detect_scam_patterns(
        "No experience needed! Send advance payment to personal account via eZ Cash and hand over passport today."
    )
    labels = {f.label for f in findings}
    assert "personal_bank_or_wallet" in labels
    assert "no_experience_high_salary" in labels
    assert "passport_request" in labels
