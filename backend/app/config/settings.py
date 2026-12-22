"""Application settings loaded from environment variables.

Never hard-code secrets here. All defaults are safe for local development
without contacting any external paid service.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings shared by API and future workers."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Nexora API"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"

    default_timezone: str = "Asia/Kolkata"
    default_currency: str = "INR"
    # Single-workspace synthetic prototype defaults (replaced by auth session in long-term M2).
    demo_org_slug: str = "bluebird-stationers"
    demo_reference_date: str = "2026-10-31"

    # Comma-separated list of allowed browser origins for local development.
    cors_origins: str = "http://localhost:3000"

    # Restricted runtime role (non-superuser, NOBYPASSRLS).
    database_url: str = Field(
        default="postgresql+psycopg://nexora_app:change-me-local-app-password@localhost:5432/nexora"
    )
    # Owner role used only by Alembic migrations.
    migration_database_url: str = Field(
        default="postgresql+psycopg://nexora_owner:change-me-local-owner-password@localhost:5432/nexora"
    )

    # Feature flags & configurable LLM settings (safe zero-cost defaults; never hard-code keys).
    enable_ocr: bool = False
    llm_provider: str = "fake"
    llm_model: str = "llama3:latest"
    llm_base_url: str = "http://host.docker.internal:11434/v1"
    llm_api_key: str = ""
    llm_timeout_seconds: float = 60.0
    llm_max_retries: int = 2
    llm_temperature: float = 0.0
    embedding_provider: str = "fake"
    embedding_model: str = "qwen3-embedding:0.6b"
    embedding_dim: int = 1024
    embedding_base_url: str = "http://host.docker.internal:11434"
    documents_corpus_dir: str = "data/synthetic/documents/corpus"
    rag_top_k: int = 5
    rag_use_vector: bool = False
    rag_use_lexical: bool = False
    rag_use_structured_tools: bool = False
    rag_use_context_manager: bool = False
    rag_use_reranker: bool = False
    rag_use_verifier: bool = False
    rag_allow_abstain: bool = True
    rrf_k: int = 60

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins cleanly."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
