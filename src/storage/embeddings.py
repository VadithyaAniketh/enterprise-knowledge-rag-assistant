"""Embedding generation service utilizing Hugging Face sentence-transformers."""

from functools import lru_cache
from typing import List, Optional, Union
import numpy as np

from src.core.config import EmbeddingSettings, get_settings
from src.core.exceptions import StorageError
from src.core.logging import setup_logging
from src.ingestion.models import DocumentChunk

logger = setup_logging()


class EmbeddingService:
    """Generates dense vector embeddings using SentenceTransformer models."""

    def __init__(self, settings: Optional[EmbeddingSettings] = None) -> None:
        """Initialize embedding service with model settings."""
        self.settings = settings or get_settings().embedding
        self._model = None
        self._dimension: Optional[int] = None

    def _get_model(self):
        """Lazy load and cache the SentenceTransformer model."""
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer

                logger.info(
                    "Loading embedding model '%s' on device '%s'...",
                    self.settings.model_name,
                    self.settings.device,
                )
                self._model = SentenceTransformer(
                    model_name_or_path=self.settings.model_name,
                    device=self.settings.device,
                    cache_folder=self.settings.cache_folder,
                )
                # Support both modern get_embedding_dimension and legacy get_sentence_embedding_dimension
                if hasattr(self._model, "get_embedding_dimension"):
                    self._dimension = self._model.get_embedding_dimension()
                else:
                    self._dimension = self._model.get_sentence_embedding_dimension()

                logger.info(
                    "Embedding model loaded successfully (Vector dimension: %d)",
                    self._dimension,
                )
            except Exception as err:
                raise StorageError(
                    f"Failed to load embedding model '{self.settings.model_name}': {err}"
                ) from err
        return self._model

    @property
    def dimension(self) -> int:
        """Get the embedding vector dimension."""
        if self._dimension is None:
            model = self._get_model()
            if hasattr(model, "get_embedding_dimension"):
                self._dimension = model.get_embedding_dimension()
            else:
                self._dimension = model.get_sentence_embedding_dimension()
        return self._dimension

    def embed_text(self, text: str) -> List[float]:
        """Generate dense vector embedding for a single text string."""
        if not text or not text.strip():
            return [0.0] * self.dimension

        try:
            model = self._get_model()
            embedding = model.encode(
                text.strip(),
                convert_to_numpy=True,
                show_progress_bar=False,
                normalize_embeddings=True,
            )
            return embedding.tolist()
        except Exception as err:
            raise StorageError(f"Error generating embedding for text: {err}") from err

    def embed_chunks(
        self,
        chunks: List[Union[str, DocumentChunk]],
        batch_size: int = 32,
    ) -> List[List[float]]:
        """Generate dense vector embeddings for a list of chunks in batches.

        Preserves deterministic ordering between input chunks and output vectors.
        """
        if not chunks:
            return []

        texts = [c.text if isinstance(c, DocumentChunk) else c for c in chunks]
        cleaned_texts = [t.strip() if t and t.strip() else " " for t in texts]

        try:
            model = self._get_model()
            embeddings = model.encode(
                cleaned_texts,
                batch_size=batch_size,
                convert_to_numpy=True,
                show_progress_bar=False,
                normalize_embeddings=True,
            )
            return embeddings.tolist()
        except Exception as err:
            raise StorageError(
                f"Error generating batch embeddings for {len(chunks)} chunks: {err}"
            ) from err


@lru_cache()
def get_embedding_service() -> EmbeddingService:
    """Return cached singleton instance of EmbeddingService."""
    return EmbeddingService()
