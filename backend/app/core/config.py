"""Core configuration module using pydantic-settings."""

from pydantic import model_validator
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # ── LLM Configuration ──
    llm_provider: str = "mock"  # "groq", "openai", or "mock"
    groq_api_key: Optional[str] = None
    groq_model: str = "llama-3.3-70b-versatile"
    openai_api_key: Optional[str] = None
    model_name: str = "gpt-4o-mini"

    # v0.4 Dual Model Config — inherit from llm_provider / groq_model unless
    # explicitly overridden via FROZEN_MODEL_PROVIDER / CURRENT_MODEL_PROVIDER env vars.
    frozen_model_provider: Optional[str] = None
    frozen_model_name: Optional[str] = None
    current_model_provider: Optional[str] = None
    current_model_name: Optional[str] = None
    
    # v0.4 Search Limits
    max_search_iterations: int = 3
    max_queries: int = 5
    max_sources: int = 15
    search_timeout: int = 30
    
    # v0.4 Scoring Thresholds
    min_evidence_score: float = 0.5
    min_coverage: float = 0.7
    min_corroboration: float = 0.6
    min_temporal_confidence: float = 0.6

    # ── Evidence Retrieval ──
    evidence_provider: str = "mock"  # "serpapi" or "mock"
    serpapi_api_key: Optional[str] = None
    # Legacy alias
    serpapi_key: Optional[str] = None
    serpapi_api_key_fallback: Optional[str] = None
    serpapi_fallback_key: Optional[str] = None

    # ── Qdrant ──
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: Optional[str] = None
    qdrant_collection: str = "temporal_knowledge"

    # ── Neo4j ──
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = "neo4j"
    neo4j_password: Optional[str] = None
    neo4j_database: str = "neo4j"

    # ── PostgreSQL ──
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "temporal_drift"
    postgres_user: str = "postgres"
    postgres_password: Optional[str] = None

    # ── Embeddings ──
    embedding_provider: str = "sentence_transformers"  # "sentence_transformers" or "mock"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_api_key: Optional[str] = None

    # ── Application ──
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    @model_validator(mode="after")
    def _derive_dual_model_config(self) -> "Settings":
        """Inherit frozen/current model config from top-level llm_provider & groq_model
        when they are not explicitly set via environment variables."""
        if self.frozen_model_provider is None:
            self.frozen_model_provider = self.llm_provider
        if self.current_model_provider is None:
            self.current_model_provider = self.llm_provider

        # Derive model names based on provider
        if self.frozen_model_name is None:
            if self.frozen_model_provider == "groq":
                self.frozen_model_name = self.groq_model
            elif self.frozen_model_provider == "openai":
                self.frozen_model_name = self.model_name
            else:
                self.frozen_model_name = "mock-llm-v1"

        if self.current_model_name is None:
            if self.current_model_provider == "groq":
                self.current_model_name = self.groq_model
            elif self.current_model_provider == "openai":
                self.current_model_name = self.model_name
            else:
                self.current_model_name = "mock-llm-v1"
        return self

    @property
    def effective_serpapi_key(self) -> Optional[str]:
        """Return whichever primary SerpAPI key is set."""
        return self.serpapi_api_key or self.serpapi_key

    @property
    def effective_serpapi_fallback_key(self) -> Optional[str]:
        """Return whichever fallback SerpAPI key is set."""
        return self.serpapi_api_key_fallback or self.serpapi_fallback_key

    @property
    def postgres_dsn(self) -> str:
        """Build PostgreSQL connection string."""
        pwd = self.postgres_password or ""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{pwd}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
        "protected_namespaces": ("settings_",),
    }


# Singleton
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get cached settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reset_settings() -> None:
    """Reset settings singleton (for testing)."""
    global _settings
    _settings = None
