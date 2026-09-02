"""Abstract base interface for LLM provider adapters."""

from abc import ABC, abstractmethod
from typing import Dict, List


class BaseLLMProvider(ABC):
    """Abstract base class for all language model provider integrations."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Name of the LLM provider (e.g., openai, ollama, mock)."""
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Name/version of the language model."""
        pass

    @abstractmethod
    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> str:
        """Generate a chat completion response from message history.

        Args:
            messages: List of message dicts with 'role' and 'content'.
            temperature: Sampling temperature (0.0 for deterministic answers).
            max_tokens: Maximum response tokens.

        Returns:
            Generated text response string.
        """
        pass

    @abstractmethod
    def check_health(self) -> bool:
        """Verify provider availability and connectivity."""
        pass
