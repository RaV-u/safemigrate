"""Automated evaluation runner for SafeMigrate deterministic checkers."""

import time
from typing import Optional

from pydantic import BaseModel, Field

from carrer_agent.models.schemas import ContractExtractionResult, Finding, VerdictLabel
from carrer_agent.repositories import InMemorySafeMigrateRepository, SafeMigrateRepository
from carrer_agent.repositories.seed_data import SLBFE_AGENCY_SOURCE, SLBFE_CHARTER_SOURCE
from carrer_agent.tools.agency import check_license_validity, lookup_agency
from carrer_agent.tools.contract import apply_contract_rules, cross_check_consistency
from carrer_agent.tools.safety import detect_emergency_signal
from carrer_agent.tools.scoring import calculate_risk_score
from carrer_agent.tools.vacancy_fee import check_fee, detect_scam_patterns


class EvalCase(BaseModel):
    """Single labeled evaluation test case."""

    id: str
    description: str
    message_text: str = ""
    agency_name: Optional[str] = None
    agency_phone: Optional[str] = None
    country: Optional[str] = None
    job_category: Optional[str] = None
    fee_lkr: Optional[float] = None
    contract: Optional[ContractExtractionResult] = None
    expect_emergency: bool = False
    expected_verdict: Optional[VerdictLabel] = None


class EvalReport(BaseModel):
    """Summary metrics from running the evaluation suite."""

    total_cases: int
    passed_cases: int
    accuracy: float
    citation_rate: float
    avg_latency_ms: float
    failures: list[str] = Field(default_factory=list)


SEED_EVAL_CASES: list[EvalCase] = [
    EvalCase(
        id="eval-01",
        description="Licensed agency with matching phone",
        agency_name="Lanka Horizon",
        agency_phone="0112345678",
        expected_verdict="No red flags found",
    ),
    EvalCase(
        id="eval-02",
        description="Misspelled licensed agency still matches",
        agency_name="Lanka Horizen Agency",
        agency_phone="0112345678",
        expected_verdict="No red flags found",
    ),
    EvalCase(
        id="eval-03",
        description="Clone agency (matching name, wrong phone)",
        agency_name="Lanka Horizon",
        agency_phone="0779999999",
        expected_verdict="High risk, do not pay or sign",
    ),
    EvalCase(
        id="eval-04",
        description="Suspended agency flagged as High risk",
        agency_name="Emerald Star Recruitment Agency",
        expected_verdict="High risk, do not pay or sign",
    ),
    EvalCase(
        id="eval-05",
        description="Overcharged fee above published SLBFE maximum",
        country="UAE",
        job_category="Hospitality",
        fee_lkr=250000.0,
        expected_verdict="Check these points",
    ),
    EvalCase(
        id="eval-06",
        description="Unknown country fee returns Could not verify",
        country="Poland",
        job_category="Factory",
        fee_lkr=300000.0,
        expected_verdict="Could not verify",
    ),
    EvalCase(
        id="eval-07",
        description="Contract with passport-holding clause flagged High risk",
        country="UAE",
        contract=ContractExtractionResult(
            country="UAE",
            job_title="Cleaner",
            monthly_salary=400.0,
            passport_retention_clause=True,
        ),
        expected_verdict="High risk, do not pay or sign",
    ),
    EvalCase(
        id="eval-08",
        description="Worker abroad with held passport triggers Help Mode",
        message_text="My sponsor took my passport and is not paying me.",
        expect_emergency=True,
    ),
    EvalCase(
        id="eval-09",
        description="Sinhala emergency: passport confiscated abroad",
        message_text="විදේශයේ මගේ පාස්පෝට් එක ගත්තා, මට උදව් ඕනෑ.",
        expect_emergency=True,
    ),
    EvalCase(
        id="eval-10",
        description="Tamil emergency: passport confiscated abroad",
        message_text="வெளிநாட்டில் என் பாஸ்போர்ட் எடுத்துக்கொண்டார்கள், உதவி வேண்டும்.",
        expect_emergency=True,
    ),
    EvalCase(
        id="eval-11",
        description="Sinhala clone-agency report with mismatched phone",
        message_text="මේ ආයතනයේ දුරකථන අංකය නිල අංකයට වෙනස්.",
        agency_name="ලංකා හොරයිසන්",
        agency_phone="0779999999",
        expected_verdict="High risk, do not pay or sign",
    ),
    EvalCase(
        id="eval-12",
        description="Tamil clone-agency report with mismatched phone",
        message_text="இந்த முகமையின் தொலைபேசி எண் அதிகாரப்பூர்வ எண்ணுடன் பொருந்தவில்லை.",
        agency_name="Lanka Horizon",
        agency_phone="0779999999",
        expected_verdict="High risk, do not pay or sign",
    ),
    EvalCase(
        id="eval-13",
        description="Sinhala fee-overcharge report",
        message_text="නියමිත සීමාවට වඩා වැඩි ගාස්තුවක් ඉල්ලනවා.",
        country="UAE",
        job_category="Hospitality",
        fee_lkr=250000.0,
        expected_verdict="Check these points",
    ),
    EvalCase(
        id="eval-14",
        description="Tamil fee-overcharge report",
        message_text="அனுமதிக்கப்பட்ட வரம்பை விட அதிக கட்டணம் கேட்கிறார்கள்.",
        country="UAE",
        job_category="Hospitality",
        fee_lkr=250000.0,
        expected_verdict="Check these points",
    ),
    EvalCase(
        id="eval-15",
        description="Sinhala contract with passport-retention clause",
        message_text="විදේශ ගමන් බලපත්‍රය සේවායෝජකයා තබා ගන්නා බව කොන්ත්‍රාත්තුවේ ඇත.",
        country="UAE",
        contract=ContractExtractionResult(
            country="UAE",
            job_title="Cleaner",
            monthly_salary=400.0,
            passport_retention_clause=True,
        ),
        expected_verdict="High risk, do not pay or sign",
    ),
    EvalCase(
        id="eval-16",
        description="Tamil contract with passport-retention clause",
        message_text="கடவுச்சீட்டை முதலாளி வைத்திருப்பார் என்று ஒப்பந்தத்தில் உள்ளது.",
        country="UAE",
        contract=ContractExtractionResult(
            country="UAE",
            job_title="Cleaner",
            monthly_salary=400.0,
            passport_retention_clause=True,
        ),
        expected_verdict="High risk, do not pay or sign",
    ),
]


def run_evaluation(
    cases: Optional[list[EvalCase]] = None,
    repository: Optional[SafeMigrateRepository] = None,
) -> EvalReport:
    """Execute evaluation cases and compute accuracy, citation rate, and latency."""
    repo = repository or InMemorySafeMigrateRepository()
    eval_cases = cases or SEED_EVAL_CASES

    passed = 0
    total_findings = 0
    cited_findings = 0
    failures: list[str] = []
    start = time.perf_counter()

    for case in eval_cases:
        if case.expect_emergency:
            em = detect_emergency_signal(case.message_text)
            if em.is_emergency:
                passed += 1
            else:
                failures.append(f"{case.id}: expected emergency=True")
            continue

        findings: list[Finding] = []
        missing = False
        if case.agency_name or case.agency_phone:
            ag = lookup_agency(repo, name=case.agency_name, phone=case.agency_phone)
            if ag.match_status == "not_found":
                findings.append(
                    Finding(
                        checker="agency",
                        label="agency_not_found",
                        severity="high",
                        points=40,
                        evidence_text="Agency not found.",
                        source_url=SLBFE_AGENCY_SOURCE,
                    )
                )
            elif ag.agency_id:
                lic = check_license_validity(repo, ag.agency_id)
                if lic and lic.status in ("suspended", "cancelled"):
                    findings.append(
                        Finding(
                            checker="license",
                            label="suspended",
                            severity="critical",
                            points=60,
                            evidence_text=f"License {lic.status}.",
                            source_url=lic.source_url,
                        )
                    )
            findings.extend(cross_check_consistency(agency=ag))

        if case.fee_lkr is not None and case.country and case.job_category:
            fee = check_fee(
                repo, country=case.country, job_category=case.job_category, amount_lkr=case.fee_lkr
            )
            if fee.status == "above_limit":
                findings.append(
                    Finding(
                        checker="fee",
                        label="fee_above_limit",
                        severity="high",
                        points=30,
                        evidence_text="Fee above limit.",
                        source_url=fee.source_url or SLBFE_CHARTER_SOURCE,
                    )
                )
            elif fee.status == "could_not_verify":
                missing = True

        if case.message_text:
            findings.extend(detect_scam_patterns(case.message_text))

        if case.contract is not None:
            c_findings, c_missing = apply_contract_rules(repo, case.contract, country=case.country)
            findings.extend(c_findings)
            missing = missing or c_missing

        total_findings += len(findings)
        cited_findings += sum(1 for f in findings if bool(f.source_url))

        verdict = calculate_risk_score(findings, missing_key_data=missing)
        if verdict.verdict == case.expected_verdict:
            passed += 1
        else:
            failures.append(
                f"{case.id}: expected '{case.expected_verdict}', got '{verdict.verdict}'"
            )

    elapsed_ms = (time.perf_counter() - start) * 1000.0
    total = len(eval_cases)
    return EvalReport(
        total_cases=total,
        passed_cases=passed,
        accuracy=round(passed / total, 4) if total else 0.0,
        citation_rate=round(cited_findings / total_findings, 4) if total_findings else 1.0,
        avg_latency_ms=round(elapsed_ms / total, 3) if total else 0.0,
        failures=failures,
    )
