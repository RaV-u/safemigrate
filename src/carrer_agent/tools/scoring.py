"""Fixed-rule risk scoring and privacy-safe SLBFE handoff summary."""

from typing import Optional

from carrer_agent.models.schemas import (
    Finding,
    HandoffSummary,
    OfficialContact,
    RiskVerdict,
    VerdictLabel,
)


def calculate_risk_score(
    findings: list[Finding],
    missing_key_data: bool = False,
) -> RiskVerdict:
    """Compute a deterministic risk verdict from fixed scoring rules.

    Verdict rules:
    - Any critical finding (e.g. suspended agency, passport retention, clone phone):
      forces 'High risk, do not pay or sign'.
    - Missing key data (when not already overridden by a critical finding):
      returns 'Could not verify'.
    - Score >= 50: 'High risk, do not pay or sign'
    - Score 20-49: 'Check these points'
    - Score 0-19:  'No red flags found' (never 'safe')

    Args:
        findings: All findings collected from deterministic checkers.
        missing_key_data: Whether critical verification data was missing/unreadable.

    Returns:
        RiskVerdict with score, verdict label, and ordered findings.
    """
    total_score = sum(f.points for f in findings)
    has_critical = any(f.severity == "critical" for f in findings)

    verdict: VerdictLabel
    if has_critical or total_score >= 50:
        verdict = "High risk, do not pay or sign"
    elif missing_key_data:
        verdict = "Could not verify"
    elif total_score >= 20:
        verdict = "Check these points"
    else:
        verdict = "No red flags found"

    return RiskVerdict(
        verdict=verdict,
        score=total_score,
        critical_override=has_critical,
        missing_key_data=missing_key_data,
        findings=findings,
    )


def create_handoff_summary(
    verdict: RiskVerdict,
    contacts: list[OfficialContact],
    agency_name: Optional[str] = None,
    country: Optional[str] = None,
) -> HandoffSummary:
    """Build a short, privacy-safe summary for SLBFE 1989 or NGO escalation.

    Never includes passport numbers, NICs, or worker personal identity.

    Args:
        verdict: Final RiskVerdict from calculate_risk_score.
        contacts: Recommended OfficialContact records from find_contact.
        agency_name: Optional agency name checked.
        country: Optional destination country.

    Returns:
        HandoffSummary ready to share with SLBFE 1989 or an advisor.
    """
    key_red_flags = [f.evidence_text for f in verdict.findings if f.severity in ("high", "critical", "warning")]
    contact_lines = [f"{c.body}: {c.phone}" for c in contacts]

    lines = [
        f"SafeMigrate Check Summary — Verdict: {verdict.verdict} (Risk Score: {verdict.score})",
    ]
    if agency_name:
        lines.append(f"Agency checked: {agency_name}")
    if country:
        lines.append(f"Destination: {country}")
    if key_red_flags:
        lines.append("Key points:")
        lines.extend(f"- {flag}" for flag in key_red_flags[:5])
    if contact_lines:
        lines.append("Official contacts:")
        lines.extend(f"- {line}" for line in contact_lines)

    return HandoffSummary(
        verdict=verdict.verdict,
        score=verdict.score,
        agency_name=agency_name,
        country=country,
        key_red_flags=key_red_flags,
        recommended_contacts=contacts,
        summary_text="\n".join(lines),
    )
