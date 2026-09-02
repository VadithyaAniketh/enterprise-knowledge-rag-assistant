"""Pytest test configuration and fixtures."""

import os
from typing import Generator
import pytest
from fastapi.testclient import TestClient
from src.api.app import create_app
from src.core.config import AppSettings, Settings, get_settings


@pytest.fixture(autouse=True)
def reset_env() -> Generator[None, None, None]:
    """Ensure clean environment before and after each test."""
    original_env = dict(os.environ)
    # Set safe test defaults
    os.environ["APP_ENV"] = "test"
    os.environ["APP_DEBUG"] = "false"
    get_settings.cache_clear()
    yield
    os.environ.clear()
    os.environ.update(original_env)
    get_settings.cache_clear()


@pytest.fixture
def test_settings() -> Settings:
    """Provide a test-configured Settings instance."""
    return Settings(
        app=AppSettings(
            env="test",
            debug=False,
            name="Test RAG Assistant",
            version="0.1.0",
        ),
        backend_api_url="http://testserver",
    )


@pytest.fixture
def client(test_settings: Settings) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient configured with test settings."""
    app = create_app(settings=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
