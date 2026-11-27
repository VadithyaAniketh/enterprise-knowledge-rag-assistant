"""Cross-Encoder reranking engine utilizing Hugging Face transformer models."""

from functools import lru_cache
from typing import List, Optional
from src.core.config import RerankerSettings, get_settings
from src.core.exceptions import StorageError
from src.core.logging import setup_logging
from src.retrieval.models import ScoredChunk

logger = setup_logging()


class CrossEncoderReranker:
    """Re-scores and re-ranks candidate chunks using a deep Cross-Encoder transformer model."""

    def __init__(self, settings: Optional[RerankerSettings] = None) -> None:
        """Initialize reranker with model settings."""
        self.settings = settings or get_settings().reranker
        self._model = None

    def _get_model(self):
        """Lazy load and cache the CrossEncoder model."""
        if self._model is None:
            try:
                from sentence_transformers import CrossEncoder

                logger.info(
                    "Loading Cross-Encoder model '%s' on device '%s'...",
                    self.settings.model_name,
                    self.settings.device,
                )
                self._model = CrossEncoder(
                    model_name=self.settings.model_name,
                    device=self.settings.device,
                    cache_folder=self.settings.cache_folder,
                )
                logger.info("Cross-Encoder model loaded successfully.")
            except Exception as err:
                raise StorageError(
                    f"Failed to load Cross-Encoder model '{self.settings.model_name}': {err}"
                ) from err
        return self._model

    def rerank(
        self,
        query: str,
        candidates: List[ScoredChunk],
        top_k: int = 5,
        batch_size: int = 32,
    ) -> List[ScoredChunk]:
        """Perform deep cross-attention scoring on (query, chunk_text) pairs and return top-k chunks.

        Args:
            query: User search query text.
            candidates: Candidate chunks from upstream retrieval/fusion stages.
            top_k: Number of final top chunks to retain.
            batch_size: Inference batch size.

        Returns:
            List of ScoredChunk objects ranked by cross-encoder relevance score descending.
        """
        if not candidates or not query or not query.strip():
            return []

        try:
            model = self._get_model()

            # Form (query, chunk_text) pairs
            pairs = [(query.strip(), c.text) for c in candidates]

            # Compute cross-encoder relevance logits
            raw_scores = model.predict(
                pairs,
                batch_size=batch_size,
                show_progress_bar=False,
            )

            # Attach scores to cloned candidate objects
            scored_candidates: List[ScoredChunk] = []
            for candidate, score in zip(candidates, raw_scores):
                chunk_copy = candidate.model_copy()
                rerank_score = float(score)
                chunk_copy.reranker_score = rerank_score
                chunk_copy.score = rerank_score
                scored_candidates.append(chunk_copy)

            # Sort descending by cross-encoder score
            scored_candidates.sort(key=lambda c: c.reranker_score or -999.0, reverse=True)

            # Truncate to top_k and update final rank
            top_results = scored_candidates[:top_k]
            for final_idx, chunk in enumerate(top_results, 1):
                chunk.final_rank = final_idx
                chunk.retrieval_method = "hybrid_reranked"

            return top_results

        except Exception as err:
            logger.error("Cross-Encoder reranking failed: %s", err)
            raise StorageError(f"Reranking error: {err}") from err


@lru_cache()
def get_cross_encoder_reranker() -> CrossEncoderReranker:
    """Return cached singleton instance of CrossEncoderReranker."""
    return CrossEncoderReranker()
