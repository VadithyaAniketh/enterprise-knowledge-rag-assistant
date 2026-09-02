"""Unit tests for LLM provider adapters."""

from src.core.config import LLMSettings
from src.generation.providers import MockLLMProvider, OpenAIProvider, get_llm_provider


def test_mock_llm_provider_deterministic_answer() -> None:
    """Verify MockLLMProvider synthesizes accurate policy answers with citations."""
    provider = MockLLMProvider()

    messages = [
        {"role": "system", "content": "Grounding instructions"},
        {
            "role": "user",
            "content": (
                "RETRIEVED CONTEXT:\n"
                "[SOURCE 1]\nDocument: leave_policy.docx\nContent:\nPaid time off: 20 days.\n\n"
                "USER QUESTION:\nWhat is the annual paid time off (PTO) policy?"
            ),
        },
    ]

    answer = provider.generate(messages)
    assert "20 days of paid time off" in answer
    assert "[doc:leave_policy.docx" in answer
    assert provider.check_health() is True


def test_provider_factory() -> None:
    """Verify provider factory returns correct implementation based on configuration."""
    mock_p = get_llm_provider(LLMSettings(provider="mock", model="mock-model"))
    assert isinstance(mock_p, MockLLMProvider)
    assert mock_p.provider_name == "mock"

    openai_p = get_llm_provider(LLMSettings(provider="openai", model="gpt-4o-mini"))
    assert isinstance(openai_p, OpenAIProvider)
    assert openai_p.provider_name == "openai"
