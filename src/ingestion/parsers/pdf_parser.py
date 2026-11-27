"""Page-preserving PDF extraction with local OCR for scans and outlined text."""

import io
from typing import List
from pypdf import PdfReader

from src.core.exceptions import UnreadableDocumentError
from src.core.config import get_settings
from src.ingestion.parsers.local_pdf_ocr import ocr_page
from src.ingestion.models import DocumentMetadata, ExtractedDocument, ExtractedElement
from src.ingestion.normalizer import TextNormalizer
from src.ingestion.parsers.base import BaseParser


class PDFParser(BaseParser):
    """Parses PDF documents into structured elements with page-level tracking."""

    def parse(self, content: bytes, metadata: DocumentMetadata) -> ExtractedDocument:
        """Extract every page locally, preserving page numbers for citations."""
        extracted_pages = self._extract_pages(content)
        metadata.total_pages = len(extracted_pages)
        metadata.custom_metadata["pdf_extraction"] = [
            {"page": page, "method": method, "characters": len(text)}
            for page, text, method in extracted_pages
        ]
        elements: List[ExtractedElement] = []
        normalized_page_texts: List[str] = []
        for page_number, cleaned_text, method in extracted_pages:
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
        if not full_text.strip():
            raise UnreadableDocumentError(
                "This PDF contains no readable text. Upload a clearer scan or export a searchable PDF."
            )

        return ExtractedDocument(
            metadata=metadata,
            elements=elements,
            full_text=full_text,
        )


    def _extract_pages(self, content: bytes):
        import pymupdf

        settings = get_settings().ingestion
        try:
            reader = PdfReader(io.BytesIO(content))
        except Exception:
            reader = None
        pages = []
        try:
            with pymupdf.open(stream=content, filetype="pdf") as document:
                if document.needs_pass or (reader is not None and reader.is_encrypted):
                    raise UnreadableDocumentError("This PDF is password-protected or encrypted. Upload an unlocked copy.")
                for index, page in enumerate(document):
                    try:
                        raw = reader.pages[index].extract_text() if reader is not None else ""
                    except Exception:
                        raw = ""
                    text = TextNormalizer.normalize_text(raw or "")
                    method = "pypdf"
                    if not any(char.isalnum() for char in text):
                        text = TextNormalizer.normalize_text(page.get_text("text", sort=True))
                        method = "mupdf"
                    if not any(char.isalnum() for char in text):
                        if page.get_images() or page.get_drawings():
                            text = TextNormalizer.normalize_text(ocr_page(page, settings, index + 1))
                            method = "ocr"
                        else:
                            text, method = "", "blank"
                    pages.append((index + 1, text, method))
        except UnreadableDocumentError:
            raise
        except Exception:
            raise UnreadableDocumentError("This PDF could not be read. It may be damaged or unsupported. Export a new searchable PDF and try again.") from None
        return pages
