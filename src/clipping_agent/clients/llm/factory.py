from functools import lru_cache

from clipping_agent.clients.llm.anthropic_llm import AnthropicLLM
from clipping_agent.clients.llm.base import LLM
from clipping_agent.config import get_settings


@lru_cache
def get_llm() -> LLM:
    """The one place that decides which LLM backend the app uses."""
    settings = get_settings()
    # an empty ANTHROPIC_API_KEY= line counts as "not set"
    api_key = settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None
    api_key = api_key or None
    return AnthropicLLM(model=settings.llm_model, effort=settings.llm_effort, api_key=api_key)
