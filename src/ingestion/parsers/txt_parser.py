"""Plain text (TXT) document parser."""

import re
from typing import List, Optional
from src.core.exceptions import IngestionError
from src.ingestion.models import DocumentMetadata, ExtractedDocument, ExtractedElement
from src.ingestion.normalizer import TextNormalizer
from src.ingestion.parsers.base import BaseParser


class TXTParser(BaseParser):
    """Parses plain text documents, detecting paragraph structures and section headings."""

    _HEADING_PATTERN = re.compile(
        r"^(?:[A-Z0-9\.\-\s]{3,60}:?|(?:SECTION|CHAPTER|PART|ARTICLE|POLICY)\s+[A-Z0-9\.\-]+.*)$",
        re.IGNORECASE,
    )

    def parse(self, content: bytes, metadata: DocumentMetadata) -> ExtractedDocument:
        """Parse plain text content."""
        try:
            raw_text = content.decode("utf-8")
        except UnicodeDecodeError:
            try:
                raw_text = content.decode("latin-1")
            except Exception as err:
                raise IngestionError(
                    f"Failed to decode text document '{metadata.document_name}': {err}"
                ) from err

        cleaned_text = TextNormalizer.normalize_text(raw_text)
        if not cleaned_text:
            return ExtractedDocument(
                metadata=metadata,
                elements=[],
                full_text="",
            )

        paragraphs = cleaned_text.split("\n\n")
        elements: List[ExtractedElement] = []
        current_section: Optional[str] = None
        section_count = 0

        for para in paragraphs:
            para_clean = para.strip()
            if not para_clean:
                continue

            lines = para_clean.split("\n")
            first_line = lines[0].strip()

            # Check if the first line is a section header
            if len(first_line) < 80 and bool(self._HEADING_PATTERN.match(first_line)):
                current_section = TextNormalizer.clean_section_title(first_line)
                section_count += 1
                elements.append(
                    ExtractedElement(
                        text=first_line,
                        element_type="heading",
                        section_title=current_section,
                        heading_level=1,
                    )
                )

                # If there are remaining lines in the paragraph, add them as body
                if len(lines) > 1:
                    body_text = "\n".join(line.strip() for line in lines[1:] if line.strip())
                    if body_text:
                        elements.append(
                            ExtractedElement(
                                text=body_text,
                                element_type="paragraph",
                                section_title=current_section,
                            )
                        )
            else:
                elements.append(
                    ExtractedElement(
                        text=para_clean,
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
