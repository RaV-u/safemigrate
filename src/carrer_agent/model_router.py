"""Multi-provider free-tier model selection and automatic rate-limit fallback."""

import os
from typing import Any, Optional, Union

from dotenv import load_dotenv
from google.adk.agents.context import Context
from google.adk.models.lite_llm import LiteLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse

load_dotenv()


def is_rate_limit_or_quota_error(error: Exception) -> bool:
    """Return True if an exception looks like a rate-limit, TPM, or quota error."""
    msg = f"{type(error).__name__}: {error}".lower()
    return any(
        token in msg
        for token in (
            "429",
            "rate limit",
            "ratelimit",
            "rate_limit_exceeded",
            "resource_exhausted",
            "resourceexhausted",
            "quota",
            "tokens per minute",
        )
    )


def get_fallback_candidates(exclude_model: Optional[str] = None) -> list[str]:
    """Build ordered fallback model list across configured free-tier providers."""
    candidates: list[str] = []

    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key and groq_key != "your-groq-api-key-here":
        candidates.extend(
            [
                os.getenv("SAFEMIGRATE_GROQ_MODEL", "groq/openai/gpt-oss-20b"),
                "groq/qwen/qwen3.8-27b",
                "groq/openai/gpt-oss-120b",
            ]
        )

    mistral_key = os.getenv("MISTRAL_API_KEY", "").strip()
    if mistral_key and mistral_key != "your-mistral-api-key-here":
        candidates.append(
            os.getenv("SAFEMIGRATE_MISTRAL_MODEL", "mistral/mistral-small-latest")
        )

    seen: set[str] = set()
    ordered: list[str] = []
    for model_name in candidates:
        if model_name and model_name != exclude_model and model_name not in seen:
            seen.add(model_name)
            ordered.append(model_name)
    return ordered


def select_primary_model() -> Union[str, LiteLlm]:
    """Select Gemini by default, or Groq/Mistral via LiteLlm if configured/preferred."""
    provider = os.getenv("SAFEMIGRATE_PROVIDER", "").strip().lower()
    has_google = bool(os.getenv("GOOGLE_API_KEY", "").strip())
    has_groq = bool(os.getenv("GROQ_API_KEY", "").strip())
    has_mistral = bool(os.getenv("MISTRAL_API_KEY", "").strip())

    if provider == "groq" or (not has_google and has_groq):
        groq_model = os.getenv("SAFEMIGRATE_GROQ_MODEL", "groq/openai/gpt-oss-20b")
        return LiteLlm(model=groq_model)

    if provider == "mistral" or (not has_google and has_mistral):
        mistral_model = os.getenv("SAFEMIGRATE_MISTRAL_MODEL", "mistral/mistral-small-latest")
        return LiteLlm(model=mistral_model)

    return os.getenv("SAFEMIGRATE_MODEL", "gemini-2.5-flash")


async def fallback_on_model_error(
    callback_context: Context,
    llm_request: LlmRequest,
    error: Exception,
    fallback_llm: Optional[Any] = None,
) -> Optional[LlmResponse]:
    """Rotate across free-tier fallback models on rate limits."""
    _ = callback_context
    if not is_rate_limit_or_quota_error(error):
        return None

    if fallback_llm is not None:
        fallback_request = llm_request.model_copy(update={"model": llm_request.model})
        async for response in fallback_llm.generate_content_async(fallback_request, stream=False):
            return response
        return None

    failed_model = getattr(llm_request, "model", None)
    for model_name in get_fallback_candidates(exclude_model=failed_model):
        try:
            candidate_llm = LiteLlm(model=model_name)
            fallback_request = llm_request.model_copy(update={"model": model_name})
            async for response in candidate_llm.generate_content_async(
                fallback_request, stream=False
            ):
                return response
        except Exception:
            continue

    return None
