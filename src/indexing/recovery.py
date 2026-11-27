"""Rebuild lexical retrieval from Qdrant payloads, verified against SQLite."""

from src.core.exceptions import StorageError


def restore_bm25(metadata_store, qdrant_adapter, bm25_retriever) -> int:
    """Fail visibly on incomplete storage; never infer recovery from metadata alone."""
    documents = metadata_store.list_documents(status="indexed")
    expected = set()
    for document in documents:
        ids = metadata_store.document_chunk_ids(document["document_id"])
        if not ids or len(ids) != document["total_chunks"]:
            raise StorageError("SQLite chunk manifest is incomplete; restore or reindex the document.")
        expected.update((document["document_id"], chunk_id) for chunk_id in ids)
    chunks = qdrant_adapter.persisted_chunks()
    actual = {(chunk.metadata.document_id, chunk.chunk_id) for chunk in chunks}
    if actual != expected or len(chunks) != len(expected) or any(not c.text.strip() for c in chunks):
        raise StorageError(
            "SQLite manifests and Qdrant chunk payloads disagree. Legacy metadata is not "
            "recovered document content. Use matching storage paths, restore a complete "
            "backup, or re-upload originals into a separate empty knowledge base."
        )
    bm25_retriever.clear()
    bm25_retriever.index_chunks(chunks)
    return len(chunks)
