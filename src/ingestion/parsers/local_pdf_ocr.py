"""Local-only page OCR. PNG input and extracted text stay in process memory."""

import os
from pathlib import Path
import shutil
import subprocess

from src.core.config import data_directory
from src.core.exceptions import UnreadableDocumentError


def find_tesseract(configured=None):
    """Support an explicit command, PATH, portable D: install or standard Windows install."""
    if configured:
        candidate = shutil.which(configured) or configured
        return str(candidate) if Path(candidate).is_file() else None
    candidates = [shutil.which("tesseract"), data_directory() / "tools/tesseract/tesseract.exe"]
    if os.name == "nt":
        candidates.append(Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Tesseract-OCR/tesseract.exe")
    return next((str(path) for path in candidates if path and Path(path).is_file()), None)


def ocr_page(page, settings, page_number):
    """Render text outlines/scans and OCR locally; never invoke a remote service."""
    command = find_tesseract(settings.tesseract_cmd)
    if not settings.pdf_ocr_enabled or not command:
        raise UnreadableDocumentError(
            f"PDF page {page_number} has visible content but no selectable text. "
            "Enable PDF_OCR_ENABLED and install local Tesseract with its language data; "
            "set TESSERACT_CMD, or export a searchable PDF."
        )
    scale = settings.pdf_ocr_dpi / 72
    if page.rect.width * page.rect.height * scale * scale > 25_000_000:
        raise UnreadableDocumentError(f"PDF page {page_number} is too large for local OCR. Export a smaller page size or reduce PDF_OCR_DPI.")
    args = [command, "stdin", "stdout", "-l", settings.pdf_ocr_language, "--psm", "3"]
    data = Path(command).parent / "tessdata"
    if data.is_dir():
        args += ["--tessdata-dir", str(data)]
    try:
        png = page.get_pixmap(dpi=settings.pdf_ocr_dpi, alpha=False).tobytes("png")
        result = subprocess.run(
            args, input=png, capture_output=True, timeout=settings.pdf_ocr_timeout_seconds,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        raise UnreadableDocumentError(f"Local OCR timed out on PDF page {page_number}. Try a smaller PDF_OCR_DPI or a searchable PDF.") from None
    except Exception:
        raise UnreadableDocumentError(f"Cannot render or OCR PDF page {page_number}. Check the local Tesseract installation or export a searchable PDF.") from None
    if result.returncode:
        # OCR stderr may contain document details; never expose it in errors or logs.
        raise UnreadableDocumentError(f"Local OCR failed on PDF page {page_number}. Check Tesseract and the configured OCR language data.")
    text = result.stdout.decode("utf-8", errors="replace")
    if not any(char.isalnum() for char in text):
        raise UnreadableDocumentError(f"No readable text was detected on PDF page {page_number}, even with local OCR. Upload a clearer scan or export a searchable PDF.")
    return text
