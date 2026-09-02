"""Unit tests for Cross-Encoder reranking model."""

import pytest
from src.retrieval.models import ScoredChunk
from src.retrieval.reranker import CrossEncoderReranker


@pytest.fixture(scope="module")
def shared_reranker() -> CrossEncoderReranker:
    """Shared CrossEncoderReranker instance across tests."""
    return CrossEncoderReranker()


def test_reranker_reordering(shared_reranker: CrossEncoderReranker) -> None:
    """Verify Cross-Encoder prioritizes highly relevant chunk over generic match."""
    query = "What is the policy for parental leave?"

    candidates = [
        ScoredChunk(
            chunk_id="chunk_unrelated",
            document_id="doc_sec",
            document_name="security.pdf",
            document_type="pdf",
            text="All employee workstations must lock automatically after 5 minutes of inactivity.",
            score=0.5,
        ),
        ScoredChunk(
            chunk_id="chunk_relevant",
            document_id="doc_leave",
            document_name="leave.docx",
            document_type="docx",
            text="Primary caregivers are eligible for 16 weeks of fully paid parental leave following childbirth or adoption.",
            score=0.3,  # Lower initial score
        ),
    ]

    reranked = shared_reranker.rerank(query=query, candidates=candidates, top_k=2)

    assert len(reranked) == 2
    top_hit = reranked[0]
    assert top_hit.chunk_id == "chunk_relevant"
    assert top_hit.reranker_score is not None
    assert top_hit.reranker_score > reranked[1].reranker_score
    assert top_hit.final_rank == 1
    assert top_hit.retrieval_method == "hybrid_reranked"


def test_reranker_empty_inputs(shared_reranker: CrossEncoderReranker) -> None:
    """Verify empty candidate list or empty query returns empty list."""
    assert shared_reranker.rerank(query="", candidates=[]) == []
    assert shared_reranker.rerank(query="test", candidates=[]) == []
