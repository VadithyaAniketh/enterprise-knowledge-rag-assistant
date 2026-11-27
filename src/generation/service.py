"""Grounded generation service coordinating retrieval, context engineering, LLM synthesis, and citation verification."""

import time
from typing import Optional, Union

from src.core.config import get_settings
from src.core.exceptions import GenerationError
from src.core.logging import setup_logging
from src.generation.citations import CitationExtractor, CitationVerifier
from src.generation.context import ContextEngineer
from src.generation.models import GenerationRequest, GenerationResponse
from src.generation.prompts import PromptBuilder
from src.generation.providers import BaseLLMProvider, get_llm_provider
from src.retrieval.models import RetrievalMode, RetrievalRequest
from src.retrieval.service import RetrievalService

logger = setup_logging()

INSUFFICIENT_CONTEXT_MESSAGE = (
    "The provided enterprise documentation does not contain sufficient information to answer this question."
)


class GenerationService:
    """Orchestrates end-to-end grounded RAG answering with verifiable source citations."""

    def __init__(
        self,
        retrieval_service: Optional[RetrievalService] = None,
        context_engineer: Optional[ContextEngineer] = None,
        prompt_builder: Optional[PromptBuilder] = None,
        llm_provider: Optional[BaseLLMProvider] = None,
    ) -> None:
        """Initialize generation service with modular dependencies."""
        self.retrieval_service = retrieval_service or RetrievalService()
        self.context_engineer = context_engineer or ContextEngineer()
        self.prompt_builder = prompt_builder or PromptBuilder()
        self.llm_provider = llm_provider or get_llm_provider()

    def generate(self, request: Union[str, GenerationRequest]) -> GenerationResponse:
        """Execute end-to-end grounded RAG generation flow.

        Args:
            request: Natural language query string or configured GenerationRequest.

        Returns:
            GenerationResponse detailing answer text, verified citations, and performance metrics.
        """
        if isinstance(request, str):
            req = GenerationRequest(query=request)
        else:
            req = request

        total_start = time.perf_counter()
        logger.info("Executing grounded generation for query: '%s'...", req.query[:80])

        # 1. Retrieval Stage
        t_ret_start = time.perf_counter()
        retrieval_req = RetrievalRequest(
            query=req.query,
            top_k=req.top_k,
            candidate_k=max(20, req.top_k * 4),
            mode=RetrievalMode.HYBRID,
        )
        retrieval_resp = self.retrieval_service.retrieve(retrieval_req)
        retrieval_latency_ms = (time.perf_counter() - t_ret_start) * 1000.0

        # 2. Context Engineering Stage
        t_ctx_start = time.perf_counter()
        context = self.context_engineer.build_context(
            chunks=retrieval_resp.chunks,
            max_chars=req.max_context_chars,
            relevance_threshold=req.relevance_threshold,
        )
        context_latency_ms = (time.perf_counter() - t_ctx_start) * 1000.0

        # 3. Check for Insufficient / Irrelevant Context
        if not context.is_sufficient or not context.blocks:
            total_elapsed_ms = (time.perf_counter() - total_start) * 1000.0
            logger.info("Context insufficient for query '%s'. Returning fallback response.", req.query[:50])
            return GenerationResponse(
                query=req.query,
                answer=INSUFFICIENT_CONTEXT_MESSAGE,
                citations=[],
                verified_citations_count=0,
                unverified_citations_count=0,
                is_grounded=True,
                has_sufficient_context=False,
                retrieved_sources=context.blocks,
                model_name=self.llm_provider.model_name,
                provider=self.llm_provider.provider_name,
                context_stats={
                    "total_characters": context.total_characters,
                    "total_estimated_tokens": context.total_estimated_tokens,
                    "budget_characters": context.budget_characters,
                    "blocks_count": len(context.blocks),
                },
                retrieval_latency_ms=round(retrieval_latency_ms, 2),
                context_latency_ms=round(context_latency_ms, 2),
                generation_latency_ms=0.0,
                verification_latency_ms=0.0,
                total_latency_ms=round(total_elapsed_ms, 2),
            )

        # 4. Prompt Construction Stage
        messages = self.prompt_builder.build_messages(
            query=req.query,
            context=context,
            system_prompt_override=req.system_prompt_override,
        )

        # 5. LLM Synthesis Stage
        t_gen_start = time.perf_counter()
        try:
            raw_answer = self.llm_provider.generate(
                messages=messages,
                temperature=req.temperature,
                max_tokens=req.max_tokens,
            )
        except GenerationError:
            raise
        except Exception:
            raise GenerationError("LLM synthesis failed unexpectedly. Check the provider configuration.") from None
        generation_latency_ms = (time.perf_counter() - t_gen_start) * 1000.0

        # 6. Citation Extraction & Verification Stage
        t_ver_start = time.perf_counter()
        raw_citations = CitationExtractor.extract_citations(
            text=raw_answer,
            available_sources=context.blocks,
        )
        verified_citations = CitationVerifier.verify_citations(
            citations=raw_citations,
            context_blocks=context.blocks,
        )
        verification_latency_ms = (time.perf_counter() - t_ver_start) * 1000.0

        verified_count = sum(1 for c in verified_citations if c.is_verified)
        unverified_count = len(verified_citations) - verified_count

        # Check if the LLM itself declared insufficient context
        has_sufficient = True
        if INSUFFICIENT_CONTEXT_MESSAGE.lower() in raw_answer.lower():
            has_sufficient = False

        is_grounded = unverified_count == 0 and (verified_count > 0 or not has_sufficient)

        total_elapsed_ms = (time.perf_counter() - total_start) * 1000.0
        logger.info(
            "Generation completed: %d verified citations, is_grounded=%s, latency=%.2fms",
            verified_count,
            is_grounded,
            total_elapsed_ms,
        )

        return GenerationResponse(
            query=req.query,
            answer=raw_answer,
            citations=verified_citations,
            verified_citations_count=verified_count,
            unverified_citations_count=unverified_count,
            is_grounded=is_grounded,
            has_sufficient_context=has_sufficient,
            retrieved_sources=context.blocks,
            model_name=self.llm_provider.model_name,
            provider=self.llm_provider.provider_name,
            context_stats={
                "total_characters": context.total_characters,
                "total_estimated_tokens": context.total_estimated_tokens,
                "budget_characters": context.budget_characters,
                "blocks_count": len(context.blocks),
            },
            retrieval_latency_ms=round(retrieval_latency_ms, 2),
            context_latency_ms=round(context_latency_ms, 2),
            generation_latency_ms=round(generation_latency_ms, 2),
            verification_latency_ms=round(verification_latency_ms, 2),
            total_latency_ms=round(total_elapsed_ms, 2),
        )
