"""Application configuration management using Pydantic Settings."""

from functools import lru_cache
from typing import Literal, Optional
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Application-level runtime configurations."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )

    env: Literal["development", "staging", "production", "test"] = Field(
        default="development",
        validation_alias=AliasChoices("APP_ENV", "app_env"),
        description="Deployment environment name",
    )
    debug: bool = Field(
        default=True,
        validation_alias=AliasChoices("APP_DEBUG", "app_debug"),
        description="Debug mode flag",
    )
    host: str = Field(
        default="0.0.0.0",
        validation_alias=AliasChoices("APP_HOST", "app_host"),
        description="API bind host",
    )
    port: int = Field(
        default=8000,
        validation_alias=AliasChoices("APP_PORT", "app_port"),
        description="API bind port",
    )
    name: str = Field(
        default="Enterprise Knowledge RAG Assistant",
        validation_alias=AliasChoices("APP_NAME", "app_name"),
        description="Application name",
    )
    version: str = Field(
        default="0.1.0",
        validation_alias=AliasChoices("APP_VERSION", "app_version"),
        description="Application version",
    )
    log_level: str = Field(
        default="INFO",
        validation_alias=AliasChoices("LOG_LEVEL", "log_level"),
        description="Logging level",
    )


class QdrantSettings(BaseSettings):
    """Vector database connection and collection configurations."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )

    mode: Literal["local", "server", "memory"] = Field(
        default="local", validation_alias="QDRANT_MODE",
    )
    path: str = Field(
        default="D:/EnterpriseKnowledgeRAG/data/local/qdrant",
        validation_alias="QDRANT_PATH",
    )
    url: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("QDRANT_URL", "qdrant_url"),
    )
    host: str = Field(
        default="localhost",
        validation_alias=AliasChoices("QDRANT_HOST", "qdrant_host"),
    )
    port: int = Field(
        default=6333,
        validation_alias=AliasChoices("QDRANT_PORT", "qdrant_port"),
    )
    grpc_port: int = Field(
        default=6334,
        validation_alias=AliasChoices("QDRANT_GRPC_PORT", "qdrant_grpc_port"),
    )
    api_key: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("QDRANT_API_KEY", "qdrant_api_key"),
    )
    collection_name: str = Field(
        default="enterprise_knowledge",
        validation_alias=AliasChoices("QDRANT_COLLECTION_NAME", "QDRANT_COLLECTION", "qdrant_collection_name"),
    )
    prefer_grpc: bool = Field(
        default=False,
        validation_alias=AliasChoices("QDRANT_PREFER_GRPC", "qdrant_prefer_grpc"),
    )
    https: bool = Field(
        default=False,
        validation_alias=AliasChoices("QDRANT_HTTPS", "qdrant_https"),
    )


class SQLiteSettings(BaseSettings):
    """Application relational metadata storage settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )

    local_db_path: str = Field(
        default="D:/EnterpriseKnowledgeRAG/data/local/metadata.db",
        validation_alias="LOCAL_METADATA_PATH",
    )
    db_path: str = Field(
        default="D:/EnterpriseKnowledgeRAG/data/local/metadata.db",
        validation_alias=AliasChoices("SQLITE_DB_PATH", "SQLITE_DATABASE_PATH", "sqlite_db_path"),
    )


class EmbeddingSettings(BaseSettings):
    """Embedding model configurations."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )

    provider: str = Field(
        default="huggingface",
        validation_alias=AliasChoices("EMBEDDING_PROVIDER", "embedding_provider"),
    )
    model_name: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2",
        validation_alias=AliasChoices("EMBEDDING_MODEL_NAME", "EMBEDDING_MODEL", "embedding_model_name"),
    )
    device: str = Field(
        default="cpu",
        validation_alias=AliasChoices("EMBEDDING_DEVICE", "embedding_device"),
    )
    dimension: int = Field(
        default=384,
        validation_alias=AliasChoices("EMBEDDING_DIMENSION", "embedding_dimension"),
    )


class RerankerSettings(BaseSettings):
    """Cross-encoder reranker model configurations."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )

    provider: str = Field(
        default="huggingface",
        validation_alias=AliasChoices("RERANKER_PROVIDER", "reranker_provider"),
    )
    model_name: str = Field(
        default="cross-encoder/ms-marco-MiniLM-L-6-v2",
        validation_alias=AliasChoices("RERANKER_MODEL_NAME", "RERANKER_MODEL", "reranker_model_name"),
    )
    device: str = Field(
        default="cpu",
        validation_alias=AliasChoices("RERANKER_DEVICE", "reranker_device"),
    )


class LLMSettings(BaseSettings):
    """Configurable LLM provider settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )

    provider: str = Field(
        default="openai",
        validation_alias=AliasChoices("LLM_PROVIDER", "llm_provider"),
    )
    model: str = Field(
        default="gpt-4o-mini",
        validation_alias=AliasChoices("LLM_MODEL", "llm_model"),
    )
    api_key: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("LLM_API_KEY", "llm_api_key"),
    )
    api_base: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("LLM_API_BASE", "llm_api_base"),
    )
    temperature: float = Field(
        default=0.0,
        validation_alias=AliasChoices("LLM_TEMPERATURE", "llm_temperature"),
    )
    max_tokens: int = Field(
        default=1024,
        validation_alias=AliasChoices("LLM_MAX_TOKENS", "llm_max_tokens"),
    )


class IngestionSettings(BaseSettings):
    """Document processing and chunking configurations."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )

    chunk_size: int = Field(
        default=512,
        validation_alias=AliasChoices("CHUNK_SIZE", "chunk_size"),
    )
    chunk_overlap: int = Field(
        default=64,
        validation_alias=AliasChoices("CHUNK_OVERLAP", "chunk_overlap"),
    )
    max_upload_size_mb: int = Field(
        default=25,
        validation_alias=AliasChoices("MAX_UPLOAD_SIZE_MB", "max_upload_size_mb"),
    )


class Settings(BaseSettings):
    """Unified Settings aggregating all sub-configurations."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )

    app: AppSettings = Field(default_factory=AppSettings)
    qdrant: QdrantSettings = Field(default_factory=QdrantSettings)
    sqlite: SQLiteSettings = Field(default_factory=SQLiteSettings)
    embedding: EmbeddingSettings = Field(default_factory=EmbeddingSettings)
    reranker: RerankerSettings = Field(default_factory=RerankerSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    ingestion: IngestionSettings = Field(default_factory=IngestionSettings)
    backend_api_url: str = Field(
        default="http://localhost:8000",
        validation_alias=AliasChoices("BACKEND_API_URL", "backend_api_url"),
    )


@lru_cache()
def get_settings() -> Settings:
    """Return cached singleton instance of application settings."""
    return Settings()
