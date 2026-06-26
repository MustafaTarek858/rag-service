"""
Cohere embedder using the official SDK.

- Documents are embedded with input_type="search_document".
- Queries are embedded with input_type="search_query".
  (Cohere recommends this asymmetry for better retrieval quality.)
- Batches are capped at 96 texts per request (Cohere's API limit).
"""

import cohere

from app.core.config import settings
from app.modules.embedder.base import Embedder

# Cohere allows at most 96 texts per embed call.
_MAX_BATCH = 96


class CohereEmbedder(Embedder):
    def __init__(self) -> None:
        self.client = cohere.Client(api_key=settings.embedding_api_key)
        self.model = settings.embedding_model

    def _embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        response = self.client.embed(
            texts=texts,
            model=self.model,
            input_type=input_type,
            embedding_types=["float"],
        )
        # With embedding_types=["float"], vectors live under .embeddings.float
        return [list(v) for v in response.embeddings.float]

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], input_type="search_query")[0]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), _MAX_BATCH):
            batch = texts[start : start + _MAX_BATCH]
            vectors.extend(self._embed(batch, input_type="search_document"))
        return vectors
