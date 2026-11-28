"""Tests for SafeMigrate foundation models and seed repository."""

from carrer_agent.repositories import InMemorySafeMigrateRepository


def test_seed_repository_loads_data() -> None:
    """Verify the in-memory repository exposes all seeded SLBFE datasets."""
    repo = InMemorySafeMigrateRepository()

    agencies = repo.list_agencies()
    assert len(agencies) >= 5
    assert repo.get_agency_by_id("ag-001") is not None
    assert repo.get_agency_by_id("missing-id") is None

    assert len(repo.list_job_orders()) >= 3
    assert len(repo.list_fee_limits()) >= 4
    assert len(repo.list_contract_rules("UAE")) >= 1
    assert len(repo.list_contacts()) >= 3
