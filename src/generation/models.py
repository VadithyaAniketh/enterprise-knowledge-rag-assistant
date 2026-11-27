"""Data models and schemas for context engineering, citations, and grounded generation."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class Citation(BaseModel):
    """Structured source citation extracted from generated answer."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    document_name: str = Field(description="Referenced document name")
    page_number: Optional[int] = Field(default=None, description="Referenced page number")
    section_title: Optional[str] = Field(default=None, description="Referenced section heading")
    chunk_id: Optional[str] = Field(default=None, description="Matched source chunk identifier")
    raw_citation: str = Field(description="Exact raw citation string found in text")
    is_verified: bool = Field(default=False, description="Whether citation maps to a retrieved source")
    verification_reason: Optional[str] = Field(default=None, description="Verification status details")


class ContextBlock(BaseModel):
    """Formatted, source-attributed context block ready for prompt construction."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    source_index: int = Field(description="1-indexed source reference number")
    chunk_id: str = Field(description="Deterministic chunk identifier")
    document_id: str = Field(description="Parent document identifier")
    document_name: str = Field(description="Original document filename")
    document_type: str = Field(description="Document format (pdf, docx, txt, md)")
    page_number: Optional[int] = Field(default=None, description="Page number if applicable")
    section_title: Optional[str] = Field(default=None, description="Section heading title")
    chunk_index: int = Field(default=0, description="0-indexed position within document")
    text: str = Field(description="Chunk text content")
    char_count: int = Field(default=0, description="Character count of chunk text")
    estimated_tokens: int = Field(default=0, description="Estimated token count (~char_count / 4)")
    retrieval_score: float = Field(default=0.0, description="Score from retrieval / reranking")
    final_rank: int = Field(default=1, description="Rank from retrieval pipeline")


class EngineeredContext(BaseModel):
    """Constructed context assembly containing ordered blocks and budget usage."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    context_text: str = Field(description="Formatted composite context text for prompt")
    blocks: List[ContextBlock] = Field(default_factory=list, description="Ordered source blocks")
    total_characters: int = Field(default=0, description="Total characters in composite context")
    total_estimated_tokens: int = Field(default=0, description="Total estimated tokens")
    budget_characters: int = Field(default=4000, description="Allowed character budget")
    truncated_chunks_count: int = Field(default=0, description="Chunks omitted due to budget limits")
    is_sufficient: bool = Field(default=True, description="Whether retrieved context satisfies relevance threshold")


class GenerationRequest(BaseModel):
    """Request payload for grounded generation."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    query: str = Field(description="User natural language question")
    top_k: int = Field(default=5, description="Number of top chunks to retrieve")
    max_context_chars: int = Field(default=4000, description="Maximum character budget for context")
    relevance_threshold: Optional[float] = Field(
        default=None,
        description="Minimum score threshold for context sufficiency (None disables thresholding)",
    )
    temperature: float = Field(default=0.0, description="Sampling temperature for LLM")
    max_tokens: int = Field(default=1024, description="Maximum output tokens")
    system_prompt_override: Optional[str] = Field(
        default=None,
        description="Optional custom system prompt override",
    )


class GenerationResponse(BaseModel):
    """Complete structured response from the grounded generation pipeline."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    query: str = Field(description="Original user query")
    answer: str = Field(description="Generated answer with embedded citation tags")
    citations: List[Citation] = Field(default_factory=list, description="Extracted and verified citations")
    verified_citations_count: int = Field(default=0, description="Count of successfully verified citations")
    unverified_citations_count: int = Field(default=0, description="Count of invalid/hallucinated citations")
    is_grounded: bool = Field(default=True, description="Whether source references pass structural checks; not a semantic fact-check")
    has_sufficient_context: bool = Field(
        default=True,
        description="False if context was empty or below relevance threshold",
    )
    retrieved_sources: List[ContextBlock] = Field(
        default_factory=list,
        description="Context blocks provided to LLM",
    )
    model_name: str = Field(description="Name of the LLM model used")
    provider: str = Field(description="LLM provider name")
    context_stats: Dict[str, Any] = Field(
        default_factory=dict,
        description="Context size and budget metrics",
    )
    retrieval_latency_ms: float = Field(default=0.0, description="Retrieval pipeline latency in ms")
    context_latency_ms: float = Field(default=0.0, description="Context engineering latency in ms")
    generation_latency_ms: float = Field(default=0.0, description="LLM inference latency in ms")
    verification_latency_ms: float = Field(default=0.0, description="Citation verification latency in ms")
    total_latency_ms: float = Field(default=0.0, description="Total end-to-end request latency in ms")
