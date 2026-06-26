"""Abstract base class every RAG strategy implements."""

from abc import ABC, abstractmethod
from typing import Any

from app.modules.vector_db.base import SearchResult


class RagStrategy(ABC):
    @abstractmethod
    def ingest(self, namespace: str, content: str, metadata: dict[str, Any]) -> int:
        """Chunk, embed, and store content. Returns number of new chunks stored."""
        raise NotImplementedError

    @abstractmethod
    def query(self, namespace: str, question: str, top_k: int) -> list[SearchResult]:
        """Retrieve the most relevant chunks for a question."""
        raise NotImplementedError
