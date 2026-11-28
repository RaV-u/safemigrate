"""Tests for contract rule checking, cross-checking, and risk scoring."""

from carrer_agent.models.schemas import (
    AdExtractionResult,
    ContractExtractionResult,
    Finding,
)
from carrer_agent.repositories import InMemorySafeMigrateRepository
from carrer_agent.tools.contract import apply_contract_rules, cross_check_consistency
from carrer_agent.tools.safety import find_contact
from carrer_agent.tools.scoring import calculate_risk_score, create_handoff_summary


def test_apply_contract_rules_catches_passport_clause_and_missing_salary() -> None:
    """Passport retention and missing salary are flagged deterministically."""
    repo = InMemorySafeMigrateRepository()
    contract = ContractExtractionResult(
        country="UAE",
        job_title="Cleaner",
        monthly_salary=None,
        working_hours_per_day=12.0,
        passport_retention_clause=True,
    )
    findings, missing = apply_contract_rules(repo, contract)
    labels = {f.label for f in findings}
    assert missing is True
    assert "salary_missing" in labels
    assert "passport_holding_clause" in labels
    assert "excessive_working_hours" in labels


def test_cross_check_consistency_catches_bait_and_switch() -> None:
    """Mismatched job title and lower contract salary are flagged."""
    ad = AdExtractionResult(job_title="Hotel Supervisor", advertised_salary=2000.0)
    contract = ContractExtractionResult(job_title="General Cleaner", monthly_salary=900.0)
    findings = cross_check_consistency(ad=ad, contract=contract)
    labels = {f.label for f in findings}
    assert "ad_contract_job_mismatch" in labels
    assert "ad_contract_salary_mismatch" in labels


def test_calculate_risk_score_verdicts() -> None:
    """Risk scorer enforces critical overrides, could-not-verify, and bands."""
    clean = calculate_risk_score([], missing_key_data=False)
    assert clean.verdict == "No red flags found"

    unverified = calculate_risk_score([], missing_key_data=True)
    assert unverified.verdict == "Could not verify"

    critical = calculate_risk_score(
        [
            Finding(
                checker="contract_rules",
                label="passport_holding_clause",
                severity="critical",
                points=40,
                evidence_text="Passport held",
                source_url="https://www.slbfe.lk/",
            )
        ],
        missing_key_data=True,
    )
    assert critical.verdict == "High risk, do not pay or sign"
    assert critical.critical_override is True


def test_create_handoff_summary_formats_contacts_and_flags() -> None:
    """Handoff summary includes verdict, agency, flags, and SLBFE 1989."""
    repo = InMemorySafeMigrateRepository()
    verdict = calculate_risk_score(
        [
            Finding(
                checker="agency",
                label="suspended",
                severity="critical",
                points=60,
                evidence_text="Agency license is suspended.",
                source_url="https://www.slbfe.lk/",
            )
        ]
    )
    contacts = find_contact(repo, situation="report_scam")
    summary = create_handoff_summary(
        verdict, contacts, agency_name="Emerald Star", country="UAE"
    )
    assert "High risk, do not pay or sign" in summary.summary_text
    assert "1989" in summary.summary_text
