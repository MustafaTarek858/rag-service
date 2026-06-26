"""
Single source of truth for all configuration.

Every value comes from environment variables (loaded from the .env file).
Nothing else in the app should read os.environ directly — import `settings` instead.
If a required variable is missing, the app fails fast at startup with a clear error.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # tells pydantic to read from the .env file, ignore unknown extra keys
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # ---- Strategy ----
    rag_strategy: str = "advanced"          # naive | advanced

    # ---- Vector DB ----
    vector_db_provider: str = "pgvector"
    vector_db_url: str

    # ---- Embedding (required) ----
    embedding_provider: str = "cohere"
    embedding_api_key: str
    embedding_model: str = "embed-multilingual-v3.0"
    embedding_dimensions: int = 1024

    # ---- Reranker (advanced only) ----
    rerank_provider: str = "cohere"
    rerank_api_key: str = ""
    rerank_model: str = "rerank-multilingual-v3.0"

    # ---- Query rewriter (advanced only) ----
    rewriter_provider: str = "claude"
    rewriter_api_key: str = ""
    rewriter_model: str = "claude-haiku-4-5"

    # ---- Chunking ----
    chunk_size: int = 500                   # words per chunk
    chunk_overlap: int = 100                # advanced only

    # ---- Retrieval ----
    top_k: int = 5

    # ---- Service ----
    port: int = 3000
    service_api_key: str


# Created once and imported everywhere.
settings = Settings()  # type: ignore[call-arg]
