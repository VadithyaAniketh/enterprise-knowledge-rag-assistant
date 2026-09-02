"""Context engineering engine for assembling, deduplicating, and budgeting retrieved chunks."""

from typing import List, Optional, Set
from src.core.logging import setup_logging
from src.generation.models import ContextBlock, EngineeredContext
from src.retrieval.models import ScoredChunk

logger = setup_logging()


class ContextEngineer:
    """Constructs structured, traceable, and budgeted context for LLM prompt assembly."""

    def __init__(self, default_max_chars: int = 4000) -> None:
        """Initialize ContextEngineer with default character budget."""
        self.default_max_chars = default_max_chars

    def build_context(
        self,
        chunks: List[ScoredChunk],
        max_chars: Optional[int] = None,
        relevance_threshold: Optional[float] = None,
    ) -> EngineeredContext:
        """Engineer context from ranked retrieved chunks respecting budget and relevance limits.

        Args:
            chunks: Ranked candidate chunks from upstream retrieval service.
            max_chars: Maximum character budget (defaults to class setting).
            relevance_threshold: Optional minimum score threshold for sufficiency.

        Returns:
            EngineeredContext containing formatted text, source blocks, and usage metrics.
        """
        budget = max_chars or self.default_max_chars

        if not chunks:
            logger.info("Context engineering received empty chunks list. Context marked insufficient.")
            return EngineeredContext(
                context_text="No relevant context retrieved from enterprise knowledge base.",
                blocks=[],
                total_characters=0,
                total_estimated_tokens=0,
                budget_characters=budget,
                truncated_chunks_count=0,
                is_sufficient=False,
            )

        # Check relevance sufficiency
        if relevance_threshold is not None:
            max_score = max(c.score for c in chunks)
            if max_score < relevance_threshold:
                logger.info(
                    "Top chunk score (%.4f) below relevance threshold (%.4f). Context marked insufficient.",
                    max_score,
                    relevance_threshold,
                )
                return EngineeredContext(
                    context_text="Retrieved chunks do not meet the minimum relevance threshold.",
                    blocks=[],
                    total_characters=0,
                    total_estimated_tokens=0,
                    budget_characters=budget,
                    truncated_chunks_count=len(chunks),
                    is_sufficient=False,
                )

        selected_blocks: List[ContextBlock] = []
        seen_chunk_ids: Set[str] = set()
        formatted_source_texts: List[str] = []
        current_chars = 0
        truncated_count = 0

        for rank_idx, chunk in enumerate(chunks, 1):
            if chunk.chunk_id in seen_chunk_ids:
                continue
            seen_chunk_ids.add(chunk.chunk_id)

            # Build formatted block representation
            page_str = str(chunk.page_number) if chunk.page_number is not None else "N/A"
            section_str = chunk.section_title if chunk.section_title else "General"

            source_index = len(selected_blocks) + 1
            block_text = (
                f"[SOURCE {source_index}]\n"
                f"Document: {chunk.document_name}\n"
                f"Page: {page_str}\n"
                f"Section: {section_str}\n"
                f"Chunk ID: {chunk.chunk_id}\n"
                f"Content:\n{chunk.text.strip()}"
            )

            block_len = len(block_text) + 2  # Including separation newlines

            # Check budget constraints
            if current_chars + block_len > budget and selected_blocks:
                logger.debug(
                    "Context budget reached (%d/%d chars). Omitted chunk '%s' (rank %d).",
                    current_chars,
                    budget,
                    chunk.chunk_id,
                    rank_idx,
                )
                truncated_count += 1
                continue

            current_chars += block_len
            formatted_source_texts.append(block_text)

            block = ContextBlock(
                source_index=source_index,
                chunk_id=chunk.chunk_id,
                document_id=chunk.document_id,
                document_name=chunk.document_name,
                document_type=chunk.document_type,
                page_number=chunk.page_number,
                section_title=chunk.section_title,
                chunk_index=chunk.chunk_index,
                text=chunk.text,
                char_count=chunk.char_count,
                estimated_tokens=max(1, chunk.char_count // 4),
                retrieval_score=chunk.score,
                final_rank=chunk.final_rank,
            )
            selected_blocks.append(block)

        composite_text = "\n\n".join(formatted_source_texts)
        total_tokens = sum(b.estimated_tokens for b in selected_blocks)

        logger.info(
            "Engineered context with %d source blocks (%d chars, ~%d tokens). Truncated %d chunks.",
            len(selected_blocks),
            len(composite_text),
            total_tokens,
            truncated_count,
        )

        return EngineeredContext(
            context_text=composite_text,
            blocks=selected_blocks,
            total_characters=len(composite_text),
            total_estimated_tokens=total_tokens,
            budget_characters=budget,
            truncated_chunks_count=truncated_count,
            is_sufficient=len(selected_blocks) > 0,
        )
