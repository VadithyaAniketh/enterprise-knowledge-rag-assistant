"""Integration tests for FastAPI health endpoints and error handling."""

from fastapi.testclient import TestClient
from src.core.config import Settings
from src.core.exceptions import NotFoundError, ValidationError


def test_health_endpoint(client: TestClient, test_settings: Settings) -> None:
    """Verify /health returns 200 and expected fields."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["app"] == test_settings.app.name
    assert data["version"] == test_settings.app.version
    assert data["environment"] == test_settings.app.env
    assert "timestamp" in data


def test_v1_health_endpoint(client: TestClient, test_settings: Settings) -> None:
    """Verify /api/v1/health returns 200 and expected fields."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["app"] == test_settings.app.name
    assert data["version"] == test_settings.app.version
    assert data["environment"] == test_settings.app.env
    assert "timestamp" in data


def test_custom_exception_handling(client: TestClient) -> None:
    """Verify custom AppError exceptions are formatted by the global handler."""
    app = client.app

    @app.get("/test-not-found")
    async def trigger_not_found():
        raise NotFoundError("Test document not found", details={"id": "doc-123"})

    @app.get("/test-validation-error")
    async def trigger_validation():
        raise ValidationError("Invalid query", details={"reason": "empty string"})

    res_nf = client.get("/test-not-found")
    assert res_nf.status_code == 404
    body_nf = res_nf.json()
    assert body_nf["error"]["type"] == "NotFoundError"
    assert body_nf["error"]["message"] == "Test document not found"
    assert body_nf["error"]["details"] == {"id": "doc-123"}

    res_val = client.get("/test-validation-error")
    assert res_val.status_code == 422
    body_val = res_val.json()
    assert body_val["error"]["type"] == "ValidationError"
    assert body_val["error"]["message"] == "Invalid query"
