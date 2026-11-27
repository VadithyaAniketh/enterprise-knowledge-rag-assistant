"""Application configuration management using Pydantic Settings."""

import os
from pathlib import Path
from functools import lru_cache
from typing import Literal, Optional
from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"


def data_directory() -> Path:
    """Stable external data directory, independent of the checkout and working directory."""
    if os.environ.get("RAG_DATA_DIR"):
        return resolve_path(os.environ["RAG_DATA_DIR"])
    if os.name == "nt":
        if Path("D:/").is_dir():
            return Path("D:/EnterpriseKnowledgeRAGData")
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "EnterpriseKnowledgeRAG"
    return Path.home() / ".local" / "share" / "enterprise-knowledge-rag"


def resolve_path(value: str) -> Path:
    path = Path(os.path.expandvars(value)).expanduser()
    return (path if path.is_absolute() else PROJECT_ROOT / path).resolve()


class AppSettings(BaseSettings):
    """Application-level runtime configurations."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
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
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )

    mode: Literal["local", "server", "memory"] = Field(
        default="local", validation_alias="QDRANT_MODE",
    )
    local_path: str = Field(
        default_factory=lambda: str(data_directory() / "qdrant"),
        validation_alias="QDRANT_PATH",
    )

    def __init__(self, **values):
        # Preserve the public constructor while avoiding BaseSettings reading the
        # case-insensitive Windows PATH environment variable as a field value.
        if "path" in values:
            values["local_path"] = values.pop("path")
        super().__init__(**values)

    @property
    def path(self) -> str:
        return self.local_path

    @field_validator("local_path", mode="after")
    @classmethod
    def absolute_path(cls, value: str) -> str:
        return str(resolve_path(value))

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
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )

    local_db_path: str = Field(
        default_factory=lambda: str(data_directory() / "metadata.db"),
        validation_alias="LOCAL_METADATA_PATH",
    )
    db_path: str = Field(
        default_factory=lambda: str(data_directory() / "metadata.db"),
        validation_alias=AliasChoices("SQLITE_DB_PATH", "SQLITE_DATABASE_PATH", "sqlite_db_path"),
    )

    @field_validator("local_db_path", "db_path", mode="after")
    @classmethod
    def absolute_path(cls, value: str) -> str:
        return str(resolve_path(value))


class EmbeddingSettings(BaseSettings):
    """Embedding model configurations."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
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
    cache_folder: str = Field(
        default_factory=lambda: str(data_directory() / "models"),
        validation_alias="MODEL_CACHE_PATH",
    )

    @field_validator("cache_folder", mode="after")
    @classmethod
    def absolute_cache(cls, value: str) -> str:
        return str(resolve_path(value))


class RerankerSettings(BaseSettings):
    """Cross-encoder reranker model configurations."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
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
    cache_folder: str = Field(
        default_factory=lambda: str(data_directory() / "models"),
        validation_alias="MODEL_CACHE_PATH",
    )

    @field_validator("cache_folder", mode="after")
    @classmethod
    def absolute_cache(cls, value: str) -> str:
        return str(resolve_path(value))


class LLMSettings(BaseSettings):
    """Configurable LLM provider settings."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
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
        repr=False,
    )
    api_base: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("LLM_API_BASE", "llm_api_base"),
    )
    timeout_seconds: float = Field(default=60.0, gt=0, validation_alias="LLM_TIMEOUT_SECONDS")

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
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )

    pdf_ocr_enabled: bool = Field(default=True, validation_alias="PDF_OCR_ENABLED")
    pdf_ocr_dpi: int = Field(default=300, ge=100, le=400, validation_alias="PDF_OCR_DPI")
    pdf_ocr_language: str = Field(default="eng", validation_alias="PDF_OCR_LANGUAGE")
    pdf_ocr_timeout_seconds: float = Field(default=60, gt=0, le=300, validation_alias="PDF_OCR_TIMEOUT_SECONDS")
    tesseract_cmd: Optional[str] = Field(default=None, validation_alias="TESSERACT_CMD")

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
        env_file=ENV_FILE,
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
