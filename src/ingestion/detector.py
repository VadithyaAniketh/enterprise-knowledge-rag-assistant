"""File type detection and validation for incoming documents."""

import hashlib
import os
import zipfile
from pathlib import Path
from typing import Optional, Tuple, Union
import io

from src.core.exceptions import ValidationError
from src.ingestion.models import DocumentType

SUPPORTED_EXTENSIONS = {
    ".pdf": DocumentType.PDF,
    ".docx": DocumentType.DOCX,
    ".txt": DocumentType.TXT,
    ".md": DocumentType.MARKDOWN,
    ".markdown": DocumentType.MARKDOWN,
}

# Magic byte signatures
PDF_MAGIC = b"%PDF"
ZIP_MAGIC = b"PK\x03\x04"


class DocumentDetector:
    """Validates document format, integrity, and extracts file metadata."""

    @staticmethod
    def compute_sha256(content: bytes) -> str:
        """Compute SHA-256 hex digest of file bytes."""
        return hashlib.sha256(content).hexdigest()

    @classmethod
    def detect_and_validate(
        cls,
        file_path: Optional[Union[str, Path]] = None,
        content: Optional[bytes] = None,
        filename: Optional[str] = None,
        max_size_bytes: int = 25 * 1024 * 1024,  # 25 MB default
    ) -> Tuple[DocumentType, bytes, str]:
        """Detect and validate document type, ensuring bytes match file extension.

        Args:
            file_path: Path to the document on disk (if reading from filesystem).
            content: In-memory byte content (if uploaded via API/Streamlit).
            filename: Explicit filename (required if content is provided).
            max_size_bytes: Maximum allowed file size in bytes.

        Returns:
            Tuple of (DocumentType, file_bytes, resolved_filename).

        Raises:
            ValidationError: If file is missing, empty, oversized, unsupported, or corrupt.
        """
        # Resolve filename and read bytes
        if file_path is not None:
            path = Path(file_path)
            if not path.exists():
                raise ValidationError(f"Document file not found: {path}")
            if not path.is_file():
                raise ValidationError(f"Specified path is not a file: {path}")
            resolved_filename = path.name
            raw_bytes = path.read_bytes()
        elif content is not None and filename is not None:
            resolved_filename = filename
            raw_bytes = content
        else:
            raise ValidationError("Either file_path or both (content, filename) must be provided.")

        # Check size constraints
        size_bytes = len(raw_bytes)
        if size_bytes == 0:
            raise ValidationError(f"Document '{resolved_filename}' is empty (0 bytes).")
        if size_bytes > max_size_bytes:
            raise ValidationError(
                f"Document '{resolved_filename}' exceeds maximum allowed size "
                f"({size_bytes / (1024 * 1024):.2f} MB > {max_size_bytes / (1024 * 1024):.2f} MB)."
            )

        # Check file extension
        ext = os.path.splitext(resolved_filename)[1].lower()
        if ext not in SUPPORTED_EXTENSIONS:
            supported = ", ".join(sorted(SUPPORTED_EXTENSIONS.keys()))
            raise ValidationError(
                f"Unsupported file extension '{ext}' for '{resolved_filename}'. "
                f"Supported formats: {supported}"
            )

        expected_type = SUPPORTED_EXTENSIONS[ext]

        # Verify content signature / magic bytes against expected type
        cls._verify_content_signature(raw_bytes, expected_type, resolved_filename)

        return expected_type, raw_bytes, resolved_filename

    @classmethod
    def _verify_content_signature(
        cls,
        content: bytes,
        expected_type: DocumentType,
        filename: str,
    ) -> None:
        """Validate content bytes to protect against mismatched or corrupted files."""
        if expected_type == DocumentType.PDF:
            if not content.startswith(PDF_MAGIC):
                raise ValidationError(
                    f"File '{filename}' has .pdf extension but lacks valid PDF header signature."
                )

        elif expected_type == DocumentType.DOCX:
            if not content.startswith(ZIP_MAGIC):
                raise ValidationError(
                    f"File '{filename}' has .docx extension but is not a valid ZIP/OpenXML container."
                )
            try:
                with zipfile.ZipFile(io.BytesIO(content)) as zf:
                    namelist = zf.namelist()
                    if not any(
                        name in namelist for name in ["[Content_Types].xml", "word/document.xml"]
                    ):
                        raise ValidationError(
                            f"File '{filename}' is a zip archive but lacks DOCX Word document structure."
                        )
            except zipfile.BadZipFile as err:
                raise ValidationError(
                    f"File '{filename}' is a corrupted DOCX file: {err}"
                ) from err

        elif expected_type in (DocumentType.TXT, DocumentType.MARKDOWN):
            # Check decodability
            try:
                content.decode("utf-8")
            except UnicodeDecodeError:
                try:
                    content.decode("latin-1")
                except UnicodeDecodeError as err:
                    raise ValidationError(
                        f"File '{filename}' is not a decodable text file: {err}"
                    ) from err
