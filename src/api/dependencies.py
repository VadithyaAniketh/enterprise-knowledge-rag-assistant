"""FastAPI dependency providers for shared service singletons."""

from functools import lru_cache
from src.core.config import get_settings
from src.generation.context import ContextEngineer
from src.generation.prompts import PromptBuilder
from src.generation.providers import get_llm_provider
from src.generation.service import GenerationService
from src.indexing.service import IndexingService
from src.ingestion.pipeline import IngestionPipeline
from src.retrieval.bm25 import BM25Retriever
from src.retrieval.dense import DenseRetriever
from src.retrieval.reranker import get_cross_encoder_reranker
from src.retrieval.service import RetrievalService
from src.storage.embeddings import get_embedding_service
from src.storage.qdrant_adapter import QdrantAdapter
from src.storage.sqlite_metadata import SQLiteMetadataStore


@lru_cache()
def get_sqlite_store() -> SQLiteMetadataStore:
    """Return shared SQLiteMetadataStore instance."""
    return SQLiteMetadataStore()


@lru_cache()
def get_qdrant_adapter() -> QdrantAdapter:
    """Return shared QdrantAdapter instance."""
    return QdrantAdapter()


@lru_cache()
def get_bm25_retriever() -> BM25Retriever:
    """Return shared BM25Retriever instance."""
    return BM25Retriever()


@lru_cache()
def get_indexing_service() -> IndexingService:
    """Return shared IndexingService instance synchronized with BM25."""
    return IndexingService(
        ingestion_pipeline=IngestionPipeline(),
        embedding_service=get_embedding_service(),
        qdrant_adapter=get_qdrant_adapter(),
        metadata_store=get_sqlite_store(),
        bm25_retriever=get_bm25_retriever(),
    )


@lru_cache()
def get_retrieval_service() -> RetrievalService:
    """Return shared RetrievalService instance."""
    dense_ret = DenseRetriever(
        embedding_service=get_embedding_service(),
        qdrant_adapter=get_qdrant_adapter(),
    )
    return RetrievalService(
        dense_retriever=dense_ret,
        bm25_retriever=get_bm25_retriever(),
        reranker=get_cross_encoder_reranker(),
    )


@lru_cache()
def get_generation_service() -> GenerationService:
    """Return shared GenerationService instance."""
    settings = get_settings()
    return GenerationService(
        retrieval_service=get_retrieval_service(),
        context_engineer=ContextEngineer(default_max_chars=settings.ingestion.chunk_size * 8),
        prompt_builder=PromptBuilder(),
        llm_provider=get_llm_provider(),
    )


def clear_service_caches() -> None:
    """Drop references after shutdown so a restart opens a new client and BM25 index."""
    for factory in (
        get_generation_service, get_retrieval_service, get_indexing_service,
        get_bm25_retriever, get_qdrant_adapter, get_sqlite_store,
    ):
        factory.cache_clear()
