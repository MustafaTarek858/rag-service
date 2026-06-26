"""
Advanced chunker: overlapping (sliding-window) chunks.

Overlap means consecutive chunks share some words, so an answer that sits on a
chunk boundary doesn't get cut in half and lost during retrieval.
"""

from app.core.config import settings
from app.modules.chunker.base import Chunker


class SlidingWindowChunker(Chunker):
    def __init__(self) -> None:
        self.size = settings.chunk_size
        self.overlap = settings.chunk_overlap

    def chunk(self, text: str) -> list[str]:
        words = text.split()
        if not words:
            return []

        # how far the window moves each step; guard against bad config (step <= 0)
        step = max(self.size - self.overlap, 1)

        chunks: list[str] = []
        for i in range(0, len(words), step):
            chunk = " ".join(words[i : i + self.size])
            if chunk.strip():
                chunks.append(chunk)
            if i + self.size >= len(words):
                break  # last window already reached the end
        return chunks
