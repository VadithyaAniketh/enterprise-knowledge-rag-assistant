"""Markdown (MD) document parser."""

import re
from typing import List, Optional
from src.core.exceptions import IngestionError
from src.ingestion.models import DocumentMetadata, ExtractedDocument, ExtractedElement
from src.ingestion.normalizer import TextNormalizer
from src.ingestion.parsers.base import BaseParser


class MarkdownParser(BaseParser):
    """Parses Markdown documents preserving heading hierarchies, lists, and code blocks."""

    _HEADING_REGEX = re.compile(r"^(#{1,6})\s+(.+)$")

    def parse(self, content: bytes, metadata: DocumentMetadata) -> ExtractedDocument:
        """Parse Markdown file content into structured elements."""
        try:
            raw_text = content.decode("utf-8")
        except UnicodeDecodeError:
            try:
                raw_text = content.decode("latin-1")
            except Exception as err:
                raise IngestionError(
                    f"Failed to decode Markdown document '{metadata.document_name}': {err}"
                ) from err

        cleaned_text = TextNormalizer.normalize_text(raw_text)
        if not cleaned_text:
            return ExtractedDocument(
                metadata=metadata,
                elements=[],
                full_text="",
            )

        elements: List[ExtractedElement] = []
        current_section: Optional[str] = None
        section_count = 0

        # Split text into markdown blocks by double newlines, preserving code blocks
        blocks = cleaned_text.split("\n\n")

        for block in blocks:
            block_clean = block.strip()
            if not block_clean:
                continue

            # Check if block is a heading line
            match = self._HEADING_REGEX.match(block_clean)
            if match:
                hashes, title = match.groups()
                heading_level = len(hashes)
                cleaned_title = TextNormalizer.clean_section_title(title)
                current_section = cleaned_title
                section_count += 1

                elements.append(
                    ExtractedElement(
                        text=block_clean,
                        element_type="heading",
                        section_title=current_section,
                        heading_level=heading_level,
                    )
                )
            elif block_clean.startswith("```") and block_clean.endswith("```"):
                elements.append(
                    ExtractedElement(
                        text=block_clean,
                        element_type="code_block",
                        section_title=current_section,
                    )
                )
            elif block_clean.startswith(("- ", "* ", "1. ", "2. ", "3. ")):
                elements.append(
                    ExtractedElement(
                        text=block_clean,
                        element_type="list",
                        section_title=current_section,
                    )
                )
            else:
                elements.append(
                    ExtractedElement(
                        text=block_clean,
                        element_type="paragraph",
                        section_title=current_section,
                    )
                )

        metadata.total_sections = section_count

        return ExtractedDocument(
            metadata=metadata,
            elements=elements,
            full_text=cleaned_text,
        )
