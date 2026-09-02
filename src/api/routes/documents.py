"""FastAPI endpoints for document upload, ingestion, listing, and deletion."""

from typing import List
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from src.api.dependencies import get_indexing_service, get_sqlite_store
from src.api.schemas import DocumentItemResponse, DocumentUploadResponse
from src.core.config import get_settings
from src.core.exceptions import NotFoundError, ValidationError
from src.core.logging import setup_logging
from src.indexing.service import IndexingService
from src.storage.sqlite_metadata import SQLiteMetadataStore

router = APIRouter(prefix="/api/v1/documents", tags=["Documents"])
logger = setup_logging()

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".markdown"}


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and index an enterprise document",
    description="Accepts multi-format document uploads (PDF, DOCX, TXT, MD), validates size/format, and executes the complete ingestion, chunking, embedding, and vector storage pipeline.",
)
async def upload_document(
    file: UploadFile = File(..., description="Document file to upload (PDF, DOCX, TXT, MD)"),
    indexing_service: IndexingService = Depends(get_indexing_service),
) -> DocumentUploadResponse:
    """Upload a document and index it into the knowledge base."""
    filename = file.filename or "unknown_document"
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext not in SUPPORTED_EXTENSIONS:
        raise ValidationError(
            f"Unsupported file format '{ext}'. Allowed formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    # Read binary content
    try:
        content = await file.read()
    except Exception as err:
        raise ValidationError(f"Failed to read uploaded file payload: {err}") from err

    if not content or len(content) == 0:
        raise ValidationError("Uploaded file is empty (0 bytes).")

    # Validate file size limits
    max_bytes = get_settings().ingestion.max_upload_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise ValidationError(
            f"File size ({len(content) / (1024*1024):.2f} MB) exceeds maximum allowed size ({get_settings().ingestion.max_upload_size_mb} MB)."
        )

    logger.info("Received document upload: '%s' (%d bytes)", filename, len(content))

    # Execute indexing pipeline
    res = indexing_service.index_bytes(content=content, filename=filename)

    return DocumentUploadResponse(
        document_id=res.document_id,
        document_name=res.document_name,
        document_type=res.document_type,
        total_chunks=res.total_chunks,
        total_vectors_indexed=res.total_vectors_indexed,
        status=res.status,
        is_duplicate=res.is_duplicate,
        duration_seconds=res.duration_seconds,
    )


@router.get(
    "",
    response_model=List[DocumentItemResponse],
    summary="List all indexed documents",
    description="Retrieve metadata manifests for all documents currently tracked in the application metadata store.",
)
def list_documents(
    metadata_store: SQLiteMetadataStore = Depends(get_sqlite_store),
) -> List[DocumentItemResponse]:
    """Return all document records from SQLite metadata repository."""
    docs = metadata_store.list_documents()
    return [
        DocumentItemResponse(
            document_id=d["document_id"],
            document_name=d["document_name"],
            document_type=d["document_type"],
            source_path=d.get("source_path"),
            file_size_bytes=d.get("file_size_bytes", 0),
            checksum_sha256=d.get("checksum_sha256", ""),
            total_pages=d.get("total_pages"),
            total_sections=d.get("total_sections"),
            total_chunks=d.get("total_chunks", 0),
            total_characters=d.get("total_characters", 0),
            status=d.get("status", "indexed"),
            error_message=d.get("error_message"),
            created_at=d.get("created_at", ""),
            updated_at=d.get("updated_at", ""),
        )
        for d in docs
    ]


@router.get(
    "/{document_id}",
    response_model=DocumentItemResponse,
    summary="Get document details by ID",
    description="Retrieve document metadata manifest for a specific document ID.",
)
def get_document(
    document_id: str,
    metadata_store: SQLiteMetadataStore = Depends(get_sqlite_store),
) -> DocumentItemResponse:
    """Retrieve single document metadata record."""
    d = metadata_store.get_document(document_id)
    if not d:
        raise NotFoundError(f"Document with ID '{document_id}' not found.")

    return DocumentItemResponse(
        document_id=d["document_id"],
        document_name=d["document_name"],
        document_type=d["document_type"],
        source_path=d.get("source_path"),
        file_size_bytes=d.get("file_size_bytes", 0),
        checksum_sha256=d.get("checksum_sha256", ""),
        total_pages=d.get("total_pages"),
        total_sections=d.get("total_sections"),
        total_chunks=d.get("total_chunks", 0),
        total_characters=d.get("total_characters", 0),
        status=d.get("status", "indexed"),
        error_message=d.get("error_message"),
        created_at=d.get("created_at", ""),
        updated_at=d.get("updated_at", ""),
    )


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a document and purge vector records",
    description="Deletes document metadata from SQLite, purges all associated vector points from Qdrant, and removes chunks from the BM25 index.",
)
def delete_document(
    document_id: str,
    indexing_service: IndexingService = Depends(get_indexing_service),
    metadata_store: SQLiteMetadataStore = Depends(get_sqlite_store),
) -> dict:
    """Delete document across all storage layers."""
    doc = metadata_store.get_document(document_id)
    if not doc:
        raise NotFoundError(f"Document with ID '{document_id}' not found.")

    success = indexing_service.delete_document(document_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to completely delete document '{document_id}'.",
        )

    return {
        "status": "deleted",
        "document_id": document_id,
        "document_name": doc.get("document_name"),
        "message": "Document successfully purged from SQLite, Qdrant, and BM25 index.",
    }
