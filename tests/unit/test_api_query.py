"""Unit tests for FastAPI RAG query endpoint."""

import io
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from src.api.app import app
from src.api.dependencies import get_generation_service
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


@pytest.fixture
def client_with_mock_rag(tmp_path):
    """Provide TestClient with populated RAG pipeline and deterministic MockLLMProvider."""
    db_file = tmp_path / "test_rag_metadata.db"
    sqlite_store = SQLiteMetadataStore(settings=SQLiteSettings(db_path=str(db_file)))
    qdrant_adapter = QdrantAdapter(
        settings=QdrantSettings(host=":memory:", collection_name="test_rag_collection"),
        in_memory=True,
    )
    bm25_retriever = BM25Retriever()
    embedding_service = EmbeddingService()
    reranker = CrossEncoderReranker()

    indexing_service = IndexingService(
        ingestion_pipeline=IngestionPipeline(chunk_size=300, chunk_overlap=30),
        embedding_service=embedding_service,
        qdrant_adapter=qdrant_adapter,
        metadata_store=sqlite_store,
        bm25_retriever=bm25_retriever,
    )

    # Index sample policy text
    docx_path = Path("tests/fixtures/documents/leave_policy.docx")
    with open(docx_path, "rb") as f:
        content = f.read()
    indexing_service.index_bytes(content, filename="leave_policy.docx")

    dense_ret = DenseRetriever(embedding_service=embedding_service, qdrant_adapter=qdrant_adapter)
    retrieval_service = RetrievalService(
        dense_retriever=dense_ret,
        bm25_retriever=bm25_retriever,
        reranker=reranker,
    )

    gen_service = GenerationService(
        retrieval_service=retrieval_service,
        context_engineer=ContextEngineer(default_max_chars=4000),
        prompt_builder=PromptBuilder(),
        llm_provider=MockLLMProvider(),
    )

    app.dependency_overrides[get_generation_service] = lambda: gen_service

    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


def test_query_endpoint_successful_grounded_answer(client_with_mock_rag: TestClient) -> None:
    """Verify querying the RAG endpoint returns a grounded answer with verified citations and source evidence."""
    payload = {
        "question": "What is the annual paid time off (PTO) policy?",
        "top_k": 3,
    }

    response = client_with_mock_rag.post("/api/v1/query", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["query"] == "What is the annual paid time off (PTO) policy?"
    assert "20 days of paid time off" in data["answer"]
    assert data["has_sufficient_context"] is True
    assert data["is_grounded"] is True
    assert len(data["citations"]) > 0
    assert len(data["sources"]) > 0

    top_citation = data["citations"][0]
    assert "leave_policy.docx" in top_citation["document_name"]
    assert top_citation["is_verified"] is True


def test_query_endpoint_empty_question_validation(client_with_mock_rag: TestClient) -> None:
    """Verify empty query string returns validation error."""
    payload = {"question": "   "}
    response = client_with_mock_rag.post("/api/v1/query", json=payload)
    assert response.status_code in (400, 422)


def test_query_endpoint_unanswerable_question_fallback(client_with_mock_rag: TestClient) -> None:
    """Verify asking about out-of-scope topics returns insufficient context fallback."""
    payload = {"question": "What is the company stock purchase discount?"}
    response = client_with_mock_rag.post("/api/v1/query", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["has_sufficient_context"] is False
    assert "does not contain sufficient information" in data["answer"]
