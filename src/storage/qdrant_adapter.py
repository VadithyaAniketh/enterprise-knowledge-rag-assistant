"""Qdrant vector database storage adapter and repository."""

import uuid
import math
from pathlib import Path
from typing import Any, Dict, List, Optional
from qdrant_client import QdrantClient
from qdrant_client.http import models

from src.core.config import QdrantSettings, get_settings
from src.core.exceptions import StorageError
from src.core.logging import setup_logging
from src.ingestion.models import DocumentChunk

logger = setup_logging()


class QdrantAdapter:
    """Manages connection, collection lifecycle, vector upserts, and payload querying in Qdrant."""

    def __init__(
        self,
        settings: Optional[QdrantSettings] = None,
        client: Optional[QdrantClient] = None,
        in_memory: bool = False,
    ) -> None:
        """Initialize Qdrant client adapter.

        Args:
            settings: Qdrant configuration settings.
            client: Optional injected QdrantClient instance (useful for unit testing).
            in_memory: If True, forces an in-memory client.
        """
        self.settings = settings or get_settings().qdrant
        self.collection_name = self.settings.collection_name

        self.mode = self.settings.mode
        self.path = None
        if in_memory or self.settings.host == ":memory:" or self.settings.url == ":memory:":
            self.mode = "memory"
        try:
            if client is not None:
                self.client = client
                self.mode = "injected"
            elif self.mode == "memory":
                self.client = QdrantClient(location=":memory:")
            elif self.mode == "local":
                self.path = str(Path(self.settings.path).resolve())
                self.client = QdrantClient(path=self.path)
            elif self.settings.url:
                self.client = QdrantClient(
                    url=self.settings.url, api_key=self.settings.api_key,
                    prefer_grpc=self.settings.prefer_grpc, timeout=10.0,
                )
            else:
                self.client = QdrantClient(
                    host=self.settings.host, port=self.settings.port,
                    grpc_port=self.settings.grpc_port, api_key=self.settings.api_key,
                    https=self.settings.https, prefer_grpc=self.settings.prefer_grpc,
                    timeout=10.0,
                )
        except Exception as err:
            raise StorageError(
                f"Cannot open Qdrant in {self.mode} mode. Check the storage path, "
                "permissions and whether another API process holds its lock."
            ) from err

    def close(self) -> None:
        """Flush persistent storage and release its exclusive directory lock."""
        self.client.close()

    def persisted_chunks(self, document_id: Optional[str] = None) -> List[DocumentChunk]:
        """Read the authoritative chunk text from vector point payloads, with pagination."""
        try:
            if not self.client.collection_exists(self.collection_name):
                return []
            query_filter = None
            if document_id is not None:
                query_filter = models.Filter(must=[models.FieldCondition(
                    key="document_id", match=models.MatchValue(value=document_id),
                )])
            chunks = []
            vector_size = self.client.get_collection(self.collection_name).config.params.vectors.size
            offset = None
            while True:
                points, offset = self.client.scroll(
                    collection_name=self.collection_name, scroll_filter=query_filter,
                    limit=256, offset=offset, with_payload=True, with_vectors=True,
                )
                for point in points:
                    if (not isinstance(point.vector, list) or len(point.vector) != vector_size
                            or not all(math.isfinite(value) for value in point.vector)):
                        raise StorageError("A persisted chunk has no usable dense vector.")
                    payload = dict(point.payload or {})
                    chunks.append(DocumentChunk(
                        chunk_id=payload["chunk_id"], chunk_index=payload["chunk_index"],
                        text=payload["text"], metadata=payload,
                    ))
                if offset is None:
                    return chunks
        except StorageError:
            raise
        except Exception as err:
            raise StorageError("Cannot restore chunk text from Qdrant payloads.") from err

    @staticmethod
    def generate_point_id(document_id: str, chunk_id: str) -> str:
        """Derive a deterministic UUIDv5 point ID for Qdrant storage."""
        seed = f"{document_id}::{chunk_id}"
        return str(uuid.uuid5(uuid.NAMESPACE_DNS, seed))

    def check_health(self) -> bool:
        """Verify the configured local, memory or server client is usable."""
        try:
            # Simple ping by listing collections
            self.client.get_collections()
            return True
        except Exception as err:
            logger.warning("Qdrant health check failed: %s", err)
            return False

    def ensure_collection(
        self,
        collection_name: Optional[str] = None,
        vector_size: int = 384,
        distance: models.Distance = models.Distance.COSINE,
    ) -> bool:
        """Ensure that the vector collection exists with the specified dimension and distance."""
        col_name = collection_name or self.collection_name
        try:
            collections_res = self.client.get_collections()
            existing_names = [c.name for c in collections_res.collections]

            if col_name not in existing_names:
                logger.info(
                    "Creating Qdrant collection '%s' (vector size: %d, distance: %s)...",
                    col_name,
                    vector_size,
                    distance.name,
                )
                self.client.create_collection(
                    collection_name=col_name,
                    vectors_config=models.VectorParams(
                        size=vector_size,
                        distance=distance,
                    ),
                )
                # Create payload indexes for frequent filtering fields
                self._create_payload_indexes(col_name)
                return True
            return False
        except Exception as err:
            raise StorageError(
                f"Failed to ensure Qdrant collection '{col_name}': {err}"
            ) from err

    def _create_payload_indexes(self, col_name: str) -> None:
        """Create keyword/integer payload indexes on metadata fields for fast filtering."""
        if self.mode != "server":
            return
        index_fields = [
            ("document_id", models.PayloadSchemaType.KEYWORD),
            ("document_type", models.PayloadSchemaType.KEYWORD),
            ("page_number", models.PayloadSchemaType.INTEGER),
        ]
        for field_name, schema_type in index_fields:
            try:
                self.client.create_payload_index(
                    collection_name=col_name,
                    field_name=field_name,
                    field_schema=schema_type,
                )
            except Exception as err:
                logger.debug(
                    "Payload index on '%s' in collection '%s' skipped or exists: %s",
                    field_name,
                    col_name,
                    err,
                )

    def upsert_chunks(
        self,
        chunks: List[DocumentChunk],
        embeddings: List[List[float]],
        collection_name: Optional[str] = None,
    ) -> int:
        """Upsert document chunks and dense embeddings into Qdrant with deterministic point IDs.

        Returns:
            Number of points successfully upserted.
        """
        if not chunks or not embeddings:
            return 0
        if len(chunks) != len(embeddings):
            raise StorageError(
                f"Chunks count ({len(chunks)}) does not match embeddings count ({len(embeddings)})"
            )

        col_name = collection_name or self.collection_name
        self.ensure_collection(col_name, vector_size=len(embeddings[0]))

        points: List[models.PointStruct] = []
        for chunk, embedding in zip(chunks, embeddings):
            c_meta = chunk.metadata
            point_id = self.generate_point_id(c_meta.document_id, chunk.chunk_id)

            payload = {
                "document_id": c_meta.document_id,
                "document_name": c_meta.document_name,
                "document_type": c_meta.document_type.value if hasattr(c_meta.document_type, "value") else str(c_meta.document_type),
                "source_path": c_meta.source_path,
                "page_number": c_meta.page_number,
                "section_title": c_meta.section_title,
                "chunk_id": chunk.chunk_id,
                "chunk_index": c_meta.chunk_index,
                "char_count": c_meta.char_count,
                "word_count": c_meta.word_count,
                "ingestion_timestamp": c_meta.ingestion_timestamp.isoformat() if hasattr(c_meta.ingestion_timestamp, "isoformat") else str(c_meta.ingestion_timestamp),
                "text": chunk.text,
            }

            points.append(
                models.PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload=payload,
                )
            )

        try:
            self.client.upsert(
                collection_name=col_name,
                points=points,
                wait=True,
            )
            logger.info("Successfully upserted %d vector points into Qdrant", len(points))
            return len(points)
        except Exception as err:
            raise StorageError(f"Failed to upsert points into Qdrant: {err}") from err

    def delete_document_chunks(
        self,
        document_id: str,
        collection_name: Optional[str] = None,
    ) -> int:
        """Delete all points associated with a specific document_id."""
        col_name = collection_name or self.collection_name
        try:
            if not self.client.collection_exists(col_name):
                return 0
            filter_condition = models.Filter(
                must=[
                    models.FieldCondition(
                        key="document_id",
                        match=models.MatchValue(value=document_id),
                    )
                ]
            )
            self.client.delete(
                collection_name=col_name,
                points_selector=models.FilterSelector(filter=filter_condition),
                wait=True,
            )
            logger.info("Deleted vector points for document_id '%s'", document_id)
            return 1
        except Exception as err:
            raise StorageError(
                f"Failed to delete chunks for document '{document_id}' from Qdrant: {err}"
            ) from err

    def search_vectors(
        self,
        query_vector: List[float],
        limit: int = 5,
        filter_criteria: Optional[Dict[str, Any]] = None,
        collection_name: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Perform vector similarity search against Qdrant, returning scored payload records."""
        col_name = collection_name or self.collection_name
        
        qdrant_filter = None
        if filter_criteria:
            conditions = []
            for key, val in filter_criteria.items():
                if val is not None:
                    conditions.append(
                        models.FieldCondition(
                            key=key,
                            match=models.MatchValue(value=val),
                        )
                    )
            if conditions:
                qdrant_filter = models.Filter(must=conditions)

        try:
            # Check if collection exists
            collections_res = self.client.get_collections()
            existing_names = [c.name for c in collections_res.collections]
            if col_name not in existing_names:
                logger.warning("Qdrant collection '%s' does not exist. Returning empty results.", col_name)
                return []

            # Use query_points (modern Qdrant client standard)
            response = self.client.query_points(
                collection_name=col_name,
                query=query_vector,
                limit=limit,
                query_filter=qdrant_filter,
                with_payload=True,
                with_vectors=False,
            )

            results: List[Dict[str, Any]] = []
            for hit in response.points:
                results.append(
                    {
                        "point_id": str(hit.id),
                        "score": hit.score,
                        "payload": hit.payload,
                    }
                )
            return results
        except Exception as err:
            raise StorageError(f"Vector search failed in Qdrant: {err}") from err

    def count_vectors(self, collection_name: Optional[str] = None) -> int:
        """Return total vector count in the collection."""
        col_name = collection_name or self.collection_name
        try:
            res = self.client.count(collection_name=col_name, exact=True)
            return res.count
        except Exception as err:
            if self.check_health() and not self.client.collection_exists(col_name):
                return 0
            raise StorageError("Cannot count Qdrant vectors.") from err
