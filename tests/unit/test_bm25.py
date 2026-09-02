"""Unit tests for the BM25 sparse keyword retriever."""

import pytest
from src.ingestion.models import ChunkMetadata, DocumentChunk, DocumentType
from src.retrieval.bm25 import BM25Retriever


@pytest.fixture
def sample_bm25_chunks():
    """Create sample chunks for BM25 unit tests."""
    return [
        DocumentChunk(
            chunk_id="chunk_sec_01",
            chunk_index=0,
            text="Enterprise password requirements: Minimum 16 characters with multi-factor authentication MFA.",
            metadata=ChunkMetadata(
                document_id="doc_sec",
                document_name="it_security.pdf",
                document_type=DocumentType.PDF,
                section_title="Authentication",
                chunk_id="chunk_sec_01",
                chunk_index=0,
                char_count=95,
                word_count=11,
            ),
        ),
        DocumentChunk(
            chunk_id="chunk_leave_01",
            chunk_index=0,
            text="Paid time off policy: Full-time employees accrue 20 PTO days annually with 5 days carryover.",
            metadata=ChunkMetadata(
                document_id="doc_leave",
                document_name="leave_policy.docx",
                document_type=DocumentType.DOCX,
                section_title="Annual Leave",
                chunk_id="chunk_leave_01",
                chunk_index=0,
                char_count=93,
                word_count=14,
            ),
        ),
        DocumentChunk(
            chunk_id="chunk_remote_01",
            chunk_index=0,
            text="Remote work policy: Employees receive a $500 technology equipment stipend for home office.",
            metadata=ChunkMetadata(
                document_id="doc_remote",
                document_name="remote_policy.txt",
                document_type=DocumentType.TXT,
                section_title="Stipends",
                chunk_id="chunk_remote_01",
                chunk_index=0,
                char_count=90,
                word_count=13,
            ),
        ),
    ]


def test_bm25_tokenization() -> None:
    """Verify BM25 tokenization extracts lowercase words and strips punctuation."""
    text = "Hello, World! Enterprise RAG 2.0 system."
    tokens = BM25Retriever.tokenize(text)
    assert tokens == ["hello", "world", "enterprise", "rag", "2", "0", "system"]
    assert BM25Retriever.tokenize("") == []


def test_bm25_index_and_retrieve(sample_bm25_chunks) -> None:
    """Verify BM25 indexing and keyword querying."""
    retriever = BM25Retriever()
    retriever.index_chunks(sample_bm25_chunks)
    assert retriever.count_chunks() == 3

    # Exact keyword query for stipend
    results = retriever.retrieve(query="technology equipment stipend $500", limit=2)
    assert len(results) > 0
    top_hit = results[0]
    assert top_hit.chunk_id == "chunk_remote_01"
    assert top_hit.document_name == "remote_policy.txt"
    assert top_hit.bm25_score is not None
    assert top_hit.bm25_score > 0.0
    assert top_hit.bm25_rank == 1


def test_bm25_empty_query_and_empty_corpus(sample_bm25_chunks) -> None:
    """Verify graceful handling of empty query or empty retriever."""
    retriever = BM25Retriever()
    assert retriever.retrieve("password") == []

    retriever.index_chunks(sample_bm25_chunks)
    assert retriever.retrieve("") == []
    assert retriever.retrieve("   ") == []


def test_bm25_remove_document(sample_bm25_chunks) -> None:
    """Verify removing a document removes its chunks from search results."""
    retriever = BM25Retriever()
    retriever.index_chunks(sample_bm25_chunks)
    assert retriever.count_chunks() == 3

    removed = retriever.remove_document("doc_sec")
    assert removed == 1
    assert retriever.count_chunks() == 2

    # Query for password should now return nothing
    results = retriever.retrieve("password authentication")
    assert len(results) == 0


def test_bm25_metadata_filter(sample_bm25_chunks) -> None:
    """Verify metadata filtering restricts BM25 search results."""
    retriever = BM25Retriever()
    retriever.index_chunks(sample_bm25_chunks)

    # Search for policy matching doc_leave only
    results = retriever.retrieve(
        query="policy employees",
        limit=5,
        filter_criteria={"document_type": "docx"},
    )
    assert len(results) == 1
    assert results[0].chunk_id == "chunk_leave_01"
