"""Unit tests for the SentenceTransformer embedding service."""

import pytest
from src.core.config import EmbeddingSettings
from src.ingestion.models import ChunkMetadata, DocumentChunk, DocumentType
from src.storage.embeddings import EmbeddingService


@pytest.fixture(scope="module")
def embedding_service() -> EmbeddingService:
    """Provide a shared EmbeddingService instance for unit tests."""
    settings = EmbeddingSettings(
        provider="huggingface",
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        device="cpu",
        dimension=384,
    )
    return EmbeddingService(settings=settings)


def test_embedding_service_dimension(embedding_service: EmbeddingService) -> None:
    """Verify embedding service dimension matches model specification (384)."""
    assert embedding_service.dimension == 384


def test_embed_single_text(embedding_service: EmbeddingService) -> None:
    """Verify embedding generation for a single text string."""
    text = "Enterprise Knowledge Retrieval-Augmented Generation system."
    vec = embedding_service.embed_text(text)

    assert isinstance(vec, list)
    assert len(vec) == 384
    assert all(isinstance(v, float) for v in vec)


def test_embed_empty_text(embedding_service: EmbeddingService) -> None:
    """Verify empty or whitespace strings return zero vector of correct dimension."""
    vec = embedding_service.embed_text("")
    assert len(vec) == 384
    assert sum(vec) == 0.0

    vec_spaces = embedding_service.embed_text("   ")
    assert len(vec_spaces) == 384
    assert sum(vec_spaces) == 0.0


def test_embed_chunks_batch(embedding_service: EmbeddingService) -> None:
    """Verify batch embedding generation preserves count and ordering."""
    chunks = [
        DocumentChunk(
            chunk_id="c1",
            chunk_index=0,
            text="First chunk regarding organizational security protocols.",
            metadata=ChunkMetadata(
                document_id="doc1",
                document_name="sec.pdf",
                document_type=DocumentType.PDF,
                chunk_id="c1",
                chunk_index=0,
                char_count=50,
                word_count=6,
            ),
        ),
        DocumentChunk(
            chunk_id="c2",
            chunk_index=1,
            text="Second chunk regarding annual leave and holidays.",
            metadata=ChunkMetadata(
                document_id="doc1",
                document_name="sec.pdf",
                document_type=DocumentType.PDF,
                chunk_id="c2",
                chunk_index=1,
                char_count=45,
                word_count=6,
            ),
        ),
    ]

    vectors = embedding_service.embed_chunks(chunks)
    assert len(vectors) == 2
    assert len(vectors[0]) == 384
    assert len(vectors[1]) == 384
    assert vectors[0] != vectors[1]


def test_embed_chunks_empty_list(embedding_service: EmbeddingService) -> None:
    """Verify passing empty list returns empty list."""
    vectors = embedding_service.embed_chunks([])
    assert vectors == []
