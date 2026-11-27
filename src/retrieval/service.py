"""Unified retrieval service orchestrating dense, sparse, RRF fusion, and Cross-Encoder reranking."""

import time
from typing import Optional, Union
from src.core.logging import setup_logging
from src.retrieval.bm25 import BM25Retriever
from src.retrieval.dense import DenseRetriever
from src.retrieval.fusion import ReciprocalRankFusion
from src.retrieval.models import (
    RetrievalMode,
    RetrievalRequest,
    RetrievalResponse,
    ScoredChunk,
)
from src.retrieval.reranker import CrossEncoderReranker, get_cross_encoder_reranker
from src.storage.embeddings import EmbeddingService, get_embedding_service
from src.storage.qdrant_adapter import QdrantAdapter
from src.storage.coordination import synchronized

logger = setup_logging()


class RetrievalService:
    """Orchestrates hybrid semantic-lexical search with rank fusion and neural reranking."""

    def __init__(
        self,
        dense_retriever: Optional[DenseRetriever] = None,
        bm25_retriever: Optional[BM25Retriever] = None,
        reranker: Optional[CrossEncoderReranker] = None,
        embedding_service: Optional[EmbeddingService] = None,
        qdrant_adapter: Optional[QdrantAdapter] = None,
    ) -> None:
        """Initialize retrieval pipeline with component retrievers and rerankers."""
        self.dense_retriever = dense_retriever or DenseRetriever(
            embedding_service=embedding_service or get_embedding_service(),
            qdrant_adapter=qdrant_adapter or QdrantAdapter(),
        )
        self.bm25_retriever = bm25_retriever or BM25Retriever()
        self.reranker = reranker or get_cross_encoder_reranker()

    @synchronized
    def retrieve(self, request: Union[str, RetrievalRequest]) -> RetrievalResponse:
        """Execute retrieval workflow based on request configuration.

        Args:
            request: Either a plain query string or a configured RetrievalRequest.

        Returns:
            RetrievalResponse with ranked chunks and latency breakdown.
        """
        if isinstance(request, str):
            req = RetrievalRequest(query=request)
        else:
            req = request

        total_start = time.perf_counter()
        filter_dict = req.filter.to_dict() if req.filter else None
        
        dense_latency_ms = 0.0
        bm25_latency_ms = 0.0
        fusion_latency_ms = 0.0
        rerank_latency_ms = 0.0

        # Branch based on retrieval mode
        if req.mode == RetrievalMode.DENSE_ONLY:
            t0 = time.perf_counter()
            dense_chunks = self.dense_retriever.retrieve(
                query=req.query,
                limit=req.top_k,
                filter_criteria=filter_dict,
            )
            dense_latency_ms = (time.perf_counter() - t0) * 1000.0
            
            total_elapsed_ms = (time.perf_counter() - total_start) * 1000.0
            return RetrievalResponse(
                query=req.query,
                chunks=dense_chunks,
                total_candidates=len(dense_chunks),
                retrieval_method="dense_only",
                dense_latency_ms=round(dense_latency_ms, 2),
                total_latency_ms=round(total_elapsed_ms, 2),
            )

        if req.mode == RetrievalMode.BM25_ONLY:
            t0 = time.perf_counter()
            bm25_chunks = self.bm25_retriever.retrieve(
                query=req.query,
                limit=req.top_k,
                filter_criteria=filter_dict,
            )
            bm25_latency_ms = (time.perf_counter() - t0) * 1000.0

            total_elapsed_ms = (time.perf_counter() - total_start) * 1000.0
            return RetrievalResponse(
                query=req.query,
                chunks=bm25_chunks,
                total_candidates=len(bm25_chunks),
                retrieval_method="bm25_only",
                bm25_latency_ms=round(bm25_latency_ms, 2),
                total_latency_ms=round(total_elapsed_ms, 2),
            )

        # Stage 1: Parallel Dense + BM25 Candidate Retrieval
        t_dense = time.perf_counter()
        dense_candidates = self.dense_retriever.retrieve(
            query=req.query,
            limit=req.candidate_k,
            filter_criteria=filter_dict,
        )
        dense_latency_ms = (time.perf_counter() - t_dense) * 1000.0

        t_bm25 = time.perf_counter()
        bm25_candidates = self.bm25_retriever.retrieve(
            query=req.query,
            limit=req.candidate_k,
            filter_criteria=filter_dict,
        )
        bm25_latency_ms = (time.perf_counter() - t_bm25) * 1000.0

        # Stage 2: Reciprocal Rank Fusion (RRF)
        t_fusion = time.perf_counter()
        fused_candidates = ReciprocalRankFusion.fuse(
            dense_results=dense_candidates,
            bm25_results=bm25_candidates,
            rrf_k=req.rrf_k,
            candidate_limit=req.candidate_k,
        )
        fusion_latency_ms = (time.perf_counter() - t_fusion) * 1000.0

        # If RRF_ONLY requested, truncate to top_k and return immediately
        if req.mode == RetrievalMode.RRF_ONLY or not req.enable_reranking:
            final_chunks = fused_candidates[:req.top_k]
            for idx, c in enumerate(final_chunks, 1):
                c.final_rank = idx
            total_elapsed_ms = (time.perf_counter() - total_start) * 1000.0
            return RetrievalResponse(
                query=req.query,
                chunks=final_chunks,
                total_candidates=len(fused_candidates),
                retrieval_method="hybrid_rrf",
                dense_latency_ms=round(dense_latency_ms, 2),
                bm25_latency_ms=round(bm25_latency_ms, 2),
                fusion_latency_ms=round(fusion_latency_ms, 2),
                total_latency_ms=round(total_elapsed_ms, 2),
            )

        # Stage 3: Cross-Encoder Reranking
        t_rerank = time.perf_counter()
        reranked_chunks = self.reranker.rerank(
            query=req.query,
            candidates=fused_candidates,
            top_k=req.top_k,
        )
        rerank_latency_ms = (time.perf_counter() - t_rerank) * 1000.0

        # Apply optional minimum score threshold
        if req.score_threshold is not None:
            reranked_chunks = [
                c for c in reranked_chunks
                if (c.score is not None and c.score >= req.score_threshold)
            ]

        total_elapsed_ms = (time.perf_counter() - total_start) * 1000.0
        return RetrievalResponse(
            query=req.query,
            chunks=reranked_chunks,
            total_candidates=len(fused_candidates),
            retrieval_method="hybrid_reranked",
            dense_latency_ms=round(dense_latency_ms, 2),
            bm25_latency_ms=round(bm25_latency_ms, 2),
            fusion_latency_ms=round(fusion_latency_ms, 2),
            rerank_latency_ms=round(rerank_latency_ms, 2),
            total_latency_ms=round(total_elapsed_ms, 2),
        )
