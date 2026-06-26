"""
Naive strategy: the simplest working RAG.

ingest: fixed-size chunks -> embed -> store
query:  embed question -> vector search -> return chunks
"""

from typing import Any

from app.modules.chunker.simple import SimpleChunker
from app.modules.embedder.factory import create_embedder
from app.modules.vector_db.factory import create_vector_db
from app.modules.vector_db.base import ChunkItem, SearchResult
from app.strategies.base import RagStrategy


class NaiveRagStrategy(RagStrategy):
    def __init__(self) -> None:
        self.chunker = SimpleChunker()
        self.embedder = create_embedder()
        self.vector_db = create_vector_db()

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
        question_vector = self.embedder.embed_query(question)
        return self.vector_db.search(namespace, question_vector, top_k)
