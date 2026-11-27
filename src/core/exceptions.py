"""Application base exceptions hierarchy."""

from typing import Any, Optional


class AppError(Exception):
    """Base exception for all application-specific errors."""

    def __init__(
        self,
        message: str,
        status_code: int = 500,
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class ConfigurationError(AppError):
    """Raised when application configuration is missing or invalid."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=500, details=details)


class ValidationError(AppError):
    """Raised when incoming input or document fails domain validation."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=422, details=details)


class NotFoundError(AppError):
    """Raised when a requested resource (document, chunk, collection) is not found."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=404, details=details)


class IngestionError(AppError):
    """Raised when document ingestion or parsing fails."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=500, details=details)


class UnreadableDocumentError(IngestionError):
    """A document cannot yield readable text; actionable client error, not HTTP 500."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(message, details)
        self.status_code = 422


class StorageError(AppError):
    """Raised when vector database or metadata storage operations fail."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=502, details=details)


class RetrievalError(AppError):
    """Raised when vector/BM25 retrieval or reranking fails."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=500, details=details)


class GenerationError(AppError):
    """Raised when LLM generation or citation verification fails."""

    def __init__(self, message: str, details: Optional[Any] = None, status_code: int = 502) -> None:
        super().__init__(message=message, status_code=status_code, details=details)
