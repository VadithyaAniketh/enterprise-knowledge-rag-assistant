"""Data models for document indexing results."""

from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class IndexingResult(BaseModel):
    """Structured response from the indexing pipeline execution."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    document_id: str = Field(description="Unique deterministic ID for the document")
    document_name: str = Field(description="Filename of the indexed document")
    document_type: str = Field(description="Detected format (pdf, docx, txt, md)")
    total_chunks: int = Field(default=0, description="Total chunks extracted and parsed")
    total_vectors_indexed: int = Field(
        default=0,
        description="Total vectors successfully upserted into Qdrant",
    )
    duration_seconds: float = Field(
        default=0.0,
        description="Total elapsed pipeline processing time in seconds",
    )
    status: str = Field(
        default="indexed",
        description="Outcome status: indexed, skipped_duplicate, failed",
    )
    is_duplicate: bool = Field(
        default=False,
        description="Whether indexing was skipped due to existing identical checksum",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp of indexing completion",
    )
    error_message: Optional[str] = Field(
        default=None,
        description="Error details if indexing encountered a failure",
    )
