"""Abstract base class that every chunker must implement."""

from abc import ABC, abstractmethod


class Chunker(ABC):
    @abstractmethod
    def chunk(self, text: str) -> list[str]:
        """Split text into a list of chunk strings."""
        raise NotImplementedError
