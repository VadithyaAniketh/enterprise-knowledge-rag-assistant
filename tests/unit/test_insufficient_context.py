"""Unit tests for handling insufficient and low-relevance context."""

from src.generation.context import ContextEngineer
from src.generation.service import GenerationService, INSUFFICIENT_CONTEXT_MESSAGE
from src.retrieval.models import ScoredChunk


def test_context_engineer_relevance_threshold() -> None:
    """Verify context is marked insufficient when all chunks fall below relevance threshold."""
    chunks = [
        ScoredChunk(
            chunk_id="c1",
            document_id="doc1",
            document_name="doc.txt",
            document_type="txt",
            text="Irrelevant text snippet.",
            score=0.15,
        ),
        ScoredChunk(
            chunk_id="c2",
            document_id="doc2",
            document_name="doc2.txt",
            document_type="txt",
            text="Another irrelevant snippet.",
            score=0.18,
        ),
    ]

    engineer = ContextEngineer()
    context = engineer.build_context(chunks, relevance_threshold=0.50)

    assert context.is_sufficient is False
    assert len(context.blocks) == 0


def test_generation_service_empty_context_fallback() -> None:
    """Verify GenerationService returns structured fallback when context is insufficient."""
    service = GenerationService()
    # Mock retrieval service returning empty results
    service.retrieval_service.retrieve = lambda req: type("Obj", (), {"chunks": []})()

    response = service.generate("What is the company stock trading policy?")

    assert response.has_sufficient_context is False
    assert response.answer == INSUFFICIENT_CONTEXT_MESSAGE
    assert len(response.citations) == 0
    assert response.verified_citations_count == 0
    assert response.is_grounded is True
