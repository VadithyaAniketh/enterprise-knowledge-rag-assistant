"""Unit tests for SQLite metadata repository."""

import os
from pathlib import Path
import pytest

from src.core.config import SQLiteSettings
from src.ingestion.models import (
    ChunkMetadata,
    DocumentChunk,
    DocumentMetadata,
    DocumentType,
    ProcessedDocument,
)
from src.storage.sqlite_metadata import SQLiteMetadataStore


@pytest.fixture
def temp_sqlite_store(tmp_path: Path) -> SQLiteMetadataStore:
    """Provide an isolated SQLiteMetadataStore instance backed by temporary file."""
    db_file = tmp_path / "test_metadata.db"
    settings = SQLiteSettings(db_path=str(db_file))
    return SQLiteMetadataStore(settings=settings)


@pytest.fixture
def mock_processed_doc() -> ProcessedDocument:
    """Create a mock ProcessedDocument with metadata and 2 chunks."""
    doc_meta = DocumentMetadata(
        document_id="doc_test_123",
        document_name="test_policy.md",
        document_type=DocumentType.MARKDOWN,
        source_path="/tmp/test_policy.md",
        file_size_bytes=1024,
        checksum_sha256="abc123sha256",
        total_sections=2,
        custom_metadata={"author": "HR", "category": "Policy"},
    )
    chunks = [
        DocumentChunk(
            chunk_id="chunk_001",
            chunk_index=0,
            text="Section 1: General Policy details.",
            metadata=ChunkMetadata(
                document_id="doc_test_123",
                document_name="test_policy.md",
                document_type=DocumentType.MARKDOWN,
                section_title="Section 1",
                chunk_id="chunk_001",
                chunk_index=0,
                char_count=34,
                word_count=5,
            ),
        ),
        DocumentChunk(
            chunk_id="chunk_002",
            chunk_index=1,
            text="Section 2: Additional Guidelines.",
            metadata=ChunkMetadata(
                document_id="doc_test_123",
                document_name="test_policy.md",
                document_type=DocumentType.MARKDOWN,
                section_title="Section 2",
                chunk_id="chunk_002",
                chunk_index=1,
                char_count=33,
                word_count=4,
            ),
        ),
    ]
    return ProcessedDocument(
        metadata=doc_meta,
        chunks=chunks,
        total_chunks=2,
        total_characters=67,
    )


def test_record_document_and_retrieve(
    temp_sqlite_store: SQLiteMetadataStore,
    mock_processed_doc: ProcessedDocument,
) -> None:
    """Verify storing and retrieving document metadata from SQLite."""
    temp_sqlite_store.record_document(mock_processed_doc, status="indexed")

    doc = temp_sqlite_store.get_document("doc_test_123")
    assert doc is not None
    assert doc["document_name"] == "test_policy.md"
    assert doc["document_type"] == "md"
    assert doc["status"] == "indexed"
    assert doc["total_chunks"] == 2
    assert doc["custom_metadata"]["author"] == "HR"

    assert temp_sqlite_store.count_documents() == 1
    assert temp_sqlite_store.count_chunks() == 2


def test_get_document_by_checksum(
    temp_sqlite_store: SQLiteMetadataStore,
    mock_processed_doc: ProcessedDocument,
) -> None:
    """Verify document lookup by SHA-256 checksum."""
    temp_sqlite_store.record_document(mock_processed_doc, status="indexed")

    doc = temp_sqlite_store.get_document_by_checksum("abc123sha256")
    assert doc is not None
    assert doc["document_id"] == "doc_test_123"

    missing = temp_sqlite_store.get_document_by_checksum("nonexistent_sha")
    assert missing is None


def test_is_document_indexed(
    temp_sqlite_store: SQLiteMetadataStore,
    mock_processed_doc: ProcessedDocument,
) -> None:
    """Verify checking indexing status by document_id and checksum."""
    temp_sqlite_store.record_document(mock_processed_doc, status="processing")
    assert temp_sqlite_store.is_document_indexed(document_id="doc_test_123") is False

    temp_sqlite_store.update_document_status("doc_test_123", status="indexed")
    assert temp_sqlite_store.is_document_indexed(document_id="doc_test_123") is True
    assert temp_sqlite_store.is_document_indexed(checksum_sha256="abc123sha256") is True


def test_update_document_status(
    temp_sqlite_store: SQLiteMetadataStore,
    mock_processed_doc: ProcessedDocument,
) -> None:
    """Verify status updates and error recording."""
    temp_sqlite_store.record_document(mock_processed_doc, status="processing")
    updated = temp_sqlite_store.update_document_status(
        "doc_test_123",
        status="failed",
        error_message="Vector DB connection timed out",
    )
    assert updated is True

    doc = temp_sqlite_store.get_document("doc_test_123")
    assert doc["status"] == "failed"
    assert doc["error_message"] == "Vector DB connection timed out"


def test_delete_document_cascades_chunks(
    temp_sqlite_store: SQLiteMetadataStore,
    mock_processed_doc: ProcessedDocument,
) -> None:
    """Verify deleting a document removes both document and chunk records."""
    temp_sqlite_store.record_document(mock_processed_doc, status="indexed")
    assert temp_sqlite_store.count_documents() == 1
    assert temp_sqlite_store.count_chunks() == 2

    deleted = temp_sqlite_store.delete_document("doc_test_123")
    assert deleted is True
    assert temp_sqlite_store.count_documents() == 0
    assert temp_sqlite_store.count_chunks() == 0
