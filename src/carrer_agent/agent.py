"""SafeMigrate Google ADK root agent entry point."""

from carrer_agent.agents.coordinator import get_default_coordinator
from carrer_agent.model_router import (
    fallback_on_model_error as mistral_fallback_on_model_error,
    get_fallback_candidates as _get_fallback_candidates,
    select_primary_model,
)

root_agent = get_default_coordinator()

__all__ = [
    "_get_fallback_candidates",
    "mistral_fallback_on_model_error",
    "root_agent",
    "select_primary_model",
]
