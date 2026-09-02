"""Data models and schemas for document ingestion and chunking."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class DocumentType(str, Enum):
    """Supported document formats."""

    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    MARKDOWN = "md"


class DocumentMetadata(BaseModel):
    """Metadata representing an ingested source document."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    document_id: str = Field(description="Unique deterministic ID for the document")
    document_name: str = Field(description="Original filename or document title")
    document_type: DocumentType = Field(description="Detected format of the document")
    source_path: Optional[str] = Field(default=None, description="Filesystem or URI source")
    file_size_bytes: int = Field(default=0, description="Raw file size in bytes")
    checksum_sha256: str = Field(description="SHA-256 hash of the raw document content")
    total_pages: Optional[int] = Field(
        default=None,
        description="Total pages if applicable (e.g. PDF)",
    )
    total_sections: Optional[int] = Field(
        default=None,
        description="Total detected sections",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp of document ingestion",
    )
    custom_metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Arbitrary additional key-value metadata",
    )


class ExtractedElement(BaseModel):
    """Atomic structural element extracted by a parser (paragraph, heading, page)."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    text: str = Field(description="Extracted raw text content")
    element_type: str = Field(
        default="paragraph",
        description="Type of structural element: heading, paragraph, page, list_item",
    )
    page_number: Optional[int] = Field(
        default=None,
        description="1-indexed page number if available (e.g. PDF)",
    )
    section_title: Optional[str] = Field(
        default=None,
        description="Immediate or enclosing section/heading title",
    )
    heading_level: Optional[int] = Field(
        default=None,
        description="Heading hierarchy level (1, 2, 3) if element is a heading",
    )


class ExtractedDocument(BaseModel):
    """Intermediate parsed representation of a document before chunking."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    metadata: DocumentMetadata = Field(description="Associated document metadata")
    elements: List[ExtractedElement] = Field(
        default_factory=list,
        description="Ordered list of extracted structural elements",
    )
    full_text: str = Field(default="", description="Aggregated normalized text")


class ChunkMetadata(BaseModel):
    """Metadata attached to an individual chunk, ready for Qdrant payload storage."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    document_id: str = Field(description="Parent document ID")
    document_name: str = Field(description="Parent document filename")
    document_type: DocumentType = Field(description="Document format")
    source_path: Optional[str] = Field(default=None, description="Source location")
    page_number: Optional[int] = Field(
        default=None,
        description="Page number where chunk originated",
    )
    section_title: Optional[str] = Field(
        default=None,
        description="Section title where chunk originated",
    )
    chunk_id: str = Field(description="Deterministic unique ID for this chunk")
    chunk_index: int = Field(description="0-indexed position of the chunk within the document")
    char_count: int = Field(description="Character count of chunk text")
    word_count: int = Field(description="Word count of chunk text")
    ingestion_timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Chunk creation timestamp",
    )


class DocumentChunk(BaseModel):
    """Final chunked unit of text with rich metadata."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    chunk_id: str = Field(description="Unique deterministic chunk identifier")
    chunk_index: int = Field(description="0-indexed chunk position")
    text: str = Field(description="Normalized chunk text content")
    metadata: ChunkMetadata = Field(description="Structured metadata payload")


class ProcessedDocument(BaseModel):
    """Final output of the ingestion and chunking pipeline."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    metadata: DocumentMetadata = Field(description="Document metadata")
    chunks: List[DocumentChunk] = Field(
        default_factory=list,
        description="Ordered list of generated chunks",
    )
    total_chunks: int = Field(default=0, description="Total number of chunks produced")
    total_characters: int = Field(default=0, description="Total normalized characters")
