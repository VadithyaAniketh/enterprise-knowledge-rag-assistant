"""Unit tests for document ingestion, parsers, normalization, chunking, and pipeline."""

from pathlib import Path
import pytest

from src.core.exceptions import IngestionError, ValidationError
from src.ingestion.chunker import StructureAwareChunker
from src.ingestion.detector import DocumentDetector
from src.ingestion.models import DocumentMetadata, DocumentType, ProcessedDocument
from src.ingestion.normalizer import TextNormalizer
from src.ingestion.parsers.docx_parser import DOCXParser
from src.ingestion.parsers.markdown_parser import MarkdownParser
from src.ingestion.parsers.pdf_parser import PDFParser
from src.ingestion.parsers.txt_parser import TXTParser
from src.ingestion.pipeline import IngestionPipeline

FIXTURES_DIR = Path("tests/fixtures/documents")


@pytest.fixture
def sample_md_path() -> Path:
    return FIXTURES_DIR / "employee_handbook.md"


@pytest.fixture
def sample_txt_path() -> Path:
    return FIXTURES_DIR / "remote_work_policy.txt"


@pytest.fixture
def sample_docx_path() -> Path:
    return FIXTURES_DIR / "leave_policy.docx"


@pytest.fixture
def sample_pdf_path() -> Path:
    return FIXTURES_DIR / "it_security_policy.pdf"


# ==============================================================================
# 1. Document Detection & Validation Tests
# ==============================================================================

def test_detect_supported_formats(
    sample_md_path: Path,
    sample_txt_path: Path,
    sample_docx_path: Path,
    sample_pdf_path: Path,
) -> None:
    """Verify detector correctly identifies all supported formats."""
    doc_type, _, fname = DocumentDetector.detect_and_validate(file_path=sample_md_path)
    assert doc_type == DocumentType.MARKDOWN
    assert fname == "employee_handbook.md"

    doc_type, _, fname = DocumentDetector.detect_and_validate(file_path=sample_txt_path)
    assert doc_type == DocumentType.TXT
    assert fname == "remote_work_policy.txt"

    doc_type, _, fname = DocumentDetector.detect_and_validate(file_path=sample_docx_path)
    assert doc_type == DocumentType.DOCX
    assert fname == "leave_policy.docx"

    doc_type, _, fname = DocumentDetector.detect_and_validate(file_path=sample_pdf_path)
    assert doc_type == DocumentType.PDF
    assert fname == "it_security_policy.pdf"


def test_reject_unsupported_extensions() -> None:
    """Verify detector rejects unsupported formats with clear error."""
    with pytest.raises(ValidationError) as exc:
        DocumentDetector.detect_and_validate(
            content=b"print('hello')",
            filename="script.py",
        )
    assert "Unsupported file extension '.py'" in str(exc.value)

    with pytest.raises(ValidationError) as exc:
        DocumentDetector.detect_and_validate(
            content=b"\x89PNG\r\n\x1a\n",
            filename="image.png",
        )
    assert "Unsupported file extension '.png'" in str(exc.value)


def test_reject_empty_document() -> None:
    """Verify detector rejects empty byte content."""
    with pytest.raises(ValidationError) as exc:
        DocumentDetector.detect_and_validate(
            content=b"",
            filename="empty.txt",
        )
    assert "is empty (0 bytes)" in str(exc.value)


def test_reject_oversized_document() -> None:
    """Verify detector rejects documents exceeding maximum allowed bytes."""
    with pytest.raises(ValidationError) as exc:
        DocumentDetector.detect_and_validate(
            content=b"A" * 200,
            filename="test.txt",
            max_size_bytes=100,
        )
    assert "exceeds maximum allowed size" in str(exc.value)


def test_reject_corrupted_pdf_signature() -> None:
    """Verify detector rejects PDF file lacking valid magic header."""
    with pytest.raises(ValidationError) as exc:
        DocumentDetector.detect_and_validate(
            content=b"THIS_IS_NOT_A_PDF_STREAM",
            filename="invalid.pdf",
        )
    assert "lacks valid PDF header signature" in str(exc.value)


def test_reject_corrupted_docx_container() -> None:
    """Verify detector rejects DOCX file with invalid zip header."""
    with pytest.raises(ValidationError) as exc:
        DocumentDetector.detect_and_validate(
            content=b"CORRUPTED_WORD_CONTENT",
            filename="corrupt.docx",
        )
    assert "not a valid ZIP/OpenXML container" in str(exc.value)


def test_reject_nonexistent_file() -> None:
    """Verify detector raises ValidationError for missing file path."""
    with pytest.raises(ValidationError) as exc:
        DocumentDetector.detect_and_validate(file_path="nonexistent_file.pdf")
    assert "not found" in str(exc.value)


# ==============================================================================
# 2. Text Normalization Tests
# ==============================================================================

def test_text_normalization_cleaning() -> None:
    """Verify normalizer cleans whitespace, linebreaks, and control chars while preserving words."""
    raw_input = (
        "  Line with leading and trailing spaces   \r\n"
        "Line with \u00a0 non-breaking space.\r\n\r\n\r\n\r\n"
        "Line with \x00 null \x07 bell \x0b vertical tab.\n"
        "Normal sentence."
    )
    normalized = TextNormalizer.normalize_text(raw_input)

    assert "\r" not in normalized
    assert "\x00" not in normalized
    assert "\x07" not in normalized
    assert "\x0b" not in normalized
    assert "\u00a0" not in normalized
    assert "Line with leading and trailing spaces" in normalized
    assert "Line with non-breaking space." in normalized
    assert "\n\n\n" not in normalized  # Collapsed into maximum 2 newlines


def test_clean_section_title() -> None:
    """Verify cleaning of markdown and formatting characters from titles."""
    assert TextNormalizer.clean_section_title("### 2.1 Security Guidelines  ") == "2.1 Security Guidelines"
    assert TextNormalizer.clean_section_title(None) is None
    assert TextNormalizer.clean_section_title("") is None


# ==============================================================================
# 3. Parser Unit Tests
# ==============================================================================

def test_markdown_parser(sample_md_path: Path) -> None:
    """Verify Markdown parser extracts headings, levels, and sections."""
    content = sample_md_path.read_bytes()
    meta = DocumentMetadata(
        document_id="doc_md_1",
        document_name=sample_md_path.name,
        document_type=DocumentType.MARKDOWN,
        checksum_sha256="fake_sha",
    )
    parser = MarkdownParser()
    extracted = parser.parse(content, meta)

    assert extracted.metadata.document_name == "employee_handbook.md"
    assert len(extracted.elements) > 0
    assert extracted.metadata.total_sections >= 4

    headings = [el for el in extracted.elements if el.element_type == "heading"]
    assert any("Introduction" in h.text for h in headings)
    assert any("Workplace Conduct" in h.text for h in headings)

    paragraphs = [el for el in extracted.elements if el.element_type == "paragraph"]
    assert any(p.section_title is not None for p in paragraphs)


def test_markdown_parser_empty_content() -> None:
    """Verify Markdown parser handles empty string content gracefully."""
    meta = DocumentMetadata(
        document_id="doc_empty",
        document_name="empty.md",
        document_type=DocumentType.MARKDOWN,
        checksum_sha256="fake_sha",
    )
    extracted = MarkdownParser().parse(b"", meta)
    assert extracted.elements == []
    assert extracted.full_text == ""


def test_txt_parser(sample_txt_path: Path) -> None:
    """Verify Plain Text parser extracts paragraphs and detects section lines."""
    content = sample_txt_path.read_bytes()
    meta = DocumentMetadata(
        document_id="doc_txt_1",
        document_name=sample_txt_path.name,
        document_type=DocumentType.TXT,
        checksum_sha256="fake_sha",
    )
    parser = TXTParser()
    extracted = parser.parse(content, meta)

    assert extracted.metadata.document_name == "remote_work_policy.txt"
    assert len(extracted.elements) > 0
    assert "Remote Work & Hybrid Operations Policy" in extracted.full_text
    assert extracted.metadata.total_sections >= 3


def test_docx_parser(sample_docx_path: Path) -> None:
    """Verify DOCX parser extracts headings and paragraph text."""
    content = sample_docx_path.read_bytes()
    meta = DocumentMetadata(
        document_id="doc_docx_1",
        document_name=sample_docx_path.name,
        document_type=DocumentType.DOCX,
        checksum_sha256="fake_sha",
    )
    parser = DOCXParser()
    extracted = parser.parse(content, meta)

    assert extracted.metadata.document_name == "leave_policy.docx"
    assert len(extracted.elements) > 0
    assert "Annual Paid Time Off" in extracted.full_text
    assert extracted.metadata.total_sections >= 3


def test_pdf_parser(sample_pdf_path: Path) -> None:
    """Verify PDF parser extracts pages, page numbers, and text content."""
    content = sample_pdf_path.read_bytes()
    meta = DocumentMetadata(
        document_id="doc_pdf_1",
        document_name=sample_pdf_path.name,
        document_type=DocumentType.PDF,
        checksum_sha256="fake_sha",
    )
    parser = PDFParser()
    extracted = parser.parse(content, meta)

    assert extracted.metadata.document_name == "it_security_policy.pdf"
    assert extracted.metadata.total_pages == 2
    assert len(extracted.elements) > 0

    page_numbers = {el.page_number for el in extracted.elements if el.page_number is not None}
    assert 1 in page_numbers
    assert 2 in page_numbers
    assert "Password Standards" in extracted.full_text
    assert "Incident Response" in extracted.full_text


def test_pdf_parser_corrupted_stream_raises_ingestion_error() -> None:
    """Verify PDF parser raises IngestionError on corrupted streams."""
    meta = DocumentMetadata(
        document_id="doc_pdf_corrupt",
        document_name="corrupt.pdf",
        document_type=DocumentType.PDF,
        checksum_sha256="fake_sha",
    )
    with pytest.raises(IngestionError):
        PDFParser().parse(b"%PDF-1.4\nINVALID_CORRUPTED_DATA\n%%EOF", meta)


# ==============================================================================
# 4. Structure-Aware Chunker Tests
# ==============================================================================

def test_chunker_configurable_size_and_overlap(sample_md_path: Path) -> None:
    """Verify chunker respects configurable size and creates overlapping chunks."""
    content = sample_md_path.read_bytes()
    meta = DocumentMetadata(
        document_id="doc_md_test",
        document_name=sample_md_path.name,
        document_type=DocumentType.MARKDOWN,
        checksum_sha256="test_sha",
    )
    extracted = MarkdownParser().parse(content, meta)

    chunker = StructureAwareChunker(chunk_size=200, chunk_overlap=30)
    chunks = chunker.chunk_document(extracted)

    assert len(chunks) > 1
    for chunk in chunks:
        assert len(chunk.text) <= 200
        assert chunk.metadata.document_id == "doc_md_test"
        assert chunk.metadata.document_name == "employee_handbook.md"
        assert chunk.metadata.document_type == DocumentType.MARKDOWN
        assert chunk.chunk_id is not None
        assert chunk.metadata.char_count == len(chunk.text)


def test_chunker_invalid_overlap_raises_error() -> None:
    """Verify chunker rejects overlap greater than or equal to chunk size."""
    with pytest.raises(ValueError):
        StructureAwareChunker(chunk_size=100, chunk_overlap=100)

    with pytest.raises(ValueError):
        StructureAwareChunker(chunk_size=100, chunk_overlap=150)


def test_deterministic_chunk_ids(sample_txt_path: Path) -> None:
    """Verify chunker produces identical deterministic chunk IDs for identical content."""
    pipeline = IngestionPipeline(chunk_size=300, chunk_overlap=40)

    proc1 = pipeline.process_file(sample_txt_path, document_id="fixed_doc_id")
    proc2 = pipeline.process_file(sample_txt_path, document_id="fixed_doc_id")

    assert len(proc1.chunks) == len(proc2.chunks)
    for c1, c2 in zip(proc1.chunks, proc2.chunks):
        assert c1.chunk_id == c2.chunk_id
        assert c1.chunk_index == c2.chunk_index
        assert c1.text == c2.text


def test_metadata_preservation_across_chunks(sample_pdf_path: Path) -> None:
    """Verify page numbers and document attributes are preserved on every chunk."""
    pipeline = IngestionPipeline(chunk_size=250, chunk_overlap=30)
    processed = pipeline.process_file(sample_pdf_path)

    assert processed.total_chunks > 0
    assert processed.metadata.total_pages == 2

    chunk_pages = [c.metadata.page_number for c in processed.chunks if c.metadata.page_number is not None]
    assert 1 in chunk_pages
    assert 2 in chunk_pages


# ==============================================================================
# 5. End-to-End Ingestion Pipeline Tests
# ==============================================================================

def test_pipeline_process_all_sample_files(
    sample_md_path: Path,
    sample_txt_path: Path,
    sample_docx_path: Path,
    sample_pdf_path: Path,
) -> None:
    """Verify pipeline successfully processes all 4 document formats into ProcessedDocument."""
    pipeline = IngestionPipeline()

    for path in [sample_md_path, sample_txt_path, sample_docx_path, sample_pdf_path]:
        result = pipeline.process_file(path)
        assert isinstance(result, ProcessedDocument)
        assert result.metadata.document_name == path.name
        assert result.total_chunks > 0
        assert len(result.chunks) == result.total_chunks
        assert result.total_characters > 0
        assert result.metadata.checksum_sha256 is not None
        assert result.metadata.document_id.startswith("doc_")


def test_pipeline_process_bytes_with_custom_metadata() -> None:
    """Verify pipeline processes raw in-memory bytes with custom metadata."""
    pipeline = IngestionPipeline(chunk_size=150, chunk_overlap=20)
    text_content = b"# Security Policy\n\nAll passwords must be 16 characters or longer."
    custom = {"department": "InfoSec", "confidentiality": "internal"}

    processed = pipeline.process_bytes(
        content=text_content,
        filename="policy.md",
        document_id="custom_sec_001",
        custom_metadata=custom,
    )

    assert processed.metadata.document_id == "custom_sec_001"
    assert processed.metadata.custom_metadata["department"] == "InfoSec"
    assert processed.metadata.custom_metadata["confidentiality"] == "internal"
    assert processed.total_chunks >= 1
    assert "Security Policy" in processed.chunks[0].text
