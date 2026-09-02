"""Unit tests for custom exception hierarchy."""

from src.core.exceptions import (
    AppError,
    ConfigurationError,
    GenerationError,
    IngestionError,
    NotFoundError,
    RetrievalError,
    StorageError,
    ValidationError,
)


def test_exception_status_codes() -> None:
    """Verify default HTTP status codes for each custom exception."""
    assert AppError("base").status_code == 500
    assert ConfigurationError("config").status_code == 500
    assert ValidationError("validation").status_code == 422
    assert NotFoundError("not found").status_code == 404
    assert IngestionError("ingestion").status_code == 500
    assert StorageError("storage").status_code == 502
    assert RetrievalError("retrieval").status_code == 500
    assert GenerationError("generation").status_code == 502


def test_exception_details() -> None:
    """Verify custom details payload attached to exceptions."""
    err = ValidationError("Field missing", details={"field": "document_id"})
    assert err.message == "Field missing"
    assert err.details == {"field": "document_id"}
