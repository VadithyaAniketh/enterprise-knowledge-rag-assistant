"""End-to-end document ingestion and chunking pipeline."""

import hashlib
import os
from pathlib import Path
from typing import Dict, Optional, Union

from src.core.config import IngestionSettings, get_settings
from src.core.exceptions import IngestionError, ValidationError
from src.core.logging import setup_logging
from src.ingestion.chunker import StructureAwareChunker
from src.ingestion.detector import DocumentDetector
from src.ingestion.models import (
    DocumentMetadata,
    DocumentType,
    ProcessedDocument,
)
from src.ingestion.parsers.base import BaseParser
from src.ingestion.parsers.docx_parser import DOCXParser
from src.ingestion.parsers.markdown_parser import MarkdownParser
from src.ingestion.parsers.pdf_parser import PDFParser
from src.ingestion.parsers.txt_parser import TXTParser

logger = setup_logging()


class IngestionPipeline:
    """Orchestrates file validation, format parsing, text normalization, and chunking."""

    def __init__(
        self,
        settings: Optional[IngestionSettings] = None,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
    ) -> None:
        """Initialize pipeline with configurable chunk parameters."""
        app_settings = get_settings().ingestion if settings is None else settings
        c_size = chunk_size if chunk_size is not None else app_settings.chunk_size
        c_overlap = chunk_overlap if chunk_overlap is not None else app_settings.chunk_overlap

        self.chunker = StructureAwareChunker(chunk_size=c_size, chunk_overlap=c_overlap)
        self.parsers: Dict[DocumentType, BaseParser] = {
            DocumentType.PDF: PDFParser(),
            DocumentType.DOCX: DOCXParser(),
            DocumentType.TXT: TXTParser(),
            DocumentType.MARKDOWN: MarkdownParser(),
        }

    @staticmethod
    def _generate_document_id(filename: str, checksum: str) -> str:
        """Generate a deterministic document ID from filename and checksum."""
        seed = f"{filename}::{checksum}"
        return f"doc_{hashlib.sha256(seed.encode('utf-8')).hexdigest()[:16]}"

    def process_file(
        self,
        file_path: Union[str, Path],
        document_id: Optional[str] = None,
        custom_metadata: Optional[Dict] = None,
    ) -> ProcessedDocument:
        """Process a document file from the filesystem.

        Args:
            file_path: Path to the target document.
            document_id: Optional custom document ID (generated deterministically if None).
            custom_metadata: Optional extra metadata dictionary.

        Returns:
            ProcessedDocument containing metadata and chunk list.
        """
        path = Path(file_path)
        doc_type, content, filename = DocumentDetector.detect_and_validate(file_path=path)
        return self._execute_pipeline(
            content=content,
            filename=filename,
            doc_type=doc_type,
            source_path=str(path.resolve()),
            document_id=document_id,
            custom_metadata=custom_metadata,
        )

    def process_bytes(
        self,
        content: bytes,
        filename: str,
        document_id: Optional[str] = None,
        custom_metadata: Optional[Dict] = None,
    ) -> ProcessedDocument:
        """Process document content from memory bytes.

        Args:
            content: Raw document byte content.
            filename: Original file name.
            document_id: Optional custom document ID.
            custom_metadata: Optional extra metadata dictionary.

        Returns:
            ProcessedDocument containing metadata and chunk list.
        """
        doc_type, content, filename = DocumentDetector.detect_and_validate(
            content=content, filename=filename
        )
        return self._execute_pipeline(
            content=content,
            filename=filename,
            doc_type=doc_type,
            source_path=None,
            document_id=document_id,
            custom_metadata=custom_metadata,
        )

    def _execute_pipeline(
        self,
        content: bytes,
        filename: str,
        doc_type: DocumentType,
        source_path: Optional[str],
        document_id: Optional[str],
        custom_metadata: Optional[Dict],
    ) -> ProcessedDocument:
        """Execute the ingestion, parsing, and chunking workflow."""
        checksum = DocumentDetector.compute_sha256(content)
        resolved_doc_id = (
            document_id
            if document_id is not None
            else self._generate_document_id(filename, checksum)
        )

        metadata = DocumentMetadata(
            document_id=resolved_doc_id,
            document_name=filename,
            document_type=doc_type,
            source_path=source_path,
            file_size_bytes=len(content),
            checksum_sha256=checksum,
            custom_metadata=custom_metadata or {},
        )

        parser = self.parsers.get(doc_type)
        if not parser:
            raise ValidationError(f"No registered parser for document type '{doc_type}'")

        logger.info(
            "Parsing document '%s' (ID: %s, Format: %s, Size: %d bytes)",
            filename,
            resolved_doc_id,
            doc_type.value,
            len(content),
        )

        extracted_doc = parser.parse(content=content, metadata=metadata)

        if not extracted_doc.elements and not extracted_doc.full_text:
            logger.warning(
                "Document '%s' yielded 0 text elements during parsing",
                filename,
            )

        chunks = self.chunker.chunk_document(extracted_doc)

        logger.info(
            "Document '%s' successfully processed into %d chunks (%d total chars)",
            filename,
            len(chunks),
            len(extracted_doc.full_text),
        )

        return ProcessedDocument(
            metadata=extracted_doc.metadata,
            chunks=chunks,
            total_chunks=len(chunks),
            total_characters=len(extracted_doc.full_text),
        )
