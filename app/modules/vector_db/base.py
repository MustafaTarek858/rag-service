"""Abstract base class that every vector DB implementation must follow."""

from abc import ABC, abstractmethod
from typing import Any
from dataclasses import dataclass, field


@dataclass
class ChunkItem:
    """A chunk ready to be stored: its text, its vector, and optional metadata."""
    text: str
    vector: list[float]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class SearchResult:
    """A chunk returned from a similarity search, with its relevance score."""
    text: str
    score: float
    metadata: dict[str, Any] = field(default_factory=dict)


class VectorDb(ABC):
    @abstractmethod
    def upsert(self, namespace: str, items: list[ChunkItem]) -> int:
        """Store chunks. Returns how many NEW rows were inserted (duplicates skipped)."""
        raise NotImplementedError

    @abstractmethod
    def search(self, namespace: str, vector: list[float], top_k: int) -> list[SearchResult]:
        """Return the top_k most similar chunks in the namespace."""
        raise NotImplementedError

    @abstractmethod
    def delete(self, namespace: str) -> None:
        """Delete all chunks in a namespace."""
        raise NotImplementedError
