"""PDF document parser using pypdf."""

import io
from typing import List
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from src.core.exceptions import IngestionError
from src.ingestion.models import DocumentMetadata, ExtractedDocument, ExtractedElement
from src.ingestion.normalizer import TextNormalizer
from src.ingestion.parsers.base import BaseParser


class PDFParser(BaseParser):
    """Parses PDF documents into structured elements with page-level tracking."""

    def parse(self, content: bytes, metadata: DocumentMetadata) -> ExtractedDocument:
        """Extract text from PDF pages, preserving page numbers."""
        try:
            reader = PdfReader(io.BytesIO(content))
        except PdfReadError as err:
            raise IngestionError(
                f"Failed to read PDF document '{metadata.document_name}': {err}"
            ) from err
        except Exception as err:
            raise IngestionError(
                f"Unexpected error opening PDF document '{metadata.document_name}': {err}"
            ) from err

        if reader.is_encrypted:
            raise IngestionError(
                f"PDF document '{metadata.document_name}' is password-protected or encrypted."
            )

        total_pages = len(reader.pages)
        metadata.total_pages = total_pages

        elements: List[ExtractedElement] = []
        normalized_page_texts: List[str] = []

        for idx, page in enumerate(reader.pages):
            page_number = idx + 1
            try:
                raw_text = page.extract_text() or ""
            except Exception as err:
                raise IngestionError(
                    f"Error extracting text from page {page_number} of '{metadata.document_name}': {err}"
                ) from err

            cleaned_text = TextNormalizer.normalize_text(raw_text)
            if not cleaned_text:
                continue

            normalized_page_texts.append(cleaned_text)

            # Split page text into paragraph blocks
            paragraphs = cleaned_text.split("\n\n")
            for para in paragraphs:
                para_clean = para.strip()
                if not para_clean:
                    continue

                # Check if paragraph looks like a heading (e.g. short line, uppercase or numbered)
                is_heading = len(para_clean) < 80 and ("\n" not in para_clean) and (
                    para_clean.isupper() or para_clean.startswith(("Section", "Chapter", "1.", "2.", "3.", "4.", "5.", "6.", "7.", "8.", "9."))
                )

                elements.append(
                    ExtractedElement(
                        text=para_clean,
                        element_type="heading" if is_heading else "paragraph",
                        page_number=page_number,
                        section_title=para_clean if is_heading else None,
                    )
                )

        full_text = "\n\n".join(normalized_page_texts)

        return ExtractedDocument(
            metadata=metadata,
            elements=elements,
            full_text=full_text,
        )
