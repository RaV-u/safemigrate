"""Tests for the Google ADK root_agent and ADK tool wrappers."""

from carrer_agent.agent import root_agent
from carrer_agent.tools.adk_tools import (
    calculate_risk_score_tool,
    check_emergency_signal_tool,
    check_fee_tool,
    lookup_agency_tool,
)


def test_root_agent_registers_all_safemigrate_tools() -> None:
    """Verify the Google ADK Agent is configured with all SafeMigrate tools."""
    assert root_agent.name == "safemigrate_checker"
    assert len(root_agent.tools) == 10


def test_adk_tool_wrappers_return_json_dicts() -> None:
    """Verify ADK tool wrappers return clean JSON-serializable dicts and findings."""
    emergency = check_emergency_signal_tool("Help, they took my passport!")
    assert emergency["is_emergency"] is True

    agency = lookup_agency_tool(name="Lanka Horizon", phone="0112345678")
    assert agency["agency_id"] == "ag-001"
    assert agency["findings"] == []

    missing_agency = lookup_agency_tool(name="asliya wide")
    assert missing_agency["match_status"] == "not_found"
    assert len(missing_agency["findings"]) == 1

    fee = check_fee_tool(country="UAE", job_category="Hospitality", amount_lkr=90000.0)
    assert fee["status"] == "within_limit"

    verdict = calculate_risk_score_tool(
        findings=missing_agency["findings"],
        missing_key_data=False,
    )
    assert verdict["verdict"] == "Check these points"
    assert verdict["score"] == 40


def test_calculate_risk_score_tool_coerces_partial_llm_finding() -> None:
    """Verify partial/messy LLM-constructed findings do not raise ValidationError."""
    verdict = calculate_risk_score_tool(
        findings=[
            {
                "severity": "High",
                "points": ["The agency 'asliya wide' was not found."],
                "label": "not_found",
            }
        ]
    )
    assert verdict["findings"][0]["severity"] == "high"
    assert verdict["findings"][0]["checker"] == "general"
