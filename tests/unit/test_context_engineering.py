"""Unit tests for ContextEngineer component."""

from src.generation.context import ContextEngineer
from src.retrieval.models import ScoredChunk


def test_context_engineer_ranking_preservation_and_formatting() -> None:
    """Verify that retrieval ranking is strictly preserved in source blocks."""
    chunks = [
        ScoredChunk(
            chunk_id="c1",
            document_id="doc1",
            document_name="leave_policy.docx",
            document_type="docx",
            section_title="PTO Policy",
            page_number=None,
            text="Employees accrue 20 days of PTO annually.",
            score=0.95,
            final_rank=1,
        ),
        ScoredChunk(
            chunk_id="c2",
            document_id="doc2",
            document_name="security_policy.pdf",
            document_type="pdf",
            section_title="Passwords",
            page_number=2,
            text="Passwords must be 16 characters long.",
            score=0.85,
            final_rank=2,
        ),
    ]

    engineer = ContextEngineer(default_max_chars=4000)
    context = engineer.build_context(chunks)

    assert context.is_sufficient is True
    assert len(context.blocks) == 2
    assert context.blocks[0].chunk_id == "c1"
    assert context.blocks[0].source_index == 1
    assert context.blocks[1].chunk_id == "c2"
    assert context.blocks[1].source_index == 2

    # Check formatted block strings
    assert "[SOURCE 1]" in context.context_text
    assert "Document: leave_policy.docx" in context.context_text
    assert "Section: PTO Policy" in context.context_text
    assert "[SOURCE 2]" in context.context_text
    assert "Document: security_policy.pdf" in context.context_text
    assert "Page: 2" in context.context_text


def test_context_engineer_deduplication() -> None:
    """Verify duplicate chunks are omitted."""
    chunk = ScoredChunk(
        chunk_id="c_duplicate",
        document_id="doc1",
        document_name="doc.txt",
        document_type="txt",
        text="Duplicate text content",
        score=0.9,
    )

    engineer = ContextEngineer()
    context = engineer.build_context([chunk, chunk, chunk])

    assert len(context.blocks) == 1
    assert context.blocks[0].chunk_id == "c_duplicate"


def test_context_engineer_budget_enforcement() -> None:
    """Verify character budget restricts oversized context."""
    chunks = [
        ScoredChunk(
            chunk_id=f"c_{i}",
            document_id="doc1",
            document_name="doc.txt",
            document_type="txt",
            text="A" * 200,
            score=1.0 / (i + 1),
            final_rank=i + 1,
        )
        for i in range(10)
    ]

    # Set budget to fit ~2 blocks
    engineer = ContextEngineer(default_max_chars=600)
    context = engineer.build_context(chunks, max_chars=600)

    assert context.total_characters <= 600
    assert len(context.blocks) < 10
    assert context.truncated_chunks_count > 0


def test_context_engineer_empty_input() -> None:
    """Verify empty input produces empty, insufficient context."""
    engineer = ContextEngineer()
    context = engineer.build_context([])

    assert context.is_sufficient is False
    assert len(context.blocks) == 0
    assert "No relevant context" in context.context_text
