"""SQLite metadata repository for tracking document and chunk states."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional
from src.core.config import SQLiteSettings, get_settings
from src.core.exceptions import StorageError
from src.core.logging import setup_logging
from src.ingestion.models import ProcessedDocument

logger = setup_logging()


class SQLiteMetadataStore:
    """Manages application metadata, document ingestion states, and chunk records in SQLite."""

    def __init__(self, settings: Optional[SQLiteSettings] = None) -> None:
        """Initialize SQLite database path and ensure directory structure."""
        if settings is None:
            app_settings = get_settings()
            settings = app_settings.sqlite
            if app_settings.qdrant.mode != "server":
                settings = settings.model_copy(update={"db_path": settings.local_db_path})
        self.settings = settings
        self.db_path = Path(self.settings.db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def _get_connection(self):
        """Commit/rollback each operation and always close the SQLite connection."""
        try:
            conn = sqlite3.connect(
                str(self.db_path),
                timeout=15.0,
                check_same_thread=False,
            )
            conn.row_factory = sqlite3.Row
            # Enable WAL mode for better concurrency and foreign keys
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            try:
                with conn:
                    yield conn
            finally:
                conn.close()
        except Exception as err:
            raise StorageError(f"SQLite metadata operation failed: {err}") from err

    def init_db(self) -> None:
        """Initialize schema tables and indexes if they do not exist."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Documents master table
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    document_id TEXT PRIMARY KEY,
                    document_name TEXT NOT NULL,
                    document_type TEXT NOT NULL,
                    source_path TEXT,
                    file_size_bytes INTEGER DEFAULT 0,
                    checksum_sha256 TEXT NOT NULL,
                    total_pages INTEGER,
                    total_sections INTEGER,
                    total_chunks INTEGER DEFAULT 0,
                    total_characters INTEGER DEFAULT 0,
                    status TEXT NOT NULL,
                    error_message TEXT,
                    custom_metadata_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

            # Document chunks metadata table
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS document_chunks (
                    chunk_id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    page_number INTEGER,
                    section_title TEXT,
                    char_count INTEGER NOT NULL,
                    word_count INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (document_id) REFERENCES documents (document_id) ON DELETE CASCADE
                );
                """
            )

            # Indexes for high-speed lookups
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_docs_checksum ON documents (checksum_sha256);"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_chunks_doc_id ON document_chunks (document_id);"
            )
            conn.commit()

    def record_document(
        self,
        processed_doc: ProcessedDocument,
        status: str = "indexed",
        error_message: Optional[str] = None,
    ) -> None:
        """Record or update document metadata and constituent chunks in a transaction."""
        now_iso = datetime.now(timezone.utc).isoformat()
        meta = processed_doc.metadata

        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Upsert document record
            cursor.execute(
                """
                INSERT INTO documents (
                    document_id, document_name, document_type, source_path,
                    file_size_bytes, checksum_sha256, total_pages, total_sections,
                    total_chunks, total_characters, status, error_message,
                    custom_metadata_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(document_id) DO UPDATE SET
                    document_name = excluded.document_name,
                    document_type = excluded.document_type,
                    source_path = excluded.source_path,
                    file_size_bytes = excluded.file_size_bytes,
                    checksum_sha256 = excluded.checksum_sha256,
                    total_pages = excluded.total_pages,
                    total_sections = excluded.total_sections,
                    total_chunks = excluded.total_chunks,
                    total_characters = excluded.total_characters,
                    status = excluded.status,
                    error_message = excluded.error_message,
                    custom_metadata_json = excluded.custom_metadata_json,
                    updated_at = excluded.updated_at;
                """,
                (
                    meta.document_id,
                    meta.document_name,
                    meta.document_type.value,
                    meta.source_path,
                    meta.file_size_bytes,
                    meta.checksum_sha256,
                    meta.total_pages,
                    meta.total_sections,
                    processed_doc.total_chunks,
                    processed_doc.total_characters,
                    status,
                    error_message,
                    json.dumps(meta.custom_metadata),
                    meta.created_at.isoformat() if hasattr(meta.created_at, "isoformat") else str(meta.created_at),
                    now_iso,
                ),
            )

            # Clear any previously existing chunks for this document_id (idempotent replacement)
            cursor.execute(
                "DELETE FROM document_chunks WHERE document_id = ?;",
                (meta.document_id,),
            )

            # Insert chunk metadata records
            for chunk in processed_doc.chunks:
                c_meta = chunk.metadata
                cursor.execute(
                    """
                    INSERT INTO document_chunks (
                        chunk_id, document_id, chunk_index, page_number,
                        section_title, char_count, word_count, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        chunk.chunk_id,
                        c_meta.document_id,
                        c_meta.chunk_index,
                        c_meta.page_number,
                        c_meta.section_title,
                        c_meta.char_count,
                        c_meta.word_count,
                        c_meta.ingestion_timestamp.isoformat() if hasattr(c_meta.ingestion_timestamp, "isoformat") else str(c_meta.ingestion_timestamp),
                    ),
                )

            conn.commit()

    def update_document_status(
        self,
        document_id: str,
        status: str,
        error_message: Optional[str] = None,
    ) -> bool:
        """Update processing status or error information for a document."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE documents
                SET status = ?, error_message = ?, updated_at = ?
                WHERE document_id = ?;
                """,
                (status, error_message, now_iso, document_id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def get_document(self, document_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve document metadata by document_id."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM documents WHERE document_id = ?;",
                (document_id,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            doc = dict(row)
            if doc.get("custom_metadata_json"):
                try:
                    doc["custom_metadata"] = json.loads(doc["custom_metadata_json"])
                except Exception:
                    doc["custom_metadata"] = {}
            return doc

    def get_document_by_checksum(self, checksum_sha256: str) -> Optional[Dict[str, Any]]:
        """Retrieve document metadata by SHA-256 checksum."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM documents WHERE checksum_sha256 = ?;",
                (checksum_sha256,),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def document_chunk_ids(self, document_id: str) -> set[str]:
        """Return expected chunk IDs; metadata alone is not recovery evidence."""
        with self._get_connection() as conn:
            return {row[0] for row in conn.execute(
                "SELECT chunk_id FROM document_chunks WHERE document_id = ?",
                (document_id,),
            )}

    def list_documents(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """List all tracked documents, optionally filtering by status."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if status:
                cursor.execute(
                    "SELECT * FROM documents WHERE status = ? ORDER BY created_at DESC;",
                    (status,),
                )
            else:
                cursor.execute(
                    "SELECT * FROM documents ORDER BY created_at DESC;"
                )
            return [dict(row) for row in cursor.fetchall()]

    def is_document_indexed(
        self,
        document_id: Optional[str] = None,
        checksum_sha256: Optional[str] = None,
    ) -> bool:
        """Check if a document exists and has status 'indexed'."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if document_id:
                cursor.execute(
                    "SELECT status FROM documents WHERE document_id = ?;",
                    (document_id,),
                )
            elif checksum_sha256:
                cursor.execute(
                    "SELECT status FROM documents WHERE checksum_sha256 = ?;",
                    (checksum_sha256,),
                )
            else:
                return False

            row = cursor.fetchone()
            return bool(row and row["status"] == "indexed")

    def count_documents(self) -> int:
        """Count total tracked documents."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) AS count FROM documents;")
            return cursor.fetchone()["count"]

    def count_chunks(self) -> int:
        """Count total tracked chunks."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) AS count FROM document_chunks;")
            return cursor.fetchone()["count"]

    def delete_document(self, document_id: str) -> bool:
        """Delete document and cascading chunk records."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM documents WHERE document_id = ?;", (document_id,))
            conn.commit()
            return cursor.rowcount > 0
