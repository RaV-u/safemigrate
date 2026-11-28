"""In-memory repository implementation backed by SLBFE seed data."""

from typing import Optional

from carrer_agent.models.schemas import (
    AgencyOwnerEvent,
    AgencyRecord,
    CountryContractRule,
    FeeLimitRecord,
    JobOrderRecord,
    OfficialContact,
)
from carrer_agent.repositories.base import SafeMigrateRepository
from carrer_agent.repositories.seed_data import (
    SEED_AGENCIES,
    SEED_CONTACTS,
    SEED_CONTRACT_RULES,
    SEED_FEE_LIMITS,
    SEED_JOB_ORDERS,
    SEED_OWNER_EVENTS,
)


class InMemorySafeMigrateRepository(SafeMigrateRepository):
    """In-memory repository for local development, ADK prototyping, and tests."""

    def __init__(
        self,
        agencies: Optional[list[AgencyRecord]] = None,
        owner_events: Optional[list[AgencyOwnerEvent]] = None,
        job_orders: Optional[list[JobOrderRecord]] = None,
        fee_limits: Optional[list[FeeLimitRecord]] = None,
        contract_rules: Optional[list[CountryContractRule]] = None,
        contacts: Optional[list[OfficialContact]] = None,
    ) -> None:
        self._agencies = agencies if agencies is not None else list(SEED_AGENCIES)
        self._owner_events = (
            owner_events if owner_events is not None else list(SEED_OWNER_EVENTS)
        )
        self._job_orders = job_orders if job_orders is not None else list(SEED_JOB_ORDERS)
        self._fee_limits = fee_limits if fee_limits is not None else list(SEED_FEE_LIMITS)
        self._contract_rules = (
            contract_rules if contract_rules is not None else list(SEED_CONTRACT_RULES)
        )
        self._contacts = contacts if contacts is not None else list(SEED_CONTACTS)

    def list_agencies(self) -> list[AgencyRecord]:
        return list(self._agencies)

    def get_agency_by_id(self, agency_id: str) -> Optional[AgencyRecord]:
        for agency in self._agencies:
            if agency.id == agency_id:
                return agency
        return None

    def list_owner_events(self) -> list[AgencyOwnerEvent]:
        return list(self._owner_events)

    def list_job_orders(self) -> list[JobOrderRecord]:
        return list(self._job_orders)

    def list_fee_limits(self) -> list[FeeLimitRecord]:
        return list(self._fee_limits)

    def list_contract_rules(self, country: Optional[str] = None) -> list[CountryContractRule]:
        if country is None:
            return list(self._contract_rules)
        target = country.strip().lower()
        return [r for r in self._contract_rules if r.country.strip().lower() == target]

    def list_contacts(self) -> list[OfficialContact]:
        return list(self._contacts)
