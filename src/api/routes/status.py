"""FastAPI endpoint for operational health and knowledge base metrics."""

from fastapi import APIRouter, Depends

from src.api.dependencies import get_qdrant_adapter, get_sqlite_store, get_bm25_retriever
from src.retrieval.bm25 import BM25Retriever
from src.storage.coordination import synchronized
from src.api.schemas import KnowledgeBaseStatusResponse
from src.core.config import get_settings
from src.storage.qdrant_adapter import QdrantAdapter
from src.storage.sqlite_metadata import SQLiteMetadataStore

router = APIRouter(prefix="/api/v1/status", tags=["Status"])


@router.get(
    "",
    response_model=KnowledgeBaseStatusResponse,
    summary="Get knowledge base operational metrics and dependency health",
    description="Returns connectivity status for Qdrant, document counts, chunk counts, vector counts, and active model configurations.",
)
@synchronized
def get_knowledge_base_status(
    qdrant_adapter: QdrantAdapter = Depends(get_qdrant_adapter),
    metadata_store: SQLiteMetadataStore = Depends(get_sqlite_store),
    bm25: BM25Retriever = Depends(get_bm25_retriever),
) -> KnowledgeBaseStatusResponse:
    """Check knowledge base health and return counts."""
    settings = get_settings()

    qdrant_ok = qdrant_adapter.check_health()
    indexed = metadata_store.list_documents(status="indexed")
    total_docs = len(indexed)
    total_chunks = sum(d["total_chunks"] for d in indexed)
    total_vectors = qdrant_adapter.count_vectors() if qdrant_ok else 0

    complete = len(metadata_store.list_documents()) == total_docs
    system_status = "healthy" if complete and qdrant_ok and total_chunks == total_vectors == bm25.count_chunks() else "degraded"

    return KnowledgeBaseStatusResponse(
        status=system_status,
        api_version=settings.app.version,
        qdrant_connected=qdrant_ok,
        storage_mode=qdrant_adapter.mode,
        storage_path=qdrant_adapter.path,
        bm25_chunks=bm25.count_chunks(),
        total_documents_indexed=total_docs,
        total_chunks_indexed=total_chunks,
        total_vectors_in_qdrant=total_vectors,
        embedding_model=settings.embedding.model_name,
        llm_provider=settings.llm.provider,
        llm_model=settings.llm.model,
    )
