"""Unit tests for dense vector retrieval component."""

import pytest
from src.core.config import QdrantSettings
from src.ingestion.models import ChunkMetadata, DocumentChunk, DocumentType
from src.retrieval.dense import DenseRetriever
from src.storage.embeddings import EmbeddingService
from src.storage.qdrant_adapter import QdrantAdapter


@pytest.fixture(scope="module")
def shared_embedding_service() -> EmbeddingService:
    """Shared embedding service to prevent repeated model downloads."""
    return EmbeddingService()


@pytest.fixture
def dense_retriever(shared_embedding_service: EmbeddingService) -> DenseRetriever:
    """Provide DenseRetriever backed by in-memory Qdrant."""
    qdrant_adapter = QdrantAdapter(
        settings=QdrantSettings(host=":memory:", collection_name="test_dense_retrieval"),
        in_memory=True,
    )

    chunks = [
        DocumentChunk(
            chunk_id="chunk_sec_01",
            chunk_index=0,
            text="All passwords must be at least 16 characters with special characters and MFA.",
            metadata=ChunkMetadata(
                document_id="doc_sec",
                document_name="it_security.pdf",
                document_type=DocumentType.PDF,
                section_title="Passwords",
                chunk_id="chunk_sec_01",
                chunk_index=0,
                char_count=80,
                word_count=12,
            ),
        ),
        DocumentChunk(
            chunk_id="chunk_leave_01",
            chunk_index=0,
            text="Employees are entitled to 20 days of vacation time off every calendar year.",
            metadata=ChunkMetadata(
                document_id="doc_leave",
                document_name="leave_policy.docx",
                document_type=DocumentType.DOCX,
                section_title="Vacation",
                chunk_id="chunk_leave_01",
                chunk_index=0,
                char_count=77,
                word_count=13,
            ),
        ),
    ]

    embeddings = shared_embedding_service.embed_chunks(chunks)
    qdrant_adapter.upsert_chunks(chunks=chunks, embeddings=embeddings)

    return DenseRetriever(
        embedding_service=shared_embedding_service,
        qdrant_adapter=qdrant_adapter,
    )


def test_dense_retrieval_semantic_match(dense_retriever: DenseRetriever) -> None:
    """Verify semantic synonym retrieval via dense vectors."""
    # Semantic query for vacation/time off
    results = dense_retriever.retrieve(query="annual holidays and PTO allotment", limit=2)

    assert len(results) > 0
    top_hit = results[0]
    assert top_hit.chunk_id == "chunk_leave_01"
    assert top_hit.document_name == "leave_policy.docx"
    assert top_hit.dense_score is not None
    assert top_hit.dense_score > 0.4
    assert top_hit.dense_rank == 1
    assert top_hit.retrieval_method == "dense"


def test_dense_retrieval_empty_query(dense_retriever: DenseRetriever) -> None:
    """Verify empty or whitespace query returns empty list."""
    assert dense_retriever.retrieve("") == []
    assert dense_retriever.retrieve("   ") == []


def test_dense_retrieval_filtering(dense_retriever: DenseRetriever) -> None:
    """Verify metadata filtering in dense retrieval."""
    results = dense_retriever.retrieve(
        query="security and credentials",
        limit=5,
        filter_criteria={"document_id": "doc_sec"},
    )
    assert len(results) == 1
    assert results[0].document_id == "doc_sec"
