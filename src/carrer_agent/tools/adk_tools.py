"""Google ADK tool wrappers around SafeMigrate's deterministic checkers.

Each function accepts plain JSON-serializable arguments and returns a dict so
Gemini via Google ADK can invoke them reliably without hallucinating facts.
"""

from typing import Optional

from carrer_agent.models.schemas import ContractExtractionResult, Finding
from carrer_agent.repositories import InMemorySafeMigrateRepository, SafeMigrateRepository
from carrer_agent.tools.agency import check_license_validity, lookup_agency
from carrer_agent.tools.contract import apply_contract_rules
from carrer_agent.tools.safety import detect_emergency_signal, find_contact
from carrer_agent.tools.scoring import calculate_risk_score, create_handoff_summary
from carrer_agent.tools.vacancy_fee import (
    check_fee,
    detect_scam_patterns,
    lookup_vacancy,
)

_DEFAULT_REPO: SafeMigrateRepository = InMemorySafeMigrateRepository()


def check_emergency_signal_tool(message_text: str, language: str = "en") -> dict:
    """Check if a worker message indicates an urgent emergency abroad.

    Call this FIRST on every user message. If is_emergency is True, skip normal
    intake and immediately provide official emergency contacts.

    Args:
        message_text: The worker's message text.
        language: Language code ('si', 'ta', or 'en').

    Returns:
        Dict with is_emergency, situation_type, and matched_signals.
    """
    lang = language if language in ("si", "ta", "en") else "en"
    return detect_emergency_signal(message_text, language=lang).model_dump()


def lookup_agency_tool(
    name: Optional[str] = None,
    phone: Optional[str] = None,
    address: Optional[str] = None,
) -> dict:
    """Look up a recruitment agency in the official SLBFE dataset.

    Args:
        name: Agency name (supports typos, Sinhala/Tamil aliases).
        phone: Agency phone number.
        address: Optional agency address.

    Returns:
        Dict with match_status, official_name, license_no, status,
        phone_mismatch (clone detection), owner_overlap_warning, and source_url.
    """
    return lookup_agency(_DEFAULT_REPO, name=name, phone=phone, address=address).model_dump(
        mode="json"
    )


def check_license_validity_tool(agency_id: str) -> dict:
    """Check whether a matched agency's SLBFE license is active, expired, or suspended.

    Args:
        agency_id: The agency_id returned by lookup_agency_tool.

    Returns:
        Dict with status, issued_on, expires_on, days_until_expiry, and source_url.
    """
    res = check_license_validity(_DEFAULT_REPO, agency_id=agency_id)
    if res is None:
        return {"found": False, "agency_id": agency_id}
    return {"found": True, **res.model_dump(mode="json")}


def lookup_vacancy_tool(
    country: str,
    job_title: str,
    employer: Optional[str] = None,
    agency_id: Optional[str] = None,
) -> dict:
    """Check if an advertised job matches an approved SLBFE job order.

    Args:
        country: Destination country (e.g., 'UAE', 'Saudi Arabia', 'Qatar', 'Kuwait').
        job_title: Advertised job title or category.
        employer: Optional foreign employer name.
        agency_id: Optional matched SLBFE agency ID.

    Returns:
        Dict with found flag, matched_job_orders, source_url, and last_updated.
    """
    return lookup_vacancy(
        _DEFAULT_REPO,
        country=country,
        job_title=job_title,
        employer=employer,
        agency_id=agency_id,
    ).model_dump(mode="json")


def check_fee_tool(country: str, job_category: str, amount_lkr: float) -> dict:
    """Compare a demanded recruitment fee against the published SLBFE maximum.

    Args:
        country: Destination country.
        job_category: Job category (e.g., 'Hospitality', 'Construction', 'Domestic Work').
        amount_lkr: Fee demanded from the worker in Sri Lankan Rupees (LKR).

    Returns:
        Dict with status ('within_limit', 'above_limit', 'could_not_verify'),
        max_fee_lkr, difference_lkr, effective_date, outdated_warning, and source_url.
    """
    return check_fee(
        _DEFAULT_REPO,
        country=country,
        job_category=job_category,
        amount_lkr=amount_lkr,
    ).model_dump(mode="json")


def detect_scam_patterns_tool(text: str) -> dict:
    """Scan job ad or chat text for known recruitment scam patterns.

    Args:
        text: Raw advertisement or chat text.

    Returns:
        Dict with findings list containing label, severity, points, and evidence_text.
    """
    findings = detect_scam_patterns(text)
    return {"findings": [f.model_dump(mode="json") for f in findings]}


def check_contract_terms_tool(
    country: Optional[str] = None,
    job_title: Optional[str] = None,
    monthly_salary: Optional[float] = None,
    working_hours_per_day: Optional[float] = None,
    passport_retention_clause: Optional[bool] = None,
    salary_deductions: Optional[str] = None,
    unreadable_pages: Optional[list[int]] = None,
) -> dict:
    """Evaluate extracted contract terms against country labour rules.

    Args:
        country: Destination country.
        job_title: Job title stated in the contract.
        monthly_salary: Monthly salary amount (None if missing/unreadable).
        working_hours_per_day: Daily working hours.
        passport_retention_clause: True if contract allows holding the passport.
        salary_deductions: Description of any salary deductions.
        unreadable_pages: List of page numbers that were too blurry to read.

    Returns:
        Dict with findings list and missing_key_data flag.
    """
    contract = ContractExtractionResult(
        country=country,
        job_title=job_title,
        monthly_salary=monthly_salary,
        working_hours_per_day=working_hours_per_day,
        passport_retention_clause=passport_retention_clause,
        salary_deductions=salary_deductions,
        unreadable_pages=unreadable_pages or [],
    )
    findings, missing = apply_contract_rules(_DEFAULT_REPO, contract, country=country)
    return {
        "missing_key_data": missing,
        "findings": [f.model_dump(mode="json") for f in findings],
    }


def calculate_risk_score_tool(
    findings: list[dict],
    missing_key_data: bool = False,
) -> dict:
    """Compute the final deterministic verdict from collected findings.

    Args:
        findings: List of finding dicts returned by the checker tools.
        missing_key_data: True if critical fields could not be verified.

    Returns:
        Dict with verdict, score, critical_override, and findings.
    """
    parsed = [Finding.model_validate(item) for item in findings]
    return calculate_risk_score(parsed, missing_key_data=missing_key_data).model_dump(
        mode="json"
    )


def find_contact_tool(situation: str, location: Optional[str] = None) -> dict:
    """Return verified official contacts (SLBFE 1989, embassies, CID).

    Args:
        situation: Situation key such as 'verify_agency', 'report_scam',
            'passport_held_abroad', or 'abroad_distress'.
        location: Optional destination country.

    Returns:
        Dict with list of verified official contacts.
    """
    contacts = find_contact(_DEFAULT_REPO, situation=situation, location=location)
    return {"contacts": [c.model_dump(mode="json") for c in contacts]}


def create_handoff_summary_tool(
    verdict_dict: dict,
    situation: str = "report_scam",
    agency_name: Optional[str] = None,
    country: Optional[str] = None,
) -> dict:
    """Create a privacy-safe handoff summary for SLBFE 1989 or NGO advisors.

    Args:
        verdict_dict: Result dict from calculate_risk_score_tool.
        situation: Situation key for selecting official contacts.
        agency_name: Optional agency name checked.
        country: Optional destination country.

    Returns:
        Dict with summary_text and recommended_contacts.
    """
    from carrer_agent.models.schemas import RiskVerdict

    verdict = RiskVerdict.model_validate(verdict_dict)
    contacts = find_contact(_DEFAULT_REPO, situation=situation, location=country)
    summary = create_handoff_summary(
        verdict=verdict,
        contacts=contacts,
        agency_name=agency_name,
        country=country,
    )
    return summary.model_dump(mode="json")
