"""FastAPI endpoint for natural language grounded question answering."""

from fastapi import APIRouter, Depends, status

from src.api.dependencies import get_generation_service
from src.api.schemas import (
    CitationItem,
    LatencyBreakdown,
    QueryApiRequest,
    QueryApiResponse,
    SourceEvidenceItem,
)
from src.core.exceptions import ValidationError
from src.core.logging import setup_logging
from src.generation.models import GenerationRequest
from src.generation.service import GenerationService

router = APIRouter(prefix="/api/v1/query", tags=["Query"])
logger = setup_logging()


@router.post(
    "",
    response_model=QueryApiResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit natural language question to the RAG assistant",
    description="Executes hybrid retrieval (Dense + BM25 + RRF + Cross-Encoder), context engineering with token budgeting, grounded LLM synthesis, and source citation verification.",
)
def query_knowledge_base(
    request: QueryApiRequest,
    generation_service: GenerationService = Depends(get_generation_service),
) -> QueryApiResponse:
    """Process a natural language query and return a grounded answer with verified source evidence."""
    if not request.question or not request.question.strip():
        raise ValidationError("Query question cannot be empty or whitespace.")

    logger.info("API Query received: '%s' (top_k=%d)", request.question[:80], request.top_k)

    gen_req = GenerationRequest(
        query=request.question.strip(),
        top_k=request.top_k,
        max_context_chars=request.max_context_chars,
        relevance_threshold=request.relevance_threshold,
    )

    resp = generation_service.generate(gen_req)

    # Format verified citations
    citation_items = [
        CitationItem(
            document_name=c.document_name,
            page_number=c.page_number,
            section_title=c.section_title,
            chunk_id=c.chunk_id,
            raw_citation=c.raw_citation,
            is_verified=c.is_verified,
            verification_reason=c.verification_reason,
        )
        for c in resp.citations
    ]

    # Format source evidence cards
    source_items = [
        SourceEvidenceItem(
            source_index=s.source_index,
            document_name=s.document_name,
            document_type=s.document_type,
            page_number=s.page_number,
            section_title=s.section_title,
            chunk_id=s.chunk_id,
            score=round(s.retrieval_score, 4),
            text=s.text,
        )
        for s in resp.retrieved_sources
    ]

    latency_breakdown = LatencyBreakdown(
        retrieval_ms=resp.retrieval_latency_ms,
        context_ms=resp.context_latency_ms,
        generation_ms=resp.generation_latency_ms,
        verification_ms=resp.verification_latency_ms,
        total_ms=resp.total_latency_ms,
    )

    return QueryApiResponse(
        query=resp.query,
        answer=resp.answer,
        citations=citation_items,
        sources=source_items,
        is_grounded=resp.is_grounded,
        has_sufficient_context=resp.has_sufficient_context,
        model_name=resp.model_name,
        provider=resp.provider,
        latency=latency_breakdown,
    )
