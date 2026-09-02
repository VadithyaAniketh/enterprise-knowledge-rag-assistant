"""Document indexing package connecting ingestion, embeddings, and storage."""

from src.indexing.models import IndexingResult
from src.indexing.service import IndexingService

__all__ = [
    "IndexingResult",
    "IndexingService",
]
