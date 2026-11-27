"""Pydantic request and response schemas for REST API endpoints."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


# ==============================================================================
# Document Management Schemas
# ==============================================================================

class DocumentUploadResponse(BaseModel):
    """Response returned upon document upload and indexing completion."""

    model_config = ConfigDict(populate_by_name=True)

    document_id: str = Field(description="Unique deterministic ID for the document")
    document_name: str = Field(description="Uploaded filename")
    document_type: str = Field(description="Format (pdf, docx, txt, md)")
    total_chunks: int = Field(description="Total chunks parsed and extracted")
    total_vectors_indexed: int = Field(description="Total vectors stored in Qdrant")
    status: str = Field(description="Indexing outcome status (indexed, skipped_duplicate, failed)")
    is_duplicate: bool = Field(description="Whether file was skipped as an existing identical duplicate")
    duration_seconds: float = Field(description="Processing elapsed time in seconds")


class DocumentItemResponse(BaseModel):
    """Detailed metadata for a tracked document in the knowledge base."""

    model_config = ConfigDict(populate_by_name=True)

    document_id: str = Field(description="Unique document ID")
    document_name: str = Field(description="Filename")
    document_type: str = Field(description="File format")
    source_path: Optional[str] = Field(default=None, description="Original source path")
    file_size_bytes: int = Field(default=0, description="File size in bytes")
    checksum_sha256: str = Field(description="SHA-256 content checksum")
    total_pages: Optional[int] = Field(default=None, description="Total pages if PDF")
    total_sections: Optional[int] = Field(default=None, description="Total sections parsed")
    total_chunks: int = Field(default=0, description="Total chunks in database")
    total_characters: int = Field(default=0, description="Total characters extracted")
    status: str = Field(description="Lifecycle status: processing, indexed, failed")
    error_message: Optional[str] = Field(default=None, description="Error details if failed")
    created_at: str = Field(description="UTC creation timestamp")
    updated_at: str = Field(description="UTC update timestamp")


# ==============================================================================
# Query & Generation Schemas
# ==============================================================================

class QueryApiRequest(BaseModel):
    """Request payload for submitting a natural language query to the RAG assistant."""

    model_config = ConfigDict(populate_by_name=True)

    question: str = Field(min_length=1, max_length=2000, description="Natural language user question")
    top_k: int = Field(default=5, ge=1, le=20, description="Number of top source chunks to retrieve")
    max_context_chars: int = Field(default=4000, ge=500, le=16000, description="Character budget for context")
    relevance_threshold: Optional[float] = Field(
        default=None,
        description="Minimum score threshold for context sufficiency (None disables thresholding)",
    )


class CitationItem(BaseModel):
    """Structured inline citation metadata."""

    model_config = ConfigDict(populate_by_name=True)

    document_name: str = Field(description="Referenced document name")
    page_number: Optional[int] = Field(default=None, description="Page number if applicable")
    section_title: Optional[str] = Field(default=None, description="Section heading title")
    chunk_id: Optional[str] = Field(default=None, description="Matched chunk ID in knowledge base")
    raw_citation: str = Field(description="Exact raw citation tag in text")
    is_verified: bool = Field(description="Whether citation accurately maps to a retrieved source")
    verification_reason: Optional[str] = Field(default=None, description="Verification reason or error")


class SourceEvidenceItem(BaseModel):
    """Supporting source evidence block provided to the user interface."""

    model_config = ConfigDict(populate_by_name=True)

    source_index: int = Field(description="1-indexed source reference number")
    document_name: str = Field(description="Source document name")
    document_type: str = Field(description="Source format (pdf, docx, txt, md)")
    page_number: Optional[int] = Field(default=None, description="Page number if applicable")
    section_title: Optional[str] = Field(default=None, description="Section heading")
    chunk_id: str = Field(description="Deterministic chunk identifier")
    score: float = Field(description="Composite relevance score")
    text: str = Field(description="Supporting chunk text content")


class LatencyBreakdown(BaseModel):
    """Fine-grained latency metrics in milliseconds."""

    model_config = ConfigDict(populate_by_name=True)

    retrieval_ms: float = Field(default=0.0, description="Hybrid retrieval latency")
    context_ms: float = Field(default=0.0, description="Context engineering latency")
    generation_ms: float = Field(default=0.0, description="LLM synthesis latency")
    verification_ms: float = Field(default=0.0, description="Citation verification latency")
    total_ms: float = Field(default=0.0, description="End-to-end latency")


class QueryApiResponse(BaseModel):
    """Comprehensive response returned by the RAG query endpoint."""

    model_config = ConfigDict(populate_by_name=True)

    query: str = Field(description="Original user question")
    answer: str = Field(description="Grounded natural language answer")
    citations: List[CitationItem] = Field(default_factory=list, description="Extracted and verified citations")
    sources: List[SourceEvidenceItem] = Field(default_factory=list, description="Supporting context chunks")
    is_grounded: bool = Field(description="True if all citations are verified against source blocks")
    has_sufficient_context: bool = Field(
        description="False if context lacked sufficient evidence to answer the question"
    )
    model_name: str = Field(description="LLM model used for synthesis")
    provider: str = Field(description="LLM provider name")
    latency: LatencyBreakdown = Field(description="Latency breakdown in milliseconds")


# ==============================================================================
# Status & Operational Health Schemas
# ==============================================================================

class KnowledgeBaseStatusResponse(BaseModel):
    """Operational status of the RAG assistant and knowledge base."""

    model_config = ConfigDict(populate_by_name=True)

    status: str = Field(description="Overall system status (healthy, degraded, uninitialized)")
    api_version: str = Field(description="API version")
    qdrant_connected: bool = Field(description="Whether Qdrant vector DB is reachable")
    storage_mode: str = Field(default="unknown", description="local, server, memory or injected")
    storage_path: Optional[str] = Field(default=None, description="Embedded vector storage directory")
    bm25_chunks: int = Field(default=0, description="Chunks currently available to lexical retrieval")
    total_documents_indexed: int = Field(description="Count of indexed documents in SQLite")
    total_chunks_indexed: int = Field(description="Count of chunk records in SQLite")
    total_vectors_in_qdrant: int = Field(description="Count of vector points in Qdrant")
    embedding_model: str = Field(description="Active embedding model name")
    llm_provider: str = Field(description="Active LLM provider name")
    llm_model: str = Field(description="Active LLM model name")
