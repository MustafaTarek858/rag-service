"""
Advanced strategy: better retrieval quality.

ingest: sliding-window (overlapping) chunks -> embed -> store
query:  rewrite question -> embed -> fetch (top_k * 2) candidates -> rerank -> keep top_k
"""

from typing import Any

from app.core.config import settings
from app.modules.chunker.sliding_window import SlidingWindowChunker
from app.modules.embedder.factory import create_embedder
from app.modules.vector_db.factory import create_vector_db
from app.modules.vector_db.base import ChunkItem, SearchResult
from app.modules.retrieval.rewriter import create_rewriter
from app.modules.retrieval.reranker import Reranker
from app.strategies.base import RagStrategy


class AdvancedRagStrategy(RagStrategy):
    def __init__(self) -> None:
        self.chunker = SlidingWindowChunker()
        self.embedder = create_embedder()
        self.vector_db = create_vector_db()
        self.rewriter = create_rewriter()
        self.reranker = Reranker()

    def ingest(self, namespace: str, content: str, metadata: dict[str, Any]) -> int:
        chunks = self.chunker.chunk(content)
        if not chunks:
            return 0
        vectors = self.embedder.embed_documents(chunks)
        items = [
            ChunkItem(text=text, vector=vector, metadata=metadata)
            for text, vector in zip(chunks, vectors)
        ]
        return self.vector_db.upsert(namespace, items)

    def query(self, namespace: str, question: str, top_k: int) -> list[SearchResult]:
        # 1. rewrite the question into a cleaner search query
        clean_question = self.rewriter.rewrite(question)

        # 2. embed the rewritten query
        question_vector = self.embedder.embed_query(clean_question)

        # 3. fetch more candidates than needed so the reranker has room to choose
        candidates = self.vector_db.search(namespace, question_vector, top_k * 2)

        # 4. rerank against the ORIGINAL question, keep the best top_k
        return self.reranker.rerank(question, candidates, top_k)
