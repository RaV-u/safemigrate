"""A2A (Agent-to-Agent) ASGI servers for SafeMigrate services."""

from google.adk.a2a.utils.agent_to_a2a import to_a2a

from carrer_agent.agents.coordinator import build_coordinator_agent
from carrer_agent.agents.specialists import create_agency_vacancy_agent

# Standalone A2A server for external NGOs / partner bots querying SLBFE agency & fee checks.
agency_a2a_app = to_a2a(create_agency_vacancy_agent(), host="0.0.0.0", port=8001)

# Full SafeMigrate A2A server exposing the multi-agent coordinator.
safemigrate_a2a_app = to_a2a(build_coordinator_agent(), host="0.0.0.0", port=8002)
