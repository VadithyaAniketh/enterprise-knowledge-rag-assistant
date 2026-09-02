"""Unit tests for FastAPI document upload, listing, and deletion endpoints."""

import io
import pytest
from fastapi.testclient import TestClient

from src.api.app import app
from src.api.dependencies import get_indexing_service, get_sqlite_store
from src.core.config import QdrantSettings, SQLiteSettings
from src.indexing.service import IndexingService
from src.ingestion.pipeline import IngestionPipeline
from src.retrieval.bm25 import BM25Retriever
from src.storage.embeddings import EmbeddingService
from src.storage.qdrant_adapter import QdrantAdapter
from src.storage.sqlite_metadata import SQLiteMetadataStore


@pytest.fixture
def client_with_isolated_storage(tmp_path):
    """Provide TestClient with isolated temporary SQLite store and in-memory Qdrant."""
    db_file = tmp_path / "test_api_metadata.db"
    sqlite_store = SQLiteMetadataStore(settings=SQLiteSettings(db_path=str(db_file)))
    qdrant_adapter = QdrantAdapter(
        settings=QdrantSettings(host=":memory:", collection_name="test_api_collection"),
        in_memory=True,
    )
    bm25_retriever = BM25Retriever()
    indexing_service = IndexingService(
        ingestion_pipeline=IngestionPipeline(chunk_size=300, chunk_overlap=30),
        embedding_service=EmbeddingService(),
        qdrant_adapter=qdrant_adapter,
        metadata_store=sqlite_store,
        bm25_retriever=bm25_retriever,
    )

    app.dependency_overrides[get_sqlite_store] = lambda: sqlite_store
    app.dependency_overrides[get_indexing_service] = lambda: indexing_service

    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


def test_upload_valid_markdown_document(client_with_isolated_storage: TestClient) -> None:
    """Verify uploading and indexing a valid Markdown document."""
    md_content = b"# Enterprise Security Policy\n\nAll passwords must be at least 16 characters long."
    files = {"file": ("security_policy.md", io.BytesIO(md_content), "text/markdown")}

    response = client_with_isolated_storage.post("/api/v1/documents/upload", files=files)
    assert response.status_code == 201

    data = response.json()
    assert data["document_name"] == "security_policy.md"
    assert data["document_type"] == "md"
    assert data["total_chunks"] >= 1
    assert data["total_vectors_indexed"] >= 1
    assert data["status"] == "indexed"
    assert data["is_duplicate"] is False


def test_upload_unsupported_file_extension(client_with_isolated_storage: TestClient) -> None:
    """Verify uploading an unsupported file format returns 400/422 error."""
    files = {"file": ("malicious_script.exe", io.BytesIO(b"binary payload"), "application/octet-stream")}

    response = client_with_isolated_storage.post("/api/v1/documents/upload", files=files)
    assert response.status_code in (400, 422)
    assert "Unsupported file format" in response.text


def test_upload_empty_file(client_with_isolated_storage: TestClient) -> None:
    """Verify uploading an empty 0-byte file returns validation error."""
    files = {"file": ("empty_policy.txt", io.BytesIO(b""), "text/plain")}

    response = client_with_isolated_storage.post("/api/v1/documents/upload", files=files)
    assert response.status_code in (400, 422)
    assert "empty" in response.text.lower()


def test_list_and_get_and_delete_document_flow(client_with_isolated_storage: TestClient) -> None:
    """Verify listing documents, getting details by ID, and deleting a document."""
    # 1. Upload document
    content = b"POLICY: Remote Work Policy\n\nEmployees receive a $500 home office stipend."
    files = {"file": ("remote_policy.txt", io.BytesIO(content), "text/plain")}
    upload_res = client_with_isolated_storage.post("/api/v1/documents/upload", files=files)
    assert upload_res.status_code == 201
    doc_id = upload_res.json()["document_id"]

    # 2. List documents
    list_res = client_with_isolated_storage.get("/api/v1/documents")
    assert list_res.status_code == 200
    docs = list_res.json()
    assert len(docs) == 1
    assert docs[0]["document_id"] == doc_id
    assert docs[0]["document_name"] == "remote_policy.txt"

    # 3. Get document by ID
    get_res = client_with_isolated_storage.get(f"/api/v1/documents/{doc_id}")
    assert get_res.status_code == 200
    assert get_res.json()["document_id"] == doc_id

    # 4. Get nonexistent document ID
    missing_res = client_with_isolated_storage.get("/api/v1/documents/nonexistent_doc_id")
    assert missing_res.status_code == 404

    # 5. Delete document
    del_res = client_with_isolated_storage.delete(f"/api/v1/documents/{doc_id}")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deleted"

    # Verify list is now empty
    list_res_after = client_with_isolated_storage.get("/api/v1/documents")
    assert len(list_res_after.json()) == 0
