"""Reciprocal Rank Fusion (RRF) combiner for dense and sparse retrieval ranks."""

from typing import Dict, List, Optional
from src.retrieval.models import ScoredChunk


class ReciprocalRankFusion:
    """Combines ranked candidate lists from dense and sparse retrievers using RRF."""

    @staticmethod
    def fuse(
        dense_results: List[ScoredChunk],
        bm25_results: List[ScoredChunk],
        rrf_k: int = 60,
        candidate_limit: Optional[int] = None,
    ) -> List[ScoredChunk]:
        """Combine dense and BM25 ranked chunks using Reciprocal Rank Fusion.

        Formula:
            RRF(d) = sum(1 / (k + rank_m(d))) for each retrieval method m.

        Args:
            dense_results: Ranked list of chunks from dense vector retrieval.
            bm25_results: Ranked list of chunks from BM25 keyword retrieval.
            rrf_k: Smoothing parameter constant (default: 60).
            candidate_limit: Optional maximum number of fused candidates to return.

        Returns:
            List of fused ScoredChunk objects ranked by RRF score descending.
        """
        fused_map: Dict[str, ScoredChunk] = {}
        rrf_scores: Dict[str, float] = {}

        # 1. Process Dense Results
        for rank_idx, chunk in enumerate(dense_results, 1):
            cid = chunk.chunk_id
            score_contribution = 1.0 / (rrf_k + rank_idx)
            
            chunk_copy = chunk.model_copy()
            chunk_copy.dense_rank = rank_idx
            chunk_copy.dense_score = chunk.score

            fused_map[cid] = chunk_copy
            rrf_scores[cid] = score_contribution

        # 2. Process BM25 Results
        for rank_idx, chunk in enumerate(bm25_results, 1):
            cid = chunk.chunk_id
            score_contribution = 1.0 / (rrf_k + rank_idx)

            if cid in fused_map:
                # Merge into existing dense record
                existing = fused_map[cid]
                existing.bm25_rank = rank_idx
                existing.bm25_score = chunk.score
                rrf_scores[cid] += score_contribution
            else:
                # New entry from BM25
                chunk_copy = chunk.model_copy()
                chunk_copy.bm25_rank = rank_idx
                chunk_copy.bm25_score = chunk.score
                fused_map[cid] = chunk_copy
                rrf_scores[cid] = score_contribution

        # 3. Sort fused results descending by RRF score
        sorted_chunk_ids = sorted(
            rrf_scores.keys(),
            key=lambda cid: rrf_scores[cid],
            reverse=True,
        )

        fused_candidates: List[ScoredChunk] = []
        for final_idx, cid in enumerate(sorted_chunk_ids, 1):
            chunk = fused_map[cid]
            final_rrf_score = float(rrf_scores[cid])
            
            chunk.score = final_rrf_score
            chunk.rrf_score = final_rrf_score
            chunk.rrf_rank = final_idx
            chunk.final_rank = final_idx
            chunk.retrieval_method = "hybrid_rrf"
            
            fused_candidates.append(chunk)

        if candidate_limit is not None:
            fused_candidates = fused_candidates[:candidate_limit]

        return fused_candidates
