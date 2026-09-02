"""Unit tests for FastAPI status and operational metrics endpoint."""

import pytest
from fastapi.testclient import TestClient

from src.api.app import app
from src.api.dependencies import get_qdrant_adapter, get_sqlite_store
from src.core.config import QdrantSettings, SQLiteSettings
from src.storage.qdrant_adapter import QdrantAdapter
from src.storage.sqlite_metadata import SQLiteMetadataStore


@pytest.fixture
def client_with_status_storage(tmp_path):
    """Provide TestClient with initialized SQLite and Qdrant instances."""
    db_file = tmp_path / "test_status_metadata.db"
    sqlite_store = SQLiteMetadataStore(settings=SQLiteSettings(db_path=str(db_file)))
    qdrant_adapter = QdrantAdapter(
        settings=QdrantSettings(host=":memory:", collection_name="test_status_collection"),
        in_memory=True,
    )

    app.dependency_overrides[get_sqlite_store] = lambda: sqlite_store
    app.dependency_overrides[get_qdrant_adapter] = lambda: qdrant_adapter

    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


def test_status_endpoint_metrics(client_with_status_storage: TestClient) -> None:
    """Verify /api/v1/status reports operational status, version, and document counts."""
    response = client_with_status_storage.get("/api/v1/status")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] in ("healthy", "degraded")
    assert "api_version" in data
    assert data["total_documents_indexed"] == 0
    assert data["total_chunks_indexed"] == 0
    assert "embedding_model" in data
    assert "llm_model" in data
