"""Synthetic regressions: no personal documents or OCR text are fixtures."""

import io
from types import SimpleNamespace
from unittest.mock import Mock

import pymupdf
import pytest
from fastapi.testclient import TestClient

from src.core.config import IngestionSettings
from src.core.exceptions import UnreadableDocumentError
from src.ingestion.pipeline import IngestionPipeline
from src.ingestion.parsers import local_pdf_ocr
from src.ingestion.parsers.pdf_parser import PDFParser


def pdf_bytes(kind="outlines"):
    with pymupdf.open() as doc:
        page = doc.new_page()
        if kind == "outlines":
            # Glyph-like paths, deliberately no fonts, image or text operators.
            page.draw_polyline([(40, 100), (50, 60), (60, 100)], color=(0, 0, 0))
        elif kind == "text":
            page.insert_text((40, 80), "Synthetic searchable policy text.")
        return doc.tobytes()


def test_outlined_page_reaches_ocr_and_chunker(monkeypatch):
    payload = pdf_bytes()
    with pymupdf.open(stream=payload) as doc:
        assert doc[0].get_text() == ""
        assert not doc[0].get_images()
        assert not doc[0].get_fonts()
        assert doc[0].get_drawings()
    ocr = Mock(return_value="Synthetic policy allows twelve training days annually.")
    monkeypatch.setattr("src.ingestion.parsers.pdf_parser.ocr_page", ocr)
    result = IngestionPipeline().process_bytes(payload, "outlined.pdf")
    assert result.total_chunks > 0
    assert result.chunks[0].metadata.page_number == 1
    assert "twelve training days" in result.chunks[0].text
    assert result.metadata.custom_metadata["pdf_extraction"][0]["method"] == "ocr"
    ocr.assert_called_once()


def test_native_text_never_invokes_ocr(monkeypatch):
    ocr = Mock(side_effect=AssertionError("native text must not use OCR"))
    monkeypatch.setattr("src.ingestion.parsers.pdf_parser.ocr_page", ocr)
    result = IngestionPipeline().process_bytes(pdf_bytes("text"), "native.pdf")
    assert "searchable policy" in result.chunks[0].text
    ocr.assert_not_called()


def test_mupdf_fallback_before_ocr(monkeypatch):
    monkeypatch.setattr("src.ingestion.parsers.pdf_parser.PdfReader", Mock(side_effect=ValueError()))
    assert PDFParser()._extract_pages(pdf_bytes("text"))[0][2] == "mupdf"


def test_mixed_blank_and_native_pages_preserve_page_numbers():
    with pymupdf.open() as doc:
        doc.new_page()
        doc.new_page().insert_text((40, 80), "Synthetic page two evidence.")
        result = IngestionPipeline().process_bytes(doc.tobytes(), "mixed.pdf")
    assert result.metadata.total_pages == 2
    assert {c.metadata.page_number for c in result.chunks} == {2}


@pytest.mark.parametrize("payload", [b"%PDF-1.7\nbroken", pdf_bytes("blank")])
def test_unreadable_is_422(payload):
    with pytest.raises(UnreadableDocumentError) as error:
        IngestionPipeline().process_bytes(payload, "unreadable.pdf")
    assert error.value.status_code == 422


def test_missing_ocr_has_actionable_error(monkeypatch):
    monkeypatch.setattr(local_pdf_ocr, "find_tesseract", lambda _: None)
    with pytest.raises(UnreadableDocumentError, match="TESSERACT_CMD"):
        IngestionPipeline().process_bytes(pdf_bytes(), "outlined.pdf")


@pytest.mark.parametrize("failure", ["timeout", "language", "empty"])
def test_ocr_failures_are_safe_client_errors(monkeypatch, failure):
    import subprocess
    monkeypatch.setattr(local_pdf_ocr, "find_tesseract", lambda _: "synthetic.exe")
    runner = Mock()
    if failure == "timeout":
        runner.side_effect = subprocess.TimeoutExpired("synthetic", 1)
    else:
        runner.return_value = SimpleNamespace(returncode=int(failure == "language"), stdout=b"", stderr=b"private diagnostic")
    monkeypatch.setattr(local_pdf_ocr.subprocess, "run", runner)
    page = SimpleNamespace(rect=SimpleNamespace(width=612, height=792), get_pixmap=lambda **_: SimpleNamespace(tobytes=lambda _: b"png"))
    with pytest.raises(UnreadableDocumentError) as error:
        local_pdf_ocr.ocr_page(page, IngestionSettings(), 2)
    assert error.value.status_code == 422
    assert "private diagnostic" not in str(error.value)


def test_upload_unreadable_returns_422_without_indexing():
    from src.api.app import app
    from src.api.dependencies import get_indexing_service
    from src.indexing.service import IndexingService
    # Real ingestion; mocks must never receive any storage/embedding writes.
    embedding, vectors, metadata, bm25 = Mock(), Mock(), Mock(), Mock()
    metadata.get_document_by_checksum.return_value = None
    service = IndexingService(IngestionPipeline(), embedding, vectors, metadata, bm25)
    previous = dict(app.dependency_overrides)
    app.dependency_overrides[get_indexing_service] = lambda: service
    try:
        response = TestClient(app).post("/api/v1/documents/upload", files={"file": ("unreadable.pdf", io.BytesIO(pdf_bytes("blank")), "application/pdf")})
        assert response.status_code == 422
        assert "readable text" in response.json()["error"]["message"].lower()
        assert not embedding.mock_calls
        assert not vectors.mock_calls
        assert len(metadata.mock_calls) == 1
        metadata.get_document_by_checksum.assert_called_once()
        assert not bm25.mock_calls
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def test_real_local_ocr_synthetic_raster():
    if not local_pdf_ocr.find_tesseract():
        pytest.skip("Local Tesseract is optional on fresh installations")
    with pymupdf.open() as source, pymupdf.open() as scanned:
        page = source.new_page()
        page.insert_text((60, 100), "Synthetic policy: training lasts twelve days.", fontsize=20)
        scanned.new_page().insert_image(page.rect, stream=page.get_pixmap(dpi=200).tobytes("png"))
        result = IngestionPipeline().process_bytes(scanned.tobytes(), "synthetic-scan.pdf")
    assert "twelve days" in result.chunks[0].text.lower()
    assert result.metadata.custom_metadata["pdf_extraction"][0]["method"] == "ocr"
