"""Hosted-provider contract and credential-safe failures without network requests."""

import logging
from types import SimpleNamespace

import httpx
import pytest

from src.core.config import LLMSettings
from src.core.exceptions import GenerationError
from src.generation.providers import get_llm_provider
from src.generation.providers.openai_provider import OpenAIProvider
from src.generation.service import GenerationService
from src.retrieval.models import ScoredChunk


SECRET = "fake-test-key-that-must-never-be-logged"


def provider(monkeypatch, handler):
    original = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(handler), **kw))
    return get_llm_provider(LLMSettings(
        provider="gemini", model="gemini-3.5-flash-lite", api_key=SECRET, api_base=None,
    ))


def test_gemini_uses_official_chat_endpoint(monkeypatch):
    def handler(request):
        assert str(request.url) == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
        assert request.headers["authorization"] == "Bearer " + SECRET
        return httpx.Response(200, json={"choices": [{"message": {"content": "Blue."}}]})
    assert provider(monkeypatch, handler).generate([{"role": "user", "content": "Sky color?"}], max_tokens=32) == "Blue."


@pytest.mark.parametrize("status,message,expected", [
    (401, "authentication", 502), (403, "permission", 502),
    (429, "quota", 429), (404, "unavailable", 502), (500, "HTTP 500", 502),
])
def test_http_errors_are_useful_and_do_not_echo_secrets(monkeypatch, caplog, status, message, expected):
    service = provider(monkeypatch, lambda r: httpx.Response(
        status, json={"error": SECRET}, headers={"retry-after": "30"},
    ))
    with caplog.at_level(logging.WARNING), pytest.raises(GenerationError) as error:
        service.generate([{"role": "user", "content": "Hello"}])
    assert message in str(error.value)
    assert error.value.status_code == expected
    assert error.value.details["retry_after_seconds"] == 30
    assert SECRET not in str(error.value) + repr(error.value.details) + caplog.text + repr(service.settings)


@pytest.mark.parametrize("kind,expected,message", [
    (httpx.ReadTimeout, 504, "timed out"), (httpx.ConnectError, 503, "connection"),
])
def test_transport_errors_do_not_echo_exception_details(monkeypatch, caplog, kind, expected, message):
    def fail(request):
        raise kind("credential=" + SECRET, request=request)
    with pytest.raises(GenerationError) as error:
        provider(monkeypatch, fail).generate([{"role": "user", "content": "Hello"}])
    assert error.value.status_code == expected
    assert message in str(error.value)
    assert SECRET not in str(error.value) + caplog.text
    assert error.value.__suppress_context__


def test_missing_key_and_wrong_endpoint_fail_before_network():
    with pytest.raises(GenerationError, match="official"):
        OpenAIProvider(LLMSettings(provider="gemini", api_key=SECRET, api_base="http://localhost:11434/v1"))
    service = OpenAIProvider(LLMSettings(provider="gemini", api_key="", api_base=None))
    with pytest.raises(GenerationError, match="LLM_API_KEY"):
        service.generate([{"role": "user", "content": "Hello"}])


def test_invalid_response_is_sanitized(monkeypatch):
    with pytest.raises(GenerationError, match="invalid or unexpected") as error:
        provider(monkeypatch, lambda r: httpx.Response(200, text=SECRET)).generate([{"role": "user", "content": "Hello"}])
    assert SECRET not in str(error.value)


def test_generation_service_preserves_quota_error_status():
    chunk = ScoredChunk(chunk_id="c", document_id="d", document_name="sample.txt", document_type="txt", text="The sky is blue.")
    def quota(*args, **kwargs):
        raise GenerationError("Quota exhausted", status_code=429)
    service = GenerationService(
        retrieval_service=SimpleNamespace(retrieve=lambda req: SimpleNamespace(chunks=[chunk])),
        llm_provider=SimpleNamespace(generate=quota),
    )
    with pytest.raises(GenerationError) as error:
        service.generate("What color is the sky?")
    assert error.value.status_code == 429
