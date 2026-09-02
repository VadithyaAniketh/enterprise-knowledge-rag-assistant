"""Integration tests for grounded generation and citation verification."""

from pathlib import Path
import pytest

from src.core.config import QdrantSettings, SQLiteSettings
from src.generation.context import ContextEngineer
from src.generation.prompts import PromptBuilder
from src.generation.providers.mock_provider import MockLLMProvider
from src.generation.service import GenerationService, INSUFFICIENT_CONTEXT_MESSAGE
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
def shared_embedding_service() -> EmbeddingService:
    """Shared embedding service instance."""
    return EmbeddingService()


@pytest.fixture(scope="module")
def shared_reranker() -> CrossEncoderReranker:
    """Shared cross-encoder reranker instance."""
    return CrossEncoderReranker()


@pytest.fixture
def generation_service(
    tmp_path: Path,
    shared_embedding_service: EmbeddingService,
    shared_reranker: CrossEncoderReranker,
) -> GenerationService:
    """Create a fully wired GenerationService with indexed sample documents and deterministic mock LLM."""
    db_file = tmp_path / "gen_metadata.db"
    sqlite_store = SQLiteMetadataStore(settings=SQLiteSettings(db_path=str(db_file)))

    qdrant_adapter = QdrantAdapter(
        settings=QdrantSettings(host=":memory:", collection_name="gen_knowledge_base"),
        in_memory=True,
    )

    bm25_retriever = BM25Retriever()
    ingestion_pipeline = IngestionPipeline(chunk_size=350, chunk_overlap=50)

    indexing_service = IndexingService(
        ingestion_pipeline=ingestion_pipeline,
        embedding_service=shared_embedding_service,
        qdrant_adapter=qdrant_adapter,
        metadata_store=sqlite_store,
        bm25_retriever=bm25_retriever,
    )

    # Index all 4 synthetic documents
    for file_path in FIXTURES_DIR.glob("*.*"):
        indexing_service.index_file(file_path)

    dense_retriever = DenseRetriever(
        embedding_service=shared_embedding_service,
        qdrant_adapter=qdrant_adapter,
    )
    retrieval_service = RetrievalService(
        dense_retriever=dense_retriever,
        bm25_retriever=bm25_retriever,
        reranker=shared_reranker,
    )

    mock_llm = MockLLMProvider()

    return GenerationService(
        retrieval_service=retrieval_service,
        context_engineer=ContextEngineer(default_max_chars=4000),
        prompt_builder=PromptBuilder(),
        llm_provider=mock_llm,
    )


def test_generation_leave_policy_answer_and_citations(generation_service: GenerationService) -> None:
    """Verify end-to-end answering with verified citations for PTO policy."""
    query = "What is the annual paid time off (PTO) accrual policy?"
    response = generation_service.generate(query)

    assert response.has_sufficient_context is True
    assert "20 days of paid time off" in response.answer
    assert response.verified_citations_count > 0
    assert response.unverified_citations_count == 0
    assert response.is_grounded is True

    # Check citation target
    top_cit = response.citations[0]
    assert "leave_policy.docx" in top_cit.document_name
    assert top_cit.is_verified is True
    assert top_cit.chunk_id is not None
    assert response.total_latency_ms > 0


def test_generation_it_security_answer_and_citations(generation_service: GenerationService) -> None:
    """Verify answering with verified citations for password requirements."""
    query = "What are the master password standards and requirements?"
    response = generation_service.generate(query)

    assert response.has_sufficient_context is True
    assert "16 characters" in response.answer
    assert response.verified_citations_count > 0
    assert response.is_grounded is True

    # Check citation target
    top_cit = response.citations[0]
    assert "it_security_policy.pdf" in top_cit.document_name
    assert top_cit.is_verified is True


def test_generation_unanswerable_question_fallback(generation_service: GenerationService) -> None:
    """Verify that an unanswerable question produces a non-hallucinating fallback message."""
    query = "What is the company's stock trading and equity compensation policy?"
    response = generation_service.generate(query)

    assert response.has_sufficient_context is False
    assert INSUFFICIENT_CONTEXT_MESSAGE in response.answer
    assert response.verified_citations_count == 0
    assert response.is_grounded is True
