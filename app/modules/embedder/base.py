"""Abstract base class that every embedder must implement."""

from abc import ABC, abstractmethod


class Embedder(ABC):
    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        """Embed a single search query."""
        raise NotImplementedError

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed many documents/chunks (batched)."""
        raise NotImplementedError
