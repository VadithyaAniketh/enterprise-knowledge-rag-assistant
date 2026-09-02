"""OpenAI and OpenAI-compatible API provider adapter (Ollama, LocalAI, vLLM, Azure)."""

from typing import Dict, List, Optional
import httpx

from src.core.config import LLMSettings, get_settings
from src.core.exceptions import GenerationError
from src.core.logging import setup_logging
from src.generation.providers.base import BaseLLMProvider

logger = setup_logging()


class OpenAIProvider(BaseLLMProvider):
    """Integrates with OpenAI chat completions and OpenAI-compatible endpoints."""

    def __init__(self, settings: Optional[LLMSettings] = None) -> None:
        """Initialize OpenAI provider with settings."""
        self.settings = settings or get_settings().llm
        self._api_key = self.settings.api_key or ""
        self._model = self.settings.model
        default_base = "http://localhost:11434/v1" if self.settings.provider.lower() == "ollama" else "https://api.openai.com/v1"
        self._base_url = (self.settings.api_base or default_base).rstrip("/")
        self._timeout = 120.0

    @property
    def provider_name(self) -> str:
        """Return provider identifier."""
        return self.settings.provider

    @property
    def model_name(self) -> str:
        """Return configured model name."""
        return self._model

    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> str:
        """Execute chat completion request over HTTP."""
        if not messages:
            return ""

        url = f"{self._base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
        }
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        payload = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.post(url, headers=headers, json=payload)

            if response.status_code != 200:
                err_msg = f"LLM API error ({response.status_code}): {response.text[:200]}"
                logger.error("OpenAI provider error: %s", err_msg)
                raise GenerationError(err_msg)

            data = response.json()
            choices = data.get("choices", [])
            if not choices:
                raise GenerationError("LLM API returned response with no choices.")

            content = choices[0].get("message", {}).get("content", "")
            return content.strip()

        except httpx.TimeoutException as err:
            logger.error("LLM API request timed out after %.1fs", self._timeout)
            raise GenerationError(f"LLM request timed out after {self._timeout}s: {err}") from err
        except httpx.RequestError as err:
            logger.error("LLM API network communication failure: %s", err)
            raise GenerationError(f"LLM network communication failure: {err}") from err
        except GenerationError:
            raise
        except Exception as err:
            logger.error("Unexpected error in OpenAI provider: %s", err)
            raise GenerationError(f"LLM generation failed: {err}") from err

    def check_health(self) -> bool:
        """Check whether the LLM endpoint is reachable."""
        try:
            url = f"{self._base_url}/models"
            headers = {}
            if self._api_key:
                headers["Authorization"] = f"Bearer {self._api_key}"
            with httpx.Client(timeout=5.0) as client:
                res = client.get(url, headers=headers)
                return res.status_code in (200, 401)  # 401 means endpoint reachable even if key missing
        except Exception:
            return False
