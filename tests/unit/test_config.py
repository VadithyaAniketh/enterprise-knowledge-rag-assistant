"""Unit tests for configuration loading and validation."""

import os
from src.core.config import Settings, get_settings


def test_default_settings() -> None:
    """Verify default settings are loaded with valid structure."""
    settings = Settings()
    assert settings.app.name == "Enterprise Knowledge RAG Assistant"
    assert settings.app.version == "0.1.0"
    assert settings.qdrant.collection_name == "enterprise_knowledge"
    assert settings.qdrant.port == 6333
    assert settings.embedding.dimension == 384
    assert settings.llm.provider in ("openai", "ollama", "gemini", "groq")
    assert settings.llm.temperature == 0.0
    assert settings.ingestion.chunk_size == 512
    assert settings.ingestion.chunk_overlap == 64


def test_env_override_settings() -> None:
    """Verify environment variables properly override defaults."""
    os.environ["APP_NAME"] = "Custom RAG Engine"
    os.environ["APP_PORT"] = "9000"
    os.environ["QDRANT_COLLECTION_NAME"] = "custom_collection"
    os.environ["LLM_PROVIDER"] = "anthropic"
    os.environ["LLM_MODEL"] = "claude-3-5-sonnet"
    os.environ["CHUNK_SIZE"] = "1024"

    get_settings.cache_clear()
    settings = get_settings()

    assert settings.app.name == "Custom RAG Engine"
    assert settings.app.port == 9000
    assert settings.qdrant.collection_name == "custom_collection"
    assert settings.llm.provider == "anthropic"
    assert settings.llm.model == "claude-3-5-sonnet"
    assert settings.ingestion.chunk_size == 1024


def test_get_settings_singleton() -> None:
    """Verify get_settings returns a cached instance."""
    settings_1 = get_settings()
    settings_2 = get_settings()
    assert settings_1 is settings_2
