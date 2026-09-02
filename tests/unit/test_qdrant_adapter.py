"""Unit tests for Qdrant vector database adapter."""

import pytest
from src.core.config import QdrantSettings
from src.ingestion.models import ChunkMetadata, DocumentChunk, DocumentType
from src.storage.qdrant_adapter import QdrantAdapter


@pytest.fixture
def in_memory_qdrant() -> QdrantAdapter:
    """Provide an isolated in-memory QdrantAdapter instance."""
    settings = QdrantSettings(
        host=":memory:",
        collection_name="test_knowledge_collection",
    )
    return QdrantAdapter(settings=settings, in_memory=True)


@pytest.fixture
def sample_chunks_and_vectors():
    """Create sample chunks and 4-dimensional synthetic vectors for testing."""
    chunks = [
        DocumentChunk(
            chunk_id="chunk_sec_01",
            chunk_index=0,
            text="Passwords must be at least 16 characters long.",
            metadata=ChunkMetadata(
                document_id="doc_sec",
                document_name="security.md",
                document_type=DocumentType.MARKDOWN,
                section_title="Authentication",
                chunk_id="chunk_sec_01",
                chunk_index=0,
                char_count=47,
                word_count=7,
            ),
        ),
        DocumentChunk(
            chunk_id="chunk_sec_02",
            chunk_index=1,
            text="Multi-factor authentication (MFA) is mandatory.",
            metadata=ChunkMetadata(
                document_id="doc_sec",
                document_name="security.md",
                document_type=DocumentType.MARKDOWN,
                section_title="Authentication",
                chunk_id="chunk_sec_02",
                chunk_index=1,
                char_count=47,
                word_count=5,
            ),
        ),
        DocumentChunk(
            chunk_id="chunk_leave_01",
            chunk_index=0,
            text="Employees receive 20 days of paid time off per year.",
            metadata=ChunkMetadata(
                document_id="doc_leave",
                document_name="leave.docx",
                document_type=DocumentType.DOCX,
                section_title="PTO Policy",
                chunk_id="chunk_leave_01",
                chunk_index=0,
                char_count=51,
                word_count=9,
            ),
        ),
    ]

    # 4D synthetic vectors
    vectors = [
        [0.9, 0.1, 0.0, 0.0],
        [0.8, 0.2, 0.0, 0.0],
        [0.0, 0.0, 0.9, 0.1],
    ]
    return chunks, vectors


def test_ensure_collection(in_memory_qdrant: QdrantAdapter) -> None:
    """Verify collection creation with vector dimension and distance."""
    created = in_memory_qdrant.ensure_collection(vector_size=384)
    assert created is True

    # Re-running returns False because collection already exists
    created_again = in_memory_qdrant.ensure_collection(vector_size=384)
    assert created_again is False


def test_deterministic_point_ids(in_memory_qdrant: QdrantAdapter) -> None:
    """Verify point ID is deterministic for identical document_id and chunk_id."""
    id1 = in_memory_qdrant.generate_point_id("doc_1", "chunk_a")
    id2 = in_memory_qdrant.generate_point_id("doc_1", "chunk_a")
    id3 = in_memory_qdrant.generate_point_id("doc_1", "chunk_b")

    assert id1 == id2
    assert id1 != id3
    assert len(id1) == 36  # Standard UUID string representation


def test_upsert_chunks_and_count(
    in_memory_qdrant: QdrantAdapter,
    sample_chunks_and_vectors,
) -> None:
    """Verify upserting vectors with payload metadata into Qdrant."""
    chunks, vectors = sample_chunks_and_vectors
    count = in_memory_qdrant.upsert_chunks(chunks=chunks, embeddings=vectors)

    assert count == 3
    assert in_memory_qdrant.count_vectors() == 3


def test_vector_search_and_payload_retrieval(
    in_memory_qdrant: QdrantAdapter,
    sample_chunks_and_vectors,
) -> None:
    """Verify vector similarity search returns nearest neighbors and payload metadata."""
    chunks, vectors = sample_chunks_and_vectors
    in_memory_qdrant.upsert_chunks(chunks=chunks, embeddings=vectors)

    # Search for vector close to security chunks
    query_vec = [0.95, 0.05, 0.0, 0.0]
    hits = in_memory_qdrant.search_vectors(query_vector=query_vec, limit=2)

    assert len(hits) == 2
    top_hit = hits[0]
    assert top_hit["score"] > 0.9
    assert top_hit["payload"]["document_id"] == "doc_sec"
    assert "Passwords must be at least" in top_hit["payload"]["text"]
    assert top_hit["payload"]["section_title"] == "Authentication"


def test_vector_search_with_filter(
    in_memory_qdrant: QdrantAdapter,
    sample_chunks_and_vectors,
) -> None:
    """Verify payload filtering restricts vector search results."""
    chunks, vectors = sample_chunks_and_vectors
    in_memory_qdrant.upsert_chunks(chunks=chunks, embeddings=vectors)

    # Filter strictly for doc_leave
    query_vec = [0.9, 0.1, 0.0, 0.0]  # Close to doc_sec, but filtered for doc_leave
    hits = in_memory_qdrant.search_vectors(
        query_vector=query_vec,
        limit=5,
        filter_criteria={"document_id": "doc_leave"},
    )

    assert len(hits) == 1
    assert hits[0]["payload"]["document_id"] == "doc_leave"
    assert hits[0]["payload"]["document_name"] == "leave.docx"


def test_delete_document_chunks(
    in_memory_qdrant: QdrantAdapter,
    sample_chunks_and_vectors,
) -> None:
    """Verify deleting vectors by document_id."""
    chunks, vectors = sample_chunks_and_vectors
    in_memory_qdrant.upsert_chunks(chunks=chunks, embeddings=vectors)
    assert in_memory_qdrant.count_vectors() == 3

    in_memory_qdrant.delete_document_chunks("doc_sec")
    assert in_memory_qdrant.count_vectors() == 1
