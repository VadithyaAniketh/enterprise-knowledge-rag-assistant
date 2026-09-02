"""End-to-end integration tests for the full FastAPI application and RAG pipeline."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from src.api.app import app
from src.api.dependencies import (
    get_generation_service,
    get_indexing_service,
    get_qdrant_adapter,
    get_sqlite_store,
)
from src.core.config import QdrantSettings, SQLiteSettings
from src.generation.context import ContextEngineer
from src.generation.prompts import PromptBuilder
from src.generation.providers.mock_provider import MockLLMProvider
from src.generation.service import GenerationService
from src.indexing.service import IndexingService
from src.ingestion.pipeline import IngestionPipeline
from src.retrieval.bm25 import BM25Retriever
from src.retrieval.dense import DenseRetriever
from src.retrieval.reranker import CrossEncoderReranker
from src.retrieval.service import RetrievalService
from src.storage.embeddings import EmbeddingService
from src.storage.qdrant_adapter import QdrantAdapter
from src.storage.sqlite_metadata import SQLiteMetadataStore

FIXTURES_DIR = Path("tests/fixtures/documents")


@pytest.fixture(scope="module")
def shared_embedder():
    """Module-scoped embedding service."""
    return EmbeddingService()


@pytest.fixture(scope="module")
def shared_reranker():
    """Module-scoped reranker."""
    return CrossEncoderReranker()


@pytest.fixture
def e2e_client(tmp_path, shared_embedder, shared_reranker):
    """Provide TestClient wired with unified in-memory storage and mock LLM."""
    db_file = tmp_path / "e2e_api_metadata.db"
    sqlite_store = SQLiteMetadataStore(settings=SQLiteSettings(db_path=str(db_file)))
    qdrant_adapter = QdrantAdapter(
        settings=QdrantSettings(host=":memory:", collection_name="e2e_api_collection"),
        in_memory=True,
    )
    bm25_retriever = BM25Retriever()

    indexing_service = IndexingService(
        ingestion_pipeline=IngestionPipeline(chunk_size=350, chunk_overlap=50),
        embedding_service=shared_embedder,
        qdrant_adapter=qdrant_adapter,
        metadata_store=sqlite_store,
        bm25_retriever=bm25_retriever,
    )

    dense_ret = DenseRetriever(embedding_service=shared_embedder, qdrant_adapter=qdrant_adapter)
    retrieval_service = RetrievalService(
        dense_retriever=dense_ret,
        bm25_retriever=bm25_retriever,
        reranker=shared_reranker,
    )

    gen_service = GenerationService(
        retrieval_service=retrieval_service,
        context_engineer=ContextEngineer(default_max_chars=4000),
        prompt_builder=PromptBuilder(),
        llm_provider=MockLLMProvider(),
    )

    app.dependency_overrides[get_sqlite_store] = lambda: sqlite_store
    app.dependency_overrides[get_qdrant_adapter] = lambda: qdrant_adapter
    app.dependency_overrides[get_indexing_service] = lambda: indexing_service
    app.dependency_overrides[get_generation_service] = lambda: gen_service

    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


def test_full_rag_application_e2e_lifecycle(e2e_client: TestClient) -> None:
    """Test full application lifecycle: upload all documents, check status, query, verify citations, and delete."""
    # 1. Upload sample policy documents
    uploaded_doc_ids = []
    for doc_path in FIXTURES_DIR.glob("*.*"):
        with open(doc_path, "rb") as f:
            content = f.read()
        ext = doc_path.suffix.lower()
        mime = "application/pdf" if ext == ".pdf" else "application/octet-stream"

        files = {"file": (doc_path.name, content, mime)}
        upload_resp = e2e_client.post("/api/v1/documents/upload", files=files)
        assert upload_resp.status_code == 201
        data = upload_resp.json()
        assert data["status"] == "indexed"
        assert data["total_chunks"] > 0
        uploaded_doc_ids.append(data["document_id"])

    assert len(uploaded_doc_ids) == 4

    # 2. Check knowledge base status
    status_resp = e2e_client.get("/api/v1/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["total_documents_indexed"] == 4
    assert status_data["total_chunks_indexed"] > 0
    assert status_data["total_vectors_in_qdrant"] > 0

    # 3. Query: Equipment Stipend
    q1_resp = e2e_client.post(
        "/api/v1/query",
        json={"question": "What is the technology equipment stipend amount for remote home office setup?"},
    )
    assert q1_resp.status_code == 200
    q1_data = q1_resp.json()
    assert "$500" in q1_data["answer"]
    assert q1_data["is_grounded"] is True
    assert q1_data["has_sufficient_context"] is True
    assert len(q1_data["citations"]) > 0
    assert "remote_work_policy.txt" in q1_data["citations"][0]["document_name"]

    # 4. Query: Master Password Standards
    q2_resp = e2e_client.post(
        "/api/v1/query",
        json={"question": "What are the master password length rules and MFA requirements?"},
    )
    assert q2_resp.status_code == 200
    q2_data = q2_resp.json()
    assert "16 characters" in q2_data["answer"]
    assert q2_data["is_grounded"] is True
    assert "it_security_policy.pdf" in q2_data["citations"][0]["document_name"]

    # 5. Query: Unanswerable Question
    q3_resp = e2e_client.post(
        "/api/v1/query",
        json={"question": "What is the company stock trading and equity grant policy?"},
    )
    assert q3_resp.status_code == 200
    q3_data = q3_resp.json()
    assert q3_data["has_sufficient_context"] is False
    assert "does not contain sufficient information" in q3_data["answer"]

    # 6. Delete one document
    del_id = uploaded_doc_ids[0]
    del_resp = e2e_client.delete(f"/api/v1/documents/{del_id}")
    assert del_resp.status_code == 200

    # Verify status reflects 3 remaining documents
    status_after = e2e_client.get("/api/v1/status").json()
    assert status_after["total_documents_indexed"] == 3
