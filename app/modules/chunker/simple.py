"""Naive chunker: fixed-size, non-overlapping chunks (by word count)."""

from app.core.config import settings
from app.modules.chunker.base import Chunker


class SimpleChunker(Chunker):
    def __init__(self) -> None:
        self.size = settings.chunk_size

    def chunk(self, text: str) -> list[str]:
        words = text.split()
        chunks = [
            " ".join(words[i : i + self.size])
            for i in range(0, len(words), self.size)
        ]
        return [c for c in chunks if c.strip()]
