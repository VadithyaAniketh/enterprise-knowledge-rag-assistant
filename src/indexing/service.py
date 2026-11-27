"""Indexing service coordinating ingestion, embedding generation, Qdrant vector storage, and SQLite metadata."""

from pathlib import Path
import time
from typing import Any, Dict, Optional, Union

from src.core.exceptions import AppError, UnreadableDocumentError
from src.storage.coordination import synchronized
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

    @synchronized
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
            if existing_doc and self._complete_duplicate(existing_doc):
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

    @synchronized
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
            if existing_doc and self._complete_duplicate(existing_doc):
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

        if not processed_doc.chunks:
            raise UnreadableDocumentError("Document contains no readable text. Upload a searchable document or enable local PDF OCR.")
        replacing = False
        try:
            # Compute embeddings before replacing persisted records.
            chunks = processed_doc.chunks
            embeddings = self.embedding_service.embed_chunks(chunks)
            replacing = True
            self.metadata_store.record_document(processed_doc=processed_doc, status="processing")
            # Remove stale points when force-reindex changes the chunk boundaries.
            self.qdrant_adapter.delete_document_chunks(doc_id)
            vectors_indexed = self.qdrant_adapter.upsert_chunks(chunks, embeddings)
            self.metadata_store.update_document_status(document_id=doc_id, status="indexed")
            if self.bm25_retriever is not None:
                self.bm25_retriever.remove_document(doc_id)
                self.bm25_retriever.index_document(processed_doc)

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
            if replacing:
                # Compensate for partial writes; a failed operation is never indexed.
                if self.bm25_retriever is not None:
                    self.bm25_retriever.remove_document(doc_id)
                try:
                    self.qdrant_adapter.delete_document_chunks(doc_id)
                finally:
                    self.metadata_store.update_document_status(
                        document_id=doc_id, status="failed", error_message=str(err),
                    )
            elapsed = time.perf_counter() - start_time
            raise AppError(f"Indexing failed for '{doc_name}': {err}") from err

    def _complete_duplicate(self, document: Dict) -> bool:
        """Only skip when both persistent stores contain the complete document."""
        if document.get("status") != "indexed":
            return False
        chunks = self.qdrant_adapter.persisted_chunks(document["document_id"])
        expected = self.metadata_store.document_chunk_ids(document["document_id"])
        if len(chunks) != document["total_chunks"] or not expected:
            return False
        if {c.chunk_id for c in chunks} != expected or any(not c.text.strip() for c in chunks):
            return False
        if self.bm25_retriever is not None:
            self.bm25_retriever.remove_document(document["document_id"])
            self.bm25_retriever.index_chunks(chunks)
        return True

    @synchronized
    def delete_document(self, document_id: str) -> bool:
        """Remove document vectors from Qdrant, metadata from SQLite, and corpus from BM25."""
        previous = self.metadata_store.get_document(document_id)
        vectors_deleted = False
        try:
            self.metadata_store.update_document_status(document_id, status="deleting")
            self.qdrant_adapter.delete_document_chunks(document_id)
            vectors_deleted = True
            if self.bm25_retriever is not None:
                self.bm25_retriever.remove_document(document_id)
            self.metadata_store.delete_document(document_id)
            logger.info("Completely deleted document '%s'", document_id)
            return True
        except Exception as err:
            if not vectors_deleted and previous:
                self.metadata_store.update_document_status(document_id, status=previous["status"])
            logger.error("Failed to delete document '%s': %s", document_id, err)
            return False
