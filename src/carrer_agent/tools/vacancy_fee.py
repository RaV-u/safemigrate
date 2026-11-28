"""Deterministic vacancy lookup, fee-limit comparison, and scam pattern rules."""

import re
from typing import Optional

from rapidfuzz import fuzz

from carrer_agent.models.schemas import (
    AdExtractionResult,
    FeeCheckResult,
    Finding,
    VacancyLookupResult,
)
from carrer_agent.repositories.base import SafeMigrateRepository

_SCAM_RULES: list[tuple[str, str, int, list[str]]] = [
    (
        "payment_before_job_order",
        "Requests upfront payment before showing an official SLBFE job order.",
        25,
        [
            "pay first",
            "advance payment",
            "deposit today",
            "pay before",
            "registration fee first",
            "මුදල් ගෙවන්න",
        ],
    ),
    (
        "personal_bank_or_wallet",
        "Asks for payment to a personal bank account or mobile wallet (e.g., eZ Cash / mCash).",
        30,
        [
            "personal account",
            "ez cash",
            "ezcash",
            "mcash",
            "personal bank",
            "frimi",
        ],
    ),
    (
        "no_experience_high_salary",
        "Promises unrealistically high salary with no experience required.",
        20,
        [
            "no experience needed",
            "no experience required",
            "very high salary",
            "guaranteed visa",
            "100% visa",
        ],
    ),
    (
        "urgency_pressure",
        "Pressures the applicant to decide or pay immediately.",
        15,
        [
            "last chance",
            "only today",
            "limited seats today",
            "pay immediately",
            "urgent today",
        ],
    ),
    (
        "passport_request",
        "Requests handing over the original passport before verified approval.",
        40,
        [
            "hand over passport",
            "send original passport",
            "give your passport",
            "keep your passport",
        ],
    ),
]


def lookup_vacancy(
    repository: SafeMigrateRepository,
    country: str,
    job_title: str,
    employer: Optional[str] = None,
    agency_id: Optional[str] = None,
) -> VacancyLookupResult:
    """Match an advertised job against approved SLBFE job orders.

    Args:
        repository: Data repository containing approved job orders.
        country: Destination country (e.g., 'UAE', 'Saudi Arabia').
        job_title: Advertised job title or category.
        employer: Optional foreign employer name.
        agency_id: Optional matched SLBFE agency ID.

    Returns:
        VacancyLookupResult with matching job orders and source citation.
    """
    target_country = country.strip().lower()
    target_job = job_title.strip().lower()
    target_employer = employer.strip().lower() if employer else None

    matches = []
    for order in repository.list_job_orders():
        if order.country.strip().lower() != target_country:
            continue
        if agency_id and order.agency_id != agency_id:
            continue

        job_score = fuzz.partial_ratio(target_job, order.job_category.strip().lower())
        if job_score < 70:
            continue

        if target_employer:
            emp_score = fuzz.WRatio(target_employer, order.foreign_employer.strip().lower())
            if emp_score < 65:
                continue

        matches.append(order)

    if not matches:
        return VacancyLookupResult(found=False)

    return VacancyLookupResult(
        found=True,
        matched_job_orders=matches,
        source_url=matches[0].source_url,
        last_updated=matches[0].last_updated,
    )


def check_fee(
    repository: SafeMigrateRepository,
    country: str,
    job_category: str,
    amount_lkr: float,
) -> FeeCheckResult:
    """Compare a demanded recruitment fee against the published SLBFE maximum.

    Args:
        repository: Data repository containing published fee limits.
        country: Destination country.
        job_category: Job category (e.g., 'Hospitality', 'Domestic Work').
        amount_lkr: Fee demanded from the worker in Sri Lankan Rupees (LKR).

    Returns:
        FeeCheckResult with comparison status, effective date, and outdated warning.
    """
    target_country = country.strip().lower()
    target_job = job_category.strip().lower()

    best_limit = None
    best_score = 0.0
    for limit in repository.list_fee_limits():
        if limit.country.strip().lower() != target_country:
            continue
        score = fuzz.WRatio(target_job, limit.job_category.strip().lower())
        if score > best_score:
            best_score = score
            best_limit = limit

    if best_limit is None or best_score < 70.0:
        return FeeCheckResult(status="could_not_verify", demanded_lkr=amount_lkr)

    difference = amount_lkr - best_limit.max_fee_lkr
    status = "above_limit" if difference > 0 else "within_limit"
    outdated_warning = best_limit.effective_date.year <= 2005

    return FeeCheckResult(
        status=status,
        max_fee_lkr=best_limit.max_fee_lkr,
        demanded_lkr=amount_lkr,
        difference_lkr=difference,
        effective_date=best_limit.effective_date,
        outdated_warning=outdated_warning,
        source_url=best_limit.source_url,
    )


def detect_scam_patterns(
    text: str,
    ad_fields: Optional[AdExtractionResult] = None,
) -> list[Finding]:
    """Scan job ad or chat text for rule-based recruitment scam patterns.

    Args:
        text: Raw ad or chat message text.
        ad_fields: Optional structured ad extraction result.

    Returns:
        List of Finding objects for every matched scam pattern.
    """
    findings: list[Finding] = []
    combined_text = text.strip().lower()
    if ad_fields and ad_fields.raw_text:
        combined_text = f"{combined_text}\n{ad_fields.raw_text.lower()}"

    for label, description, points, keywords in _SCAM_RULES:
        matched = [kw for kw in keywords if kw in combined_text]
        if matched:
            severity = "critical" if label == "passport_request" else "high"
            findings.append(
                Finding(
                    checker="scam_patterns",
                    label=label,
                    severity=severity,
                    points=points,
                    evidence_text=f"{description} (matched: {', '.join(matched)})",
                    source_url="https://www.slbfe.lk/complaint-management/",
                )
            )

    # Check WhatsApp/Facebook-only contact without agency name or license number.
    if ad_fields is not None:
        if not ad_fields.agency_name and not ad_fields.license_no:
            findings.append(
                Finding(
                    checker="scam_patterns",
                    label="missing_agency_and_license",
                    severity="warning",
                    points=15,
                    evidence_text="Advertisement does not state an agency name or SLBFE license number.",
                    source_url="https://www.slbfe.lk/licensed-recruitment-agencies-in-sri-lanka",
                )
            )
    elif re.search(r"\b(whatsapp|inbox|dm)\b", combined_text) and "license" not in combined_text:
        findings.append(
            Finding(
                checker="scam_patterns",
                label="inbox_only_no_license",
                severity="warning",
                points=15,
                evidence_text="Contact is via inbox/WhatsApp only with no SLBFE license mentioned.",
                source_url="https://www.slbfe.lk/licensed-recruitment-agencies-in-sri-lanka",
            )
        )

    return findings
