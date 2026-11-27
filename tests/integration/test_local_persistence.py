"""Local persistence checks: real databases, deterministic embeddings, no model downloads."""

from unittest.mock import patch
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from src.api import dependencies as deps
from src.api.app import create_app
from src.core.config import QdrantSettings, SQLiteSettings, get_settings
from src.core.exceptions import StorageError
from src.indexing.recovery import restore_bm25
from src.indexing.service import IndexingService
from src.ingestion.pipeline import IngestionPipeline
from src.retrieval.bm25 import BM25Retriever
from src.retrieval.models import RetrievalRequest
from src.storage.qdrant_adapter import QdrantAdapter
from src.storage.sqlite_metadata import SQLiteMetadataStore


class MockEmbeddings:
    def embed_text(self, text):
        words = text.lower()
        return [float(word in words) + 0.01 for word in ("zephyr", "travel", "security", "garden")]

    def embed_chunks(self, chunks):
        return [self.embed_text(chunk.text) for chunk in chunks]


@pytest.fixture
def local_api(tmp_path, monkeypatch):
    deps.clear_service_caches()
    monkeypatch.setenv("QDRANT_MODE", "local")
    monkeypatch.setenv("QDRANT_PATH", str(tmp_path / "vectors"))
    monkeypatch.setenv("LOCAL_METADATA_PATH", str(tmp_path / "metadata.db"))
    # These legacy settings must not override the new local storage pair.
    monkeypatch.setenv("QDRANT_URL", "http://127.0.0.1:6333")
    monkeypatch.setenv("SQLITE_DATABASE_PATH", str(tmp_path / "legacy-DO-NOT-OPEN.db"))
    get_settings.cache_clear()
    monkeypatch.setattr(deps, "get_embedding_service", MockEmbeddings)
    def no_llm():
        raise AssertionError("Storage lifecycle must not instantiate an LLM provider")
    monkeypatch.setattr(deps, "get_llm_provider", no_llm)
    yield create_app()
    deps.clear_service_caches()
    get_settings.cache_clear()
    assert not (tmp_path / "legacy-DO-NOT-OPEN.db").exists()


def upload(client, name, text):
    response = client.post("/api/v1/documents/upload", files={"file": (name, text.encode())})
    assert response.status_code == 201, response.text
    return response.json()


def test_api_upload_hybrid_restart_duplicate_delete(local_api):
    with TestClient(local_api) as client:
        document = upload(client, "travel.txt", "Zephyr travel allowance is forty dollars.")
        upload(client, "security.txt", "Security passwords require sixteen characters.")
        upload(client, "garden.txt", "Garden plants require weekly watering.")
        adapter = deps.get_qdrant_adapter()
        assert adapter is deps.get_indexing_service().qdrant_adapter
        retrieval = deps.get_retrieval_service()
        assert retrieval.dense_retriever.qdrant_adapter is adapter
        result = retrieval.retrieve(RetrievalRequest(query="zephyr", enable_reranking=False))
        assert result.chunks[0].document_id == document["document_id"]
        assert any(c.bm25_rank is not None for c in result.chunks)
        assert any(c.dense_rank is not None for c in result.chunks)
        status = client.get("/api/v1/status").json()
        assert status["status"] == "healthy"
        assert status["storage_mode"] == "local"
        assert status["bm25_chunks"] == status["total_vectors_in_qdrant"] == 3
    assert not adapter.check_health()

    # A fresh interpreter must restore BM25 without an embedding model or LLM.
    code = """
from fastapi.testclient import TestClient
from src.api.app import create_app
from src.api.dependencies import get_bm25_retriever
with TestClient(create_app()):
    assert get_bm25_retriever().retrieve('zephyr')[0].document_name == 'travel.txt'
print('CHILD_BM25_READY')
"""
    child = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, timeout=30)
    assert child.returncode == 0, child.stdout + child.stderr
    assert "CHILD_BM25_READY" in child.stdout

    with TestClient(local_api) as client:
        reopened = deps.get_qdrant_adapter()
        assert reopened is not adapter
        assert deps.get_bm25_retriever().retrieve("zephyr")[0].document_id == document["document_id"]
        result = deps.get_retrieval_service().retrieve(RetrievalRequest(query="zephyr", enable_reranking=False))
        assert result.chunks[0].document_id == document["document_id"]
        duplicate = upload(client, "renamed.txt", "Zephyr travel allowance is forty dollars.")
        assert duplicate["is_duplicate"] is True
        assert duplicate["document_id"] == document["document_id"]
        assert reopened.count_vectors() == 3
        assert client.delete("/api/v1/documents/" + document["document_id"]).status_code == 200
        assert deps.get_bm25_retriever().retrieve("zephyr") == []
        assert reopened.persisted_chunks(document["document_id"]) == []
        assert deps.get_sqlite_store().get_document(document["document_id"]) is None
    with TestClient(local_api) as client:
        assert client.get("/api/v1/status").json()["total_vectors_in_qdrant"] == 2
        assert deps.get_bm25_retriever().retrieve("zephyr") == []
        assert not upload(client, "travel.txt", "Zephyr travel allowance is forty dollars.")["is_duplicate"]


def service_at(tmp_path):
    adapter = QdrantAdapter(QdrantSettings(path=str(tmp_path / "qdrant"), mode="local"))
    store = SQLiteMetadataStore(SQLiteSettings(db_path=str(tmp_path / "metadata.db")))
    bm25 = BM25Retriever()
    service = IndexingService(
        embedding_service=MockEmbeddings(), qdrant_adapter=adapter,
        metadata_store=store, bm25_retriever=bm25,
    )
    return service, adapter, store, bm25


def test_reindex_replaces_stale_chunks_and_failed_embedding_preserves_prior_index(tmp_path):
    service, adapter, store, bm25 = service_at(tmp_path)
    try:
        service.index_bytes(b"Zephyr travel. " * 100, "test.txt", document_id="fixed")
        old_count = adapter.count_vectors()
        assert old_count > 1
        with patch.object(service.embedding_service, "embed_chunks", side_effect=RuntimeError("mock failure")):
            with pytest.raises(Exception, match="mock failure"):
                service.index_bytes(b"Changed text", "test.txt", document_id="fixed", force_reindex=True)
        assert adapter.count_vectors() == old_count
        assert store.get_document("fixed")["status"] == "indexed"
        service.index_bytes(b"Security garden policy.", "test.txt", document_id="fixed", force_reindex=True)
        assert adapter.count_vectors() == store.count_chunks() == bm25.count_chunks() == 1
        assert "Zephyr" not in adapter.persisted_chunks()[0].text
    finally:
        adapter.close()
    reopened = QdrantAdapter(QdrantSettings(path=str(tmp_path / "qdrant"), mode="local"))
    try:
        assert restore_bm25(store, reopened, BM25Retriever()) == 1
    finally:
        reopened.close()


def test_metadata_without_vectors_is_not_recovered_and_startup_releases_lock(local_api):
    store = deps.get_sqlite_store()
    document = IngestionPipeline().process_bytes(b"Legacy Zephyr text.", "legacy.txt")
    store.record_document(document, status="indexed")
    with pytest.raises(StorageError, match="Legacy metadata is not recovered"):
        with TestClient(local_api):
            pass
    reopened = QdrantAdapter(get_settings().qdrant)
    try:
        assert reopened.count_vectors() == 0
        assert store.count_documents() == 1
    finally:
        reopened.close()


def test_no_fallback_on_locked_path_and_close_allows_reopen(tmp_path):
    settings = QdrantSettings(path=str(tmp_path / "vectors"), mode="local")
    adapter = QdrantAdapter(settings)
    try:
        with pytest.raises(StorageError, match="Cannot open Qdrant in local mode"):
            QdrantAdapter(settings)
    finally:
        adapter.close()
    reopened = QdrantAdapter(settings)
    assert reopened.check_health()
    reopened.close()


def test_no_fallback_when_server_client_construction_fails():
    with patch("src.storage.qdrant_adapter.QdrantClient", side_effect=RuntimeError("unavailable")) as constructor:
        with pytest.raises(StorageError, match="Cannot open Qdrant in server mode"):
            QdrantAdapter(QdrantSettings(mode="server"))
        assert constructor.call_count == 1


def test_duplicate_repairs_missing_vectors_instead_of_claiming_recovery(tmp_path):
    service, adapter, store, bm25 = service_at(tmp_path)
    try:
        result = service.index_bytes(b"Zephyr travel policy.", "test.txt")
        adapter.delete_document_chunks(result.document_id)
        result = service.index_bytes(b"Zephyr travel policy.", "test.txt")
        assert not result.is_duplicate
        assert adapter.count_vectors() == store.count_chunks() == bm25.count_chunks() == 1
    finally:
        adapter.close()


def test_partial_upsert_is_compensated(tmp_path):
    service, adapter, store, bm25 = service_at(tmp_path)
    original = adapter.upsert_chunks
    def partial_failure(chunks, embeddings):
        original(chunks, embeddings)
        raise RuntimeError("failure after vector write")
    try:
        with patch.object(adapter, "upsert_chunks", side_effect=partial_failure):
            with pytest.raises(Exception, match="failure after vector write"):
                service.index_bytes(b"Zephyr travel policy.", "test.txt")
        assert adapter.count_vectors() == bm25.count_chunks() == 0
        assert store.list_documents()[0]["status"] == "failed"
        assert restore_bm25(store, adapter, bm25) == 0
    finally:
        adapter.close()


def test_failed_delete_can_be_retried_without_losing_the_index(tmp_path):
    service, adapter, store, bm25 = service_at(tmp_path)
    try:
        result = service.index_bytes(b"Zephyr travel policy.", "test.txt")
        with patch.object(adapter, "delete_document_chunks", side_effect=RuntimeError("delete unavailable")):
            assert not service.delete_document(result.document_id)
        assert store.get_document(result.document_id)["status"] == "indexed"
        assert adapter.count_vectors() == bm25.count_chunks() == 1
        assert restore_bm25(store, adapter, bm25) == 1
        assert service.delete_document(result.document_id)
        assert adapter.count_vectors() == store.count_chunks() == bm25.count_chunks() == 0
    finally:
        adapter.close()


def test_payload_without_actual_vector_is_not_recovered(tmp_path):
    service, adapter, store, bm25 = service_at(tmp_path)
    try:
        result = service.index_bytes(b"Zephyr travel policy.", "test.txt")
        chunk = adapter.persisted_chunks()[0]
        point_id = adapter.generate_point_id(result.document_id, chunk.chunk_id)
        adapter.client.delete_vectors(
            collection_name=adapter.collection_name, vectors=[""], points=[point_id], wait=True,
        )
        with pytest.raises(StorageError, match="no usable dense vector"):
            restore_bm25(store, adapter, bm25)
    finally:
        adapter.close()


def test_restore_reads_all_payload_pages(tmp_path):
    service, adapter, store, bm25 = service_at(tmp_path)
    service.ingestion_pipeline = IngestionPipeline(chunk_size=24, chunk_overlap=0)
    try:
        service.index_bytes(b"Zephyr travel policy. " * 300, "many.txt")
        expected = store.count_chunks()
        assert expected > 256
    finally:
        adapter.close()
    reopened = QdrantAdapter(QdrantSettings(path=str(tmp_path / "qdrant"), mode="local"))
    try:
        assert restore_bm25(store, reopened, BM25Retriever()) == expected
    finally:
        reopened.close()
