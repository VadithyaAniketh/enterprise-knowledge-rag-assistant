"""Citation extraction and verification against retrieved context blocks."""

import re
from typing import List, Optional
from src.core.logging import setup_logging
from src.generation.models import Citation, ContextBlock

logger = setup_logging()


class CitationExtractor:
    """Extracts structured citation tags from generated answer strings."""

    # Primary regex: [doc: doc_name, page: X, section: Y] with optional page/section in any order
    _PRIMARY_CITATION_PATTERN = re.compile(
        r"\[doc:\s*([^,\]]+?)(?:,\s*page:\s*([^,\]]+?))?(?:,\s*section:\s*([^\]]+?))?\]",
        re.IGNORECASE,
    )
    # Secondary regex: [doc: doc_name, section: Y, page: X]
    _ALT_CITATION_PATTERN = re.compile(
        r"\[doc:\s*([^,\]]+?),\s*section:\s*([^,\]]+?)(?:,\s*page:\s*([^\]]+?))?\]",
        re.IGNORECASE,
    )
    # Source index pattern: [SOURCE 1]
    _SOURCE_INDEX_PATTERN = re.compile(r"\[SOURCE\s+(\d+)\]", re.IGNORECASE)

    @classmethod
    def extract_citations(
        cls,
        text: str,
        available_sources: Optional[List[ContextBlock]] = None,
    ) -> List[Citation]:
        """Parse all citation references from LLM-generated answer text.

        Args:
            text: LLM response string.
            available_sources: Optional list of ContextBlocks to resolve [SOURCE N] tags.

        Returns:
            List of parsed Citation objects.
        """
        if not text:
            return []

        citations: List[Citation] = []
        seen_raw: set = set()

        # 1. Parse Primary format: [doc: ..., page: ..., section: ...]
        for match in cls._PRIMARY_CITATION_PATTERN.finditer(text):
            raw = match.group(0)
            if raw in seen_raw:
                continue
            seen_raw.add(raw)

            doc_name = match.group(1).strip()
            page_val = match.group(2)
            section_val = match.group(3)

            page_num = None
            if page_val:
                try:
                    page_num = int(page_val.strip())
                except ValueError:
                    page_num = None

            section_title = section_val.strip() if section_val else None

            citations.append(
                Citation(
                    document_name=doc_name,
                    page_number=page_num,
                    section_title=section_title,
                    raw_citation=raw,
                )
            )

        # 2. Parse Alternative format: [doc: ..., section: ..., page: ...]
        for match in cls._ALT_CITATION_PATTERN.finditer(text):
            raw = match.group(0)
            if raw in seen_raw:
                continue
            seen_raw.add(raw)

            doc_name = match.group(1).strip()
            section_title = match.group(2).strip() if match.group(2) else None
            page_val = match.group(3)

            page_num = None
            if page_val:
                try:
                    page_num = int(page_val.strip())
                except ValueError:
                    page_num = None

            citations.append(
                Citation(
                    document_name=doc_name,
                    page_number=page_num,
                    section_title=section_title,
                    raw_citation=raw,
                )
            )

        # 3. Parse [SOURCE N] format if present and sources supplied
        if available_sources:
            for match in cls._SOURCE_INDEX_PATTERN.finditer(text):
                raw = match.group(0)
                if raw in seen_raw:
                    continue
                seen_raw.add(raw)

                try:
                    idx = int(match.group(1))
                    matching_blocks = [b for b in available_sources if b.source_index == idx]
                    if matching_blocks:
                        blk = matching_blocks[0]
                        citations.append(
                            Citation(
                                document_name=blk.document_name,
                                page_number=blk.page_number,
                                section_title=blk.section_title,
                                chunk_id=blk.chunk_id,
                                raw_citation=raw,
                                is_verified=True,
                                verification_reason="Mapped from [SOURCE N] tag",
                            )
                        )
                except ValueError:
                    pass

        return citations


class CitationVerifier:
    """Verifies that extracted citations accurately correspond to retrieved context blocks."""

    @staticmethod
    def verify_citations(
        citations: List[Citation],
        context_blocks: List[ContextBlock],
    ) -> List[Citation]:
        """Verify each citation against available context blocks.

        Args:
            citations: List of extracted Citation instances.
            context_blocks: Available source blocks provided to LLM.

        Returns:
            Updated citations list with verification status and metadata.
        """
        if not citations:
            return []

        verified_list: List[Citation] = []

        for citation in citations:
            # If already verified (e.g. from direct [SOURCE N] map), preserve
            if citation.is_verified and citation.chunk_id:
                verified_list.append(citation)
                continue

            target_doc = citation.document_name.lower().strip()
            matched_block: Optional[ContextBlock] = None

            # Find matching document name in context
            for block in context_blocks:
                block_doc = block.document_name.lower().strip()
                if target_doc in block_doc or block_doc in target_doc:
                    # Document matches! Check page/section consistency
                    matched_block = block
                    
                    # If page number specified, prefer block with matching page
                    if citation.page_number is not None and block.page_number == citation.page_number:
                        matched_block = block
                        break
                    
                    # If section specified, prefer block with matching section
                    if citation.section_title and block.section_title:
                        if citation.section_title.lower() in block.section_title.lower():
                            matched_block = block
                            break

            if matched_block is not None:
                citation.is_verified = True
                citation.chunk_id = matched_block.chunk_id
                citation.verification_reason = f"Confirmed in retrieved source '{matched_block.document_name}'"
                logger.debug("Citation '%s' verified against chunk '%s'", citation.raw_citation, matched_block.chunk_id)
            else:
                citation.is_verified = False
                citation.verification_reason = (
                    f"Document '{citation.document_name}' does not match any retrieved source in context."
                )
                logger.warning("Unverified citation detected: %s (%s)", citation.raw_citation, citation.verification_reason)

            verified_list.append(citation)

        return verified_list
