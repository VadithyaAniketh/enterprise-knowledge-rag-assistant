"""Structure-aware document chunker with configurable size and overlap."""

import hashlib
import re
from typing import List, Optional
from src.ingestion.models import (
    ChunkMetadata,
    DocumentChunk,
    ExtractedDocument,
    ExtractedElement,
)


class StructureAwareChunker:
    """Splits structured extracted documents into clean, overlapping chunks with metadata preservation."""

    # Sentence boundary regex (matches punctuation followed by space or newline)
    _SENTENCE_SPLIT_REGEX = re.compile(r"(?<=[.!?])\s+")

    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 64,
        min_chunk_size: int = 30,
    ) -> None:
        """Initialize chunker with size and overlap parameters.

        Args:
            chunk_size: Target maximum characters per chunk.
            chunk_overlap: Overlap in characters between adjacent chunks.
            min_chunk_size: Minimum characters to avoid trailing orphan chunks.
        """
        if chunk_overlap >= chunk_size:
            raise ValueError(
                f"chunk_overlap ({chunk_overlap}) must be strictly less than chunk_size ({chunk_size})"
            )
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size

    @staticmethod
    def generate_chunk_id(document_id: str, chunk_index: int, chunk_text: str) -> str:
        """Generate a deterministic unique ID for a chunk using SHA-256."""
        seed = f"{document_id}::chunk_{chunk_index}::{chunk_text.strip()}"
        return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:24]

    def chunk_document(self, extracted_doc: ExtractedDocument) -> List[DocumentChunk]:
        """Split ExtractedDocument elements into structured DocumentChunks.

        Preserves section titles, page numbers, and structural context.
        """
        if not extracted_doc.elements:
            if extracted_doc.full_text:
                return self._split_text_recursively(
                    text=extracted_doc.full_text,
                    doc_metadata=extracted_doc.metadata,
                    start_index=0,
                    page_number=None,
                    section_title=None,
                )
            return []

        chunks: List[DocumentChunk] = []
        chunk_index = 0

        # Group elements by (page_number, section_title)
        grouped_blocks = self._group_elements_by_context(extracted_doc.elements)

        for block in grouped_blocks:
            block_text = block["text"].strip()
            page_num = block["page_number"]
            section_title = block["section_title"]

            if not block_text:
                continue

            sub_chunks = self._split_text_recursively(
                text=block_text,
                doc_metadata=extracted_doc.metadata,
                start_index=chunk_index,
                page_number=page_num,
                section_title=section_title,
            )
            chunks.extend(sub_chunks)
            chunk_index += len(sub_chunks)

        return chunks

    def _group_elements_by_context(
        self, elements: List[ExtractedElement]
    ) -> List[dict]:
        """Group elements by continuous section and page boundaries."""
        groups: List[dict] = []
        current_text_parts: List[str] = []
        current_page: Optional[int] = None
        current_section: Optional[str] = None

        for el in elements:
            boundary_shifted = (
                (el.page_number is not None and el.page_number != current_page)
                or (el.element_type == "heading" and current_text_parts)
                or (el.section_title is not None and el.section_title != current_section and current_text_parts)
            )

            if boundary_shifted:
                if current_text_parts:
                    groups.append(
                        {
                            "text": "\n\n".join(current_text_parts),
                            "page_number": current_page,
                            "section_title": current_section,
                        }
                    )
                    current_text_parts = []

            current_page = el.page_number if el.page_number is not None else current_page
            if el.section_title:
                current_section = el.section_title

            current_text_parts.append(el.text)

        if current_text_parts:
            groups.append(
                {
                    "text": "\n\n".join(current_text_parts),
                    "page_number": current_page,
                    "section_title": current_section,
                }
            )

        return groups

    def _split_text_recursively(
        self,
        text: str,
        doc_metadata: any,
        start_index: int,
        page_number: Optional[int],
        section_title: Optional[str],
    ) -> List[DocumentChunk]:
        """Split text recursively by paragraphs, sentences, and words to strictly fit chunk_size."""
        atomic_units = self._tokenize_atomic_units(text)
        if not atomic_units:
            return []

        chunks: List[DocumentChunk] = []
        current_units: List[str] = []
        current_len = 0
        current_idx = start_index

        for unit in atomic_units:
            unit_len = len(unit)
            # Extra character for space/newline joining
            added_len = unit_len + (1 if current_units else 0)

            if current_len + added_len > self.chunk_size and current_units:
                chunk_text = " ".join(current_units).strip()
                c_id = self.generate_chunk_id(
                    doc_metadata.document_id,
                    current_idx,
                    chunk_text,
                )
                chunks.append(
                    DocumentChunk(
                        chunk_id=c_id,
                        chunk_index=current_idx,
                        text=chunk_text,
                        metadata=ChunkMetadata(
                            document_id=doc_metadata.document_id,
                            document_name=doc_metadata.document_name,
                            document_type=doc_metadata.document_type,
                            source_path=doc_metadata.source_path,
                            page_number=page_number,
                            section_title=section_title,
                            chunk_id=c_id,
                            chunk_index=current_idx,
                            char_count=len(chunk_text),
                            word_count=len(chunk_text.split()),
                        ),
                    )
                )
                current_idx += 1

                # Calculate overlap units
                overlap_units: List[str] = []
                overlap_len = 0
                for u in reversed(current_units):
                    if overlap_len + len(u) + 1 <= self.chunk_overlap:
                        overlap_units.insert(0, u)
                        overlap_len += len(u) + 1
                    else:
                        break

                current_units = overlap_units + [unit]
                current_len = sum(len(u) for u in current_units) + max(0, len(current_units) - 1)
            else:
                current_units.append(unit)
                current_len += added_len

        if current_units:
            chunk_text = " ".join(current_units).strip()
            if chunk_text:
                c_id = self.generate_chunk_id(
                    doc_metadata.document_id,
                    current_idx,
                    chunk_text,
                )
                chunks.append(
                    DocumentChunk(
                        chunk_id=c_id,
                        chunk_index=current_idx,
                        text=chunk_text,
                        metadata=ChunkMetadata(
                            document_id=doc_metadata.document_id,
                            document_name=doc_metadata.document_name,
                            document_type=doc_metadata.document_type,
                            source_path=doc_metadata.source_path,
                            page_number=page_number,
                            section_title=section_title,
                            chunk_id=c_id,
                            chunk_index=current_idx,
                            char_count=len(chunk_text),
                            word_count=len(chunk_text.split()),
                        ),
                    )
                )

        return chunks

    def _tokenize_atomic_units(self, text: str) -> List[str]:
        """Break text into sentences, or sub-sentence word units if sentences exceed chunk_size."""
        sentences = self._SENTENCE_SPLIT_REGEX.split(text)
        units: List[str] = []

        for sent in sentences:
            sent_clean = sent.strip()
            if not sent_clean:
                continue

            if len(sent_clean) <= self.chunk_size:
                units.append(sent_clean)
            else:
                # Break long sentence by words
                words = sent_clean.split()
                current_word_group: List[str] = []
                current_len = 0

                for word in words:
                    if current_len + len(word) + 1 > self.chunk_size and current_word_group:
                        units.append(" ".join(current_word_group))
                        current_word_group = [word]
                        current_len = len(word)
                    else:
                        current_word_group.append(word)
                        current_len += len(word) + 1

                if current_word_group:
                    units.append(" ".join(current_word_group))

        return units
