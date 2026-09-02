"""Base abstract parser definition for all document formats."""

from abc import ABC, abstractmethod
from src.ingestion.models import DocumentMetadata, ExtractedDocument


class BaseParser(ABC):
    """Abstract base parser interface."""

    @abstractmethod
    def parse(self, content: bytes, metadata: DocumentMetadata) -> ExtractedDocument:
        """Parse raw document byte content into a structured ExtractedDocument.

        Args:
            content: Raw file content in bytes.
            metadata: Pre-populated document metadata.

        Returns:
            ExtractedDocument containing metadata, elements, and full text.

        Raises:
            IngestionError: If parsing fails due to corrupted or unreadable structure.
        """
        pass
