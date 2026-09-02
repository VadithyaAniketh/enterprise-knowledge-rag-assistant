"""Document ingestion, parsing, normalization, and chunking package."""

from src.ingestion.chunker import StructureAwareChunker
from src.ingestion.detector import DocumentDetector
from src.ingestion.models import (
    ChunkMetadata,
    DocumentChunk,
    DocumentMetadata,
    DocumentType,
    ExtractedDocument,
    ExtractedElement,
    ProcessedDocument,
)
from src.ingestion.normalizer import TextNormalizer
from src.ingestion.parsers import (
    BaseParser,
    DOCXParser,
    MarkdownParser,
    PDFParser,
    TXTParser,
)
from src.ingestion.pipeline import IngestionPipeline

__all__ = [
    "DocumentType",
    "DocumentMetadata",
    "ExtractedElement",
    "ExtractedDocument",
    "ChunkMetadata",
    "DocumentChunk",
    "ProcessedDocument",
    "DocumentDetector",
    "TextNormalizer",
    "BaseParser",
    "PDFParser",
    "DOCXParser",
    "TXTParser",
    "MarkdownParser",
    "StructureAwareChunker",
    "IngestionPipeline",
]
