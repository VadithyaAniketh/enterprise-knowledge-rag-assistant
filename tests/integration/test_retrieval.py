"""Integration tests for the hybrid retrieval pipeline (Dense + BM25 + RRF + Cross-Encoder Reranker)."""

from pathlib import Path
import pytest

from src.core.config import QdrantSettings, SQLiteSettings
from src.indexing.service import IndexingService
from src.ingestion.pipeline import IngestionPipeline
from src.retrieval.bm25 import BM25Retriever
from src.retrieval.dense import DenseRetriever
from src.retrieval.models import RetrievalFilter, RetrievalMode, RetrievalRequest
from src.retrieval.reranker import CrossEncoderReranker
from src.retrieval.service import RetrievalService
from src.storage.embeddings import EmbeddingService
from src.storage.qdrant_adapter import QdrantAdapter
from src.storage.sqlite_metadata import SQLiteMetadataStore

FIXTURES_DIR = Path("tests/fixtures/documents")


@pytest.fixture(scope="module")
def shared_embedding_service() -> EmbeddingService:
    """Shared EmbeddingService instance."""
    return EmbeddingService()


@pytest.fixture(scope="module")
def shared_reranker() -> CrossEncoderReranker:
    """Shared CrossEncoderReranker instance."""
    return CrossEncoderReranker()


@pytest.fixture
def retrieval_environment(
    tmp_path: Path,
    shared_embedding_service: EmbeddingService,
    shared_reranker: CrossEncoderReranker,
):
    """Set up a fully indexed environment with 4 documents in both Qdrant and BM25."""
    db_file = tmp_path / "retrieval_metadata.db"
    sqlite_store = SQLiteMetadataStore(settings=SQLiteSettings(db_path=str(db_file)))

    qdrant_adapter = QdrantAdapter(
        settings=QdrantSettings(host=":memory:", collection_name="retrieval_knowledge_base"),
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

    # Index all 4 sample documents
    sample_files = [
        FIXTURES_DIR / "employee_handbook.md",
        FIXTURES_DIR / "remote_work_policy.txt",
        FIXTURES_DIR / "leave_policy.docx",
        FIXTURES_DIR / "it_security_policy.pdf",
    ]
    for file_path in sample_files:
        assert file_path.exists()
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

    return retrieval_service


def test_hybrid_retrieval_leave_policy(retrieval_environment: RetrievalService) -> None:
    """Verify hybrid retrieval returns the exact leave policy chunk as rank 1."""
    req = RetrievalRequest(
        query="What is the annual paid time off (PTO) accrual policy?",
        top_k=3,
        mode=RetrievalMode.HYBRID,
    )
    response = retrieval_environment.retrieve(req)

    assert len(response.chunks) > 0
    top_chunk = response.chunks[0]
    assert top_chunk.document_name == "leave_policy.docx"
    assert "20 days of paid time off" in top_chunk.text
    assert top_chunk.final_rank == 1
    assert top_chunk.reranker_score is not None
    assert response.retrieval_method == "hybrid_reranked"
    assert response.total_latency_ms > 0


def test_hybrid_retrieval_exact_keyword_stipend(retrieval_environment: RetrievalService) -> None:
    """Verify BM25 + Dense retrieves the $500 remote work stipend."""
    req = RetrievalRequest(
        query="$500 technology stipend for ergonomics",
        top_k=3,
        mode=RetrievalMode.HYBRID,
    )
    response = retrieval_environment.retrieve(req)

    assert len(response.chunks) > 0
    top_chunk = response.chunks[0]
    assert top_chunk.document_name == "remote_work_policy.txt"
    assert "$500" in top_chunk.text


def test_dense_only_mode(retrieval_environment: RetrievalService) -> None:
    """Verify executing retrieval in dense_only mode."""
    req = RetrievalRequest(
        query="hardware encryption and password standards",
        top_k=2,
        mode=RetrievalMode.DENSE_ONLY,
    )
    response = retrieval_environment.retrieve(req)

    assert len(response.chunks) == 2
    assert response.retrieval_method == "dense_only"
    assert response.chunks[0].dense_score is not None
    assert response.chunks[0].bm25_score is None


def test_bm25_only_mode(retrieval_environment: RetrievalService) -> None:
    """Verify executing retrieval in bm25_only mode."""
    req = RetrievalRequest(
        query="phishing security@enterprise.corp",
        top_k=2,
        mode=RetrievalMode.BM25_ONLY,
    )
    response = retrieval_environment.retrieve(req)

    assert len(response.chunks) > 0
    assert response.retrieval_method == "bm25_only"
    assert response.chunks[0].bm25_score is not None
    assert response.chunks[0].dense_score is None


def test_rrf_only_mode(retrieval_environment: RetrievalService) -> None:
    """Verify executing retrieval in rrf_only mode without neural reranking."""
    req = RetrievalRequest(
        query="core working hours and collaboration",
        top_k=3,
        mode=RetrievalMode.RRF_ONLY,
    )
    response = retrieval_environment.retrieve(req)

    assert len(response.chunks) > 0
    assert response.retrieval_method == "hybrid_rrf"
    assert response.chunks[0].rrf_score is not None
    assert response.chunks[0].reranker_score is None


def test_retrieval_with_metadata_filter(retrieval_environment: RetrievalService) -> None:
    """Verify filtering retrieval by document format."""
    req = RetrievalRequest(
        query="confidentiality and policy",
        top_k=5,
        filter=RetrievalFilter(document_type="pdf"),
        mode=RetrievalMode.HYBRID,
    )
    response = retrieval_environment.retrieve(req)

    assert len(response.chunks) > 0
    for chunk in response.chunks:
        assert chunk.document_type == "pdf"
        assert chunk.document_name == "it_security_policy.pdf"
