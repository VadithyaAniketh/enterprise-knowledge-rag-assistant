"""Data models and schemas for retrieval requests, scored chunks, and responses."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class RetrievalMode(str, Enum):
    """Supported retrieval execution modes."""

    HYBRID = "hybrid"            # Dense + BM25 + RRF + Cross-Encoder Rerank
    DENSE_ONLY = "dense_only"    # Pure Dense Vector Retrieval
    BM25_ONLY = "bm25_only"      # Pure Sparse Keyword Retrieval
    RRF_ONLY = "rrf_only"        # Dense + BM25 + RRF (without Cross-Encoder)


class RetrievalFilter(BaseModel):
    """Metadata filtering criteria for retrieval queries."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    document_id: Optional[str] = Field(default=None, description="Filter by specific document ID")
    document_name: Optional[str] = Field(default=None, description="Filter by exact filename")
    document_type: Optional[str] = Field(default=None, description="Filter by format: pdf, docx, txt, md")
    section_title: Optional[str] = Field(default=None, description="Filter by section title")
    page_number: Optional[int] = Field(default=None, description="Filter by 1-indexed page number")

    def to_dict(self) -> Dict[str, Any]:
        """Convert non-None filter criteria into a dictionary for storage adapters."""
        return {k: v for k, v in self.model_dump().items() if v is not None}


class RetrievalRequest(BaseModel):
    """Configuration for executing a retrieval query."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    query: str = Field(description="Natural language user query")
    top_k: int = Field(default=5, description="Final number of top ranked chunks to return")
    candidate_k: int = Field(
        default=20,
        description="Candidate pool size retrieved from dense and BM25 before fusion",
    )
    filter: Optional[RetrievalFilter] = Field(
        default=None,
        description="Optional metadata filtering constraints",
    )
    mode: RetrievalMode = Field(
        default=RetrievalMode.HYBRID,
        description="Retrieval strategy mode",
    )
    rrf_k: int = Field(default=60, description="Reciprocal Rank Fusion smoothing constant (k)")
    enable_reranking: bool = Field(
        default=True,
        description="Whether to execute Cross-Encoder neural reranking on fused candidates",
    )
    score_threshold: Optional[float] = Field(
        default=None,
        description="Minimum score threshold for candidate inclusion",
    )


class ScoredChunk(BaseModel):
    """Retrieved document chunk accompanied by rich ranking scores and source metadata."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    chunk_id: str = Field(description="Deterministic chunk identifier")
    document_id: str = Field(description="Parent document identifier")
    document_name: str = Field(description="Original document filename")
    document_type: str = Field(description="Document format: pdf, docx, txt, md")
    source_path: Optional[str] = Field(default=None, description="Filesystem source path")
    page_number: Optional[int] = Field(default=None, description="Page number if applicable")
    section_title: Optional[str] = Field(default=None, description="Section heading title")
    chunk_index: int = Field(default=0, description="0-indexed position within document")
    text: str = Field(description="Normalized chunk text content")
    char_count: int = Field(default=0, description="Character length of chunk")
    word_count: int = Field(default=0, description="Word count of chunk")
    
    # Detailed Multi-Stage Scoring Metrics
    score: float = Field(default=0.0, description="Final composite relevance score")
    dense_score: Optional[float] = Field(default=None, description="Cosine similarity score from Qdrant")
    dense_rank: Optional[int] = Field(default=None, description="1-indexed rank in dense retrieval")
    bm25_score: Optional[float] = Field(default=None, description="Raw BM25 Okapi score")
    bm25_rank: Optional[int] = Field(default=None, description="1-indexed rank in BM25 retrieval")
    rrf_score: Optional[float] = Field(default=None, description="Reciprocal Rank Fusion score")
    rrf_rank: Optional[int] = Field(default=None, description="1-indexed rank after RRF fusion")
    reranker_score: Optional[float] = Field(default=None, description="Cross-Encoder relevance logit/probability")
    final_rank: int = Field(default=1, description="1-indexed final rank returned to caller")
    retrieval_method: str = Field(default="hybrid_reranked", description="Method producing final score")


class RetrievalResponse(BaseModel):
    """Complete structured response from the retrieval pipeline."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    query: str = Field(description="Original query text")
    chunks: List[ScoredChunk] = Field(default_factory=list, description="Top ranked scored chunks")
    total_candidates: int = Field(default=0, description="Total candidate pool before final top-k truncation")
    retrieval_method: str = Field(description="Retrieval mode executed")
    dense_latency_ms: float = Field(default=0.0, description="Dense vector retrieval latency in milliseconds")
    bm25_latency_ms: float = Field(default=0.0, description="BM25 sparse retrieval latency in milliseconds")
    fusion_latency_ms: float = Field(default=0.0, description="RRF rank fusion latency in milliseconds")
    rerank_latency_ms: float = Field(default=0.0, description="Cross-Encoder reranking latency in milliseconds")
    total_latency_ms: float = Field(default=0.0, description="End-to-end retrieval latency in milliseconds")
