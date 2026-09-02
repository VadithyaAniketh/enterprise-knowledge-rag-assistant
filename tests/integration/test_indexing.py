"""Integration tests for the complete indexing pipeline (Ingestion -> Embeddings -> Qdrant + SQLite)."""

from pathlib import Path
import pytest

from src.core.config import QdrantSettings, SQLiteSettings
from src.indexing.models import IndexingResult
from src.indexing.service import IndexingService
from src.ingestion.pipeline import IngestionPipeline
from src.storage.embeddings import EmbeddingService
from src.storage.qdrant_adapter import QdrantAdapter
from src.storage.sqlite_metadata import SQLiteMetadataStore

FIXTURES_DIR = Path("tests/fixtures/documents")


@pytest.fixture(scope="module")
def shared_embedding_service() -> EmbeddingService:
    """Shared EmbeddingService instance across integration tests to avoid re-downloading model."""
    return EmbeddingService()


@pytest.fixture
def indexing_service(tmp_path: Path, shared_embedding_service: EmbeddingService) -> IndexingService:
    """Create a fully wired IndexingService with isolated SQLite DB and in-memory Qdrant."""
    db_file = tmp_path / "integration_metadata.db"
    sqlite_store = SQLiteMetadataStore(settings=SQLiteSettings(db_path=str(db_file)))

    qdrant_adapter = QdrantAdapter(
        settings=QdrantSettings(
            host=":memory:",
            collection_name="integration_knowledge_base",
        ),
        in_memory=True,
    )

    ingestion_pipeline = IngestionPipeline(chunk_size=350, chunk_overlap=50)

    return IndexingService(
        ingestion_pipeline=ingestion_pipeline,
        embedding_service=shared_embedding_service,
        qdrant_adapter=qdrant_adapter,
        metadata_store=sqlite_store,
    )


def test_index_all_four_sample_documents(indexing_service: IndexingService) -> None:
    """Verify end-to-end indexing for all 4 document formats (PDF, DOCX, TXT, MD)."""
    sample_files = [
        FIXTURES_DIR / "employee_handbook.md",
        FIXTURES_DIR / "remote_work_policy.txt",
        FIXTURES_DIR / "leave_policy.docx",
        FIXTURES_DIR / "it_security_policy.pdf",
    ]

    total_chunks_expected = 0
    results = []

    for file_path in sample_files:
        assert file_path.exists()
        res = indexing_service.index_file(file_path)
        assert isinstance(res, IndexingResult)
        assert res.status == "indexed"
        assert res.is_duplicate is False
        assert res.total_chunks > 0
        assert res.total_vectors_indexed == res.total_chunks
        assert res.duration_seconds > 0
        total_chunks_expected += res.total_chunks
        results.append(res)

    # 1. Verify SQLite records
    assert indexing_service.metadata_store.count_documents() == 4
    assert indexing_service.metadata_store.count_chunks() == total_chunks_expected

    # 2. Verify Qdrant vectors
    assert indexing_service.qdrant_adapter.count_vectors() == total_chunks_expected


def test_indexing_idempotency_duplicate_handling(indexing_service: IndexingService) -> None:
    """Verify that re-indexing an identical document skips duplicate vector insertion."""
    file_path = FIXTURES_DIR / "employee_handbook.md"

    # Initial indexing
    res1 = indexing_service.index_file(file_path)
    assert res1.status == "indexed"
    assert res1.is_duplicate is False
    initial_vectors = indexing_service.qdrant_adapter.count_vectors()

    # Second indexing without force_reindex
    res2 = indexing_service.index_file(file_path)
    assert res2.status == "skipped_duplicate"
    assert res2.is_duplicate is True
    assert res2.document_id == res1.document_id

    # Vector count must NOT increase
    assert indexing_service.qdrant_adapter.count_vectors() == initial_vectors


def test_indexing_force_reindex(indexing_service: IndexingService) -> None:
    """Verify force_reindex overwrites existing vector records without duplication."""
    file_path = FIXTURES_DIR / "leave_policy.docx"

    res1 = indexing_service.index_file(file_path)
    initial_vectors = indexing_service.qdrant_adapter.count_vectors()

    # Re-index with force_reindex=True
    res2 = indexing_service.index_file(file_path, force_reindex=True)
    assert res2.status == "indexed"
    assert res2.is_duplicate is False

    # Vector count remains unchanged because point IDs are deterministic
    assert indexing_service.qdrant_adapter.count_vectors() == initial_vectors


def test_direct_vector_similarity_search(indexing_service: IndexingService) -> None:
    """Verify direct vector search on Qdrant returns semantically relevant chunks with metadata."""
    # Index all documents
    for path in FIXTURES_DIR.glob("*.*"):
        indexing_service.index_file(path)

    # Query 1: PTO / Leave question
    query_text = "How many days of paid time off or PTO do employees accrue annually?"
    query_vector = indexing_service.embedding_service.embed_text(query_text)
    hits = indexing_service.qdrant_adapter.search_vectors(query_vector=query_vector, limit=3)

    assert len(hits) > 0
    top_hit = hits[0]
    assert top_hit["payload"]["document_name"] == "leave_policy.docx"
    assert "20 days of paid time off" in top_hit["payload"]["text"]

    # Query 2: Password and encryption security question
    query_sec = "What is the minimum character length required for master passwords?"
    query_sec_vec = indexing_service.embedding_service.embed_text(query_sec)
    sec_hits = indexing_service.qdrant_adapter.search_vectors(query_vector=query_sec_vec, limit=3)

    assert len(sec_hits) > 0
    top_sec_hit = sec_hits[0]
    assert top_sec_hit["payload"]["document_name"] == "it_security_policy.pdf"
    assert top_sec_hit["payload"]["page_number"] == 1
    assert "16 characters" in top_sec_hit["payload"]["text"]
