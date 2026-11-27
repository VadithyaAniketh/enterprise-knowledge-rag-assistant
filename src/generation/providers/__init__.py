"""LLM provider adapters and provider factory."""

from typing import Optional
from src.core.config import LLMSettings, get_settings
from src.generation.providers.base import BaseLLMProvider
from src.generation.providers.mock_provider import MockLLMProvider
from src.generation.providers.openai_provider import OpenAIProvider


def get_llm_provider(settings: Optional[LLMSettings] = None) -> BaseLLMProvider:
    """Factory creating configured LLM provider adapter."""
    llm_settings = settings or get_settings().llm
    provider_name = llm_settings.provider.lower().strip()

    if provider_name in ("gemini", "groq", "openai", "azure", "ollama", "localai", "vllm"):
        return OpenAIProvider(settings=llm_settings)
    elif provider_name == "mock":
        return MockLLMProvider(model_name=llm_settings.model)
    else:
        # Fallback to OpenAI-compatible provider
        return OpenAIProvider(settings=llm_settings)


__all__ = [
    "BaseLLMProvider",
    "OpenAIProvider",
    "MockLLMProvider",
    "get_llm_provider",
]
