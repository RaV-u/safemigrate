"""Tests for FastAPI endpoints and automated evaluation runner."""

from pathlib import Path

from fastapi.testclient import TestClient

from carrer_agent.api.app import create_app
from carrer_agent.evals import run_evaluation
from carrer_agent.repositories.sql_repository import SqlSafeMigrateRepository


def test_fastapi_endpoints_end_to_end(tmp_path: Path) -> None:
    """Verify health, agency/fee/full checks, feedback, stats, and WhatsApp webhook."""
    repo = SqlSafeMigrateRepository(database_url=f"sqlite:///{tmp_path / 'api.db'}")
    repo.create_tables()
    repo.seed_if_empty()
    client = TestClient(create_app(repository=repo))

    assert client.get("/health").status_code == 200
    assert client.get("/agencies/ag-001").status_code == 200
    assert client.get("/agencies/unknown").status_code == 404

    ag = client.post("/check/agency", json={"name": "Lanka Horizon", "phone": "0779999999"})
    assert ag.status_code == 200
    assert ag.json()["verdict"]["verdict"] == "High risk, do not pay or sign"
    check_id = ag.json()["check_id"]

    fb = client.post("/feedback", json={"check_id": check_id, "helpful": True})
    assert fb.status_code == 200

    stats = client.get("/admin/stats")
    assert stats.status_code == 200
    assert stats.json()["total_checks"] == 1

    wa = client.post(
        "/webhook/whatsapp",
        json={
            "entry": [
                {
                    "changes": [
                        {"value": {"messages": [{"text": {"body": "My sponsor took my passport!"}}]}}
                    ]
                }
            ]
        },
    )
    assert wa.status_code == 200
    assert wa.json()["result"]["mode"] == "emergency_help"


def test_evaluation_runner_passes_seed_cases() -> None:
    """Verify all seed evaluation cases pass with 100% citation rate."""
    report = run_evaluation()
    assert report.passed_cases == report.total_cases
    assert report.accuracy == 1.0
    assert report.citation_rate == 1.0
