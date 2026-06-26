"""Builds the embedder chosen in config (EMBEDDING_PROVIDER)."""

from app.core.config import settings
from app.modules.embedder.base import Embedder
from app.modules.embedder.cohere_embedder import CohereEmbedder


def create_embedder() -> Embedder:
    provider = settings.embedding_provider.lower()
    if provider == "cohere":
        return CohereEmbedder()
    # future: openai, etc.
    raise ValueError(f"Unknown EMBEDDING_PROVIDER: {settings.embedding_provider!r}")
