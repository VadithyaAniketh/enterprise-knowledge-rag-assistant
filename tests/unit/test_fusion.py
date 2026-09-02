"""Unit tests for Reciprocal Rank Fusion (RRF)."""

from src.retrieval.fusion import ReciprocalRankFusion
from src.retrieval.models import ScoredChunk


def test_rrf_fusion_calculation_and_ranking() -> None:
    """Verify RRF formula sum and rank ordering."""
    # Chunk A is rank 1 in Dense, rank 2 in BM25
    chunk_a = ScoredChunk(
        chunk_id="chunk_a",
        document_id="doc1",
        document_name="doc1.md",
        document_type="md",
        text="Content A",
        score=0.9,
    )
    # Chunk B is rank 2 in Dense, rank 1 in BM25
    chunk_b = ScoredChunk(
        chunk_id="chunk_b",
        document_id="doc1",
        document_name="doc1.md",
        document_type="md",
        text="Content B",
        score=0.8,
    )
    # Chunk C is rank 3 in Dense only
    chunk_c = ScoredChunk(
        chunk_id="chunk_c",
        document_id="doc1",
        document_name="doc1.md",
        document_type="md",
        text="Content C",
        score=0.7,
    )
    # Chunk D is rank 3 in BM25 only
    chunk_d = ScoredChunk(
        chunk_id="chunk_d",
        document_id="doc1",
        document_name="doc1.md",
        document_type="md",
        text="Content D",
        score=15.0,
    )

    dense_list = [chunk_a, chunk_b, chunk_c]
    bm25_list = [chunk_b, chunk_a, chunk_d]

    fused = ReciprocalRankFusion.fuse(
        dense_results=dense_list,
        bm25_results=bm25_list,
        rrf_k=60,
    )

    assert len(fused) == 4

    # Both Chunk A and Chunk B have ranks (1, 2) and (2, 1) -> RRF score = 1/61 + 1/62
    expected_ab_score = (1.0 / 61.0) + (1.0 / 62.0)
    assert abs(fused[0].rrf_score - expected_ab_score) < 1e-6
    assert abs(fused[1].rrf_score - expected_ab_score) < 1e-6

    # Chunk C score = 1/63, Chunk D score = 1/63
    expected_cd_score = 1.0 / 63.0
    assert abs(fused[2].rrf_score - expected_cd_score) < 1e-6
    assert abs(fused[3].rrf_score - expected_cd_score) < 1e-6

    # Verify metadata and ranks preserved
    top_hit = fused[0]
    assert top_hit.dense_rank is not None
    assert top_hit.bm25_rank is not None
    assert top_hit.retrieval_method == "hybrid_rrf"


def test_rrf_candidate_limit() -> None:
    """Verify candidate_limit truncates fused output."""
    chunks = [
        ScoredChunk(
            chunk_id=f"c_{i}",
            document_id="doc1",
            document_name="doc.txt",
            document_type="txt",
            text=f"Chunk {i}",
            score=1.0 / (i + 1),
        )
        for i in range(10)
    ]

    fused = ReciprocalRankFusion.fuse(
        dense_results=chunks[:5],
        bm25_results=chunks[5:],
        rrf_k=60,
        candidate_limit=3,
    )

    assert len(fused) == 3
