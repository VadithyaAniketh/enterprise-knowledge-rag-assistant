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
        default_base = {
            "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
            "groq": "https://api.groq.com/openai/v1",
            "ollama": "http://localhost:11434/v1",
        }.get(self.settings.provider.lower(), "https://api.openai.com/v1")
        self._base_url = (self.settings.api_base or default_base).rstrip("/")
        self._timeout = self.settings.timeout_seconds
        if self.settings.provider.lower() == "gemini" and self._base_url != default_base:
            raise GenerationError("Gemini requires its official OpenAI-compatible API base URL.")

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

        if self.settings.provider.lower() in {"gemini", "groq", "openai"} and not self._api_key:
            raise GenerationError("Missing LLM API key. Set LLM_API_KEY in the local, gitignored .env file.")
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
                status = response.status_code
                if status in (401, 403):
                    message = "LLM authentication or permission failed. Check LLM_API_KEY locally and the project's API access."
                elif status == 429:
                    message = "LLM free-tier quota or rate limit exhausted. Wait for quota reset and check this project's active limits; billing is not required or enabled by this application."
                elif status == 404:
                    message = "LLM model is unavailable to this project. Check LLM_MODEL and the provider's model availability."
                else:
                    message = f"LLM provider rejected the request (HTTP {status}). Check the model configuration or retry later."
                details = {"provider_status": status}
                retry = response.headers.get("retry-after", "")
                if retry.isdigit() and int(retry) <= 86400:
                    details["retry_after_seconds"] = int(retry)
                # Never include response bodies, URLs or exception text: they can echo credentials.
                logger.warning("LLM provider request failed (HTTP %d)", status)
                raise GenerationError(message, details=details, status_code=429 if status == 429 else 502)

            data = response.json()
            choices = data.get("choices", [])
            if not choices:
                raise GenerationError("LLM API returned no answer choices.")
            content = choices[0].get("message", {}).get("content")
            if not isinstance(content, str) or not content.strip():
                raise GenerationError("LLM returned no answer text. Check the output token limit and model settings.")
            return content.strip()

        except httpx.TimeoutException:
            raise GenerationError("LLM request timed out. Retry later or adjust LLM_TIMEOUT_SECONDS.", status_code=504) from None
        except httpx.RequestError:
            raise GenerationError("Cannot reach the LLM provider. Check the internet connection, DNS, proxy and firewall.", status_code=503) from None
        except GenerationError:
            raise
        except Exception:
            raise GenerationError("LLM returned an invalid or unexpected response. Retry later.") from None

    def check_health(self) -> bool:
        """Check whether the LLM endpoint is reachable."""
        try:
            url = f"{self._base_url}/models"
            headers = {}
            if self._api_key:
                headers["Authorization"] = f"Bearer {self._api_key}"
            with httpx.Client(timeout=5.0) as client:
                res = client.get(url, headers=headers)
                return res.status_code == 200
        except Exception:
            return False
