"""Dense vector retrieval engine querying Qdrant using SentenceTransformer embeddings."""

from typing import Any, Dict, List, Optional
from src.core.exceptions import StorageError
from src.core.logging import setup_logging
from src.retrieval.models import ScoredChunk
from src.storage.embeddings import EmbeddingService, get_embedding_service
from src.storage.qdrant_adapter import QdrantAdapter

logger = setup_logging()


class DenseRetriever:
    """Performs dense semantic vector similarity retrieval against Qdrant."""

    def __init__(
        self,
        embedding_service: Optional[EmbeddingService] = None,
        qdrant_adapter: Optional[QdrantAdapter] = None,
    ) -> None:
        """Initialize dense retriever with embedding and Qdrant services."""
        self.embedding_service = embedding_service or get_embedding_service()
        self.qdrant_adapter = qdrant_adapter or QdrantAdapter()

    def retrieve(
        self,
        query: str,
        limit: int = 20,
        filter_criteria: Optional[Dict[str, Any]] = None,
    ) -> List[ScoredChunk]:
        """Generate query vector and retrieve nearest neighbor chunks from Qdrant.

        Args:
            query: User search query text.
            limit: Maximum candidate chunks to retrieve.
            filter_criteria: Optional dictionary of metadata filter keys.

        Returns:
            List of ScoredChunk objects ranked by cosine similarity.
        """
        if not query or not query.strip():
            return []

        try:
            # 1. Generate query embedding
            query_vector = self.embedding_service.embed_text(query.strip())

            # 2. Search Qdrant vector index
            hits = self.qdrant_adapter.search_vectors(
                query_vector=query_vector,
                limit=limit,
                filter_criteria=filter_criteria,
            )

            # 3. Format into typed ScoredChunk instances
            scored_chunks: List[ScoredChunk] = []
            for rank_idx, hit in enumerate(hits, 1):
                p = hit.get("payload", {})
                score = float(hit.get("score", 0.0))

                chunk = ScoredChunk(
                    chunk_id=p.get("chunk_id", str(hit.get("point_id"))),
                    document_id=p.get("document_id", "unknown"),
                    document_name=p.get("document_name", "unknown"),
                    document_type=p.get("document_type", "unknown"),
                    source_path=p.get("source_path"),
                    page_number=p.get("page_number"),
                    section_title=p.get("section_title"),
                    chunk_index=p.get("chunk_index", 0),
                    text=p.get("text", ""),
                    char_count=p.get("char_count", len(p.get("text", ""))),
                    word_count=p.get("word_count", len(p.get("text", "").split())),
                    score=score,
                    dense_score=score,
                    dense_rank=rank_idx,
                    final_rank=rank_idx,
                    retrieval_method="dense",
                )
                scored_chunks.append(chunk)

            return scored_chunks

        except Exception as err:
            logger.error("Dense vector retrieval failed: %s", err)
            raise StorageError(f"Dense vector retrieval error: {err}") from err
