"""Indexing service coordinating ingestion, embedding generation, Qdrant vector storage, and SQLite metadata."""

from pathlib import Path
import time
from typing import Any, Dict, Optional, Union

from src.core.exceptions import AppError
from src.core.logging import setup_logging
from src.indexing.models import IndexingResult
from src.ingestion.detector import DocumentDetector
from src.ingestion.models import ProcessedDocument
from src.ingestion.pipeline import IngestionPipeline
from src.storage.embeddings import EmbeddingService, get_embedding_service
from src.storage.qdrant_adapter import QdrantAdapter
from src.storage.sqlite_metadata import SQLiteMetadataStore

logger = setup_logging()


class IndexingService:
    """Orchestrates document ingestion, dense vector embedding, Qdrant upserts, and SQLite persistence."""

    def __init__(
        self,
        ingestion_pipeline: Optional[IngestionPipeline] = None,
        embedding_service: Optional[EmbeddingService] = None,
        qdrant_adapter: Optional[QdrantAdapter] = None,
        metadata_store: Optional[SQLiteMetadataStore] = None,
        bm25_retriever: Optional[Any] = None,
    ) -> None:
        """Initialize all sub-services for the indexing pipeline."""
        self.ingestion_pipeline = ingestion_pipeline or IngestionPipeline()
        self.embedding_service = embedding_service or get_embedding_service()
        self.qdrant_adapter = qdrant_adapter or QdrantAdapter()
        self.metadata_store = metadata_store or SQLiteMetadataStore()
        self.bm25_retriever = bm25_retriever

    def index_file(
        self,
        file_path: Union[str, Path],
        document_id: Optional[str] = None,
        force_reindex: bool = False,
        custom_metadata: Optional[Dict] = None,
    ) -> IndexingResult:
        """Index a document from the filesystem into Qdrant and SQLite.

        Args:
            file_path: Path to the target document.
            document_id: Optional custom document ID.
            force_reindex: If True, re-indexes and overwrites existing vector records.
            custom_metadata: Optional extra metadata dictionary.

        Returns:
            IndexingResult detailing chunks processed, vectors indexed, and duration.
        """
        start_time = time.perf_counter()
        path = Path(file_path)

        # 1. Validate file and compute checksum for idempotency check
        _, content, filename = DocumentDetector.detect_and_validate(file_path=path)
        checksum = DocumentDetector.compute_sha256(content)

        # 2. Check if already indexed (Idempotency)
        if not force_reindex:
            existing_doc = self.metadata_store.get_document_by_checksum(checksum)
            if existing_doc and existing_doc.get("status") == "indexed":
                elapsed = time.perf_counter() - start_time
                logger.info(
                    "Document '%s' (checksum: %s...) is already indexed with ID '%s'. Skipping.",
                    filename,
                    checksum[:8],
                    existing_doc["document_id"],
                )
                return IndexingResult(
                    document_id=existing_doc["document_id"],
                    document_name=existing_doc["document_name"],
                    document_type=existing_doc["document_type"],
                    total_chunks=existing_doc["total_chunks"],
                    total_vectors_indexed=existing_doc["total_chunks"],
                    duration_seconds=round(elapsed, 4),
                    status="skipped_duplicate",
                    is_duplicate=True,
                )

        # 3. Execute ingestion pipeline
        processed_doc = self.ingestion_pipeline.process_file(
            file_path=path,
            document_id=document_id,
            custom_metadata=custom_metadata,
        )

        return self._index_processed_document(
            processed_doc=processed_doc,
            start_time=start_time,
        )

    def index_bytes(
        self,
        content: bytes,
        filename: str,
        document_id: Optional[str] = None,
        force_reindex: bool = False,
        custom_metadata: Optional[Dict] = None,
    ) -> IndexingResult:
        """Index a document from raw in-memory bytes into Qdrant and SQLite."""
        start_time = time.perf_counter()
        checksum = DocumentDetector.compute_sha256(content)

        # Check idempotency
        if not force_reindex:
            existing_doc = self.metadata_store.get_document_by_checksum(checksum)
            if existing_doc and existing_doc.get("status") == "indexed":
                elapsed = time.perf_counter() - start_time
                logger.info(
                    "Document '%s' is already indexed with ID '%s'. Skipping.",
                    filename,
                    existing_doc["document_id"],
                )
                return IndexingResult(
                    document_id=existing_doc["document_id"],
                    document_name=existing_doc["document_name"],
                    document_type=existing_doc["document_type"],
                    total_chunks=existing_doc["total_chunks"],
                    total_vectors_indexed=existing_doc["total_chunks"],
                    duration_seconds=round(elapsed, 4),
                    status="skipped_duplicate",
                    is_duplicate=True,
                )

        processed_doc = self.ingestion_pipeline.process_bytes(
            content=content,
            filename=filename,
            document_id=document_id,
            custom_metadata=custom_metadata,
        )

        return self._index_processed_document(
            processed_doc=processed_doc,
            start_time=start_time,
        )

    def _index_processed_document(
        self,
        processed_doc: ProcessedDocument,
        start_time: float,
    ) -> IndexingResult:
        """Embed chunks, upsert vectors to Qdrant, update SQLite, and sync BM25."""
        doc_id = processed_doc.metadata.document_id
        doc_name = processed_doc.metadata.document_name
        doc_type = processed_doc.metadata.document_type.value

        try:
            # Mark processing state in SQLite
            self.metadata_store.record_document(
                processed_doc=processed_doc,
                status="processing",
            )

            # Generate batch dense embeddings
            chunks = processed_doc.chunks
            if chunks:
                logger.info("Generating embeddings for %d chunks of '%s'...", len(chunks), doc_name)
                embeddings = self.embedding_service.embed_chunks(chunks)

                # Upsert into Qdrant vector database
                vectors_indexed = self.qdrant_adapter.upsert_chunks(
                    chunks=chunks,
                    embeddings=embeddings,
                )

                # Synchronize with BM25 if retriever attached
                if self.bm25_retriever is not None:
                    self.bm25_retriever.index_document(processed_doc)
            else:
                vectors_indexed = 0

            # Update SQLite status to indexed
            self.metadata_store.update_document_status(
                document_id=doc_id,
                status="indexed",
            )

            elapsed = time.perf_counter() - start_time
            logger.info(
                "Document '%s' indexed successfully: %d vectors in %.2fs",
                doc_name,
                vectors_indexed,
                elapsed,
            )

            return IndexingResult(
                document_id=doc_id,
                document_name=doc_name,
                document_type=doc_type,
                total_chunks=len(chunks),
                total_vectors_indexed=vectors_indexed,
                duration_seconds=round(elapsed, 4),
                status="indexed",
                is_duplicate=False,
            )

        except Exception as err:
            logger.error("Failed to index document '%s': %s", doc_name, err)
            self.metadata_store.update_document_status(
                document_id=doc_id,
                status="failed",
                error_message=str(err),
            )
            elapsed = time.perf_counter() - start_time
            raise AppError(f"Indexing failed for '{doc_name}': {err}") from err

    def delete_document(self, document_id: str) -> bool:
        """Remove document vectors from Qdrant, metadata from SQLite, and corpus from BM25."""
        try:
            self.qdrant_adapter.delete_document_chunks(document_id)
            self.metadata_store.delete_document(document_id)
            if self.bm25_retriever is not None:
                self.bm25_retriever.remove_document(document_id)
            logger.info("Completely deleted document '%s'", document_id)
            return True
        except Exception as err:
            logger.error("Failed to delete document '%s': %s", document_id, err)
            return False
