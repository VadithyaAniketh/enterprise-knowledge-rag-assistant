"""Unit tests for PromptBuilder component."""

from src.generation.context import ContextEngineer
from src.generation.prompts import PromptBuilder
from src.retrieval.models import ScoredChunk


def test_prompt_builder_structure_isolation() -> None:
    """Verify clean demarcation between system rules, context, and user question."""
    chunks = [
        ScoredChunk(
            chunk_id="c1",
            document_id="doc1",
            document_name="leave_policy.docx",
            document_type="docx",
            text="Staff accrue 20 days PTO annually.",
            score=0.9,
        )
    ]

    engineer = ContextEngineer()
    context = engineer.build_context(chunks)

    builder = PromptBuilder()
    messages = builder.build_messages(
        query="How many PTO days do employees get?",
        context=context,
    )

    assert len(messages) == 2
    assert messages[0]["role"] == "system"
    assert messages[1]["role"] == "user"

    system_text = messages[0]["content"]
    assert "GROUNDING INSTRUCTIONS & RULES" in system_text
    assert "CITATION INSTRUCTIONS" in system_text

    user_text = messages[1]["content"]
    assert "RETRIEVED CONTEXT:" in user_text
    assert "leave_policy.docx" in user_text
    assert "USER QUESTION:" in user_text
    assert "How many PTO days do employees get?" in user_text


def test_prompt_builder_system_prompt_override() -> None:
    """Verify custom system prompt override takes effect."""
    engineer = ContextEngineer()
    context = engineer.build_context([])

    builder = PromptBuilder()
    messages = builder.build_messages(
        query="Test query",
        context=context,
        system_prompt_override="Custom system instructions for testing.",
    )

    assert messages[0]["content"] == "Custom system instructions for testing."
