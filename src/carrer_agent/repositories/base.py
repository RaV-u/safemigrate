"""Abstract repository interfaces so data sources can be swapped cleanly."""

from abc import ABC, abstractmethod
from typing import Optional

from carrer_agent.models.schemas import (
    AgencyOwnerEvent,
    AgencyRecord,
    CountryContractRule,
    FeeLimitRecord,
    JobOrderRecord,
    OfficialContact,
)


class SafeMigrateRepository(ABC):
    """Interface for accessing SLBFE agencies, job orders, fees, rules, and contacts."""

    @abstractmethod
    def list_agencies(self) -> list[AgencyRecord]:
        """Return all agency records."""

    @abstractmethod
    def get_agency_by_id(self, agency_id: str) -> Optional[AgencyRecord]:
        """Return a single agency record by its ID, or None if not found."""

    @abstractmethod
    def list_owner_events(self) -> list[AgencyOwnerEvent]:
        """Return historical owner/license suspension and cancellation events."""

    @abstractmethod
    def list_job_orders(self) -> list[JobOrderRecord]:
        """Return approved SLBFE job orders."""

    @abstractmethod
    def list_fee_limits(self) -> list[FeeLimitRecord]:
        """Return published maximum recruitment fees."""

    @abstractmethod
    def list_contract_rules(self, country: Optional[str] = None) -> list[CountryContractRule]:
        """Return contract rules, optionally filtered by destination country."""

    @abstractmethod
    def list_contacts(self) -> list[OfficialContact]:
        """Return verified official escalation contacts."""
