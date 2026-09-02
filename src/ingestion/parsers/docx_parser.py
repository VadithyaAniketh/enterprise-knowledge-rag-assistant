"""Microsoft Word (DOCX) document parser using python-docx."""

import io
from typing import List, Optional
import docx
from docx.opc.exceptions import PackageNotFoundError

from src.core.exceptions import IngestionError
from src.ingestion.models import DocumentMetadata, ExtractedDocument, ExtractedElement
from src.ingestion.normalizer import TextNormalizer
from src.ingestion.parsers.base import BaseParser


class DOCXParser(BaseParser):
    """Parses DOCX documents preserving heading hierarchy, paragraphs, and tables."""

    def parse(self, content: bytes, metadata: DocumentMetadata) -> ExtractedDocument:
        """Extract text from Word document structure."""
        try:
            doc = docx.Document(io.BytesIO(content))
        except (PackageNotFoundError, Exception) as err:
            raise IngestionError(
                f"Failed to open DOCX document '{metadata.document_name}': {err}"
            ) from err

        elements: List[ExtractedElement] = []
        normalized_paragraphs: List[str] = []
        current_section: Optional[str] = None
        section_count = 0

        # Process paragraphs
        for p in doc.paragraphs:
            raw_text = p.text or ""
            cleaned_text = TextNormalizer.normalize_text(raw_text)
            if not cleaned_text:
                continue

            style_name = p.style.name.lower() if p.style and p.style.name else ""
            is_heading = "heading" in style_name or "title" in style_name

            if is_heading:
                current_section = TextNormalizer.clean_section_title(cleaned_text)
                section_count += 1
                heading_level = 1
                for lvl in range(1, 7):
                    if f"heading {lvl}" in style_name or f"heading_{lvl}" in style_name:
                        heading_level = lvl
                        break

                elements.append(
                    ExtractedElement(
                        text=cleaned_text,
                        element_type="heading",
                        section_title=current_section,
                        heading_level=heading_level,
                    )
                )
            else:
                elements.append(
                    ExtractedElement(
                        text=cleaned_text,
                        element_type="paragraph",
                        section_title=current_section,
                    )
                )

            normalized_paragraphs.append(cleaned_text)

        # Process tables if present
        for table in doc.tables:
            table_rows_text: List[str] = []
            for row in table.rows:
                row_cells = [
                    TextNormalizer.normalize_text(cell.text)
                    for cell in row.cells
                    if cell.text.strip()
                ]
                if row_cells:
                    table_rows_text.append(" | ".join(row_cells))

            if table_rows_text:
                table_text = "\n".join(table_rows_text)
                elements.append(
                    ExtractedElement(
                        text=table_text,
                        element_type="table",
                        section_title=current_section,
                    )
                )
                normalized_paragraphs.append(table_text)

        metadata.total_sections = section_count
        full_text = "\n\n".join(normalized_paragraphs)

        return ExtractedDocument(
            metadata=metadata,
            elements=elements,
            full_text=full_text,
        )
