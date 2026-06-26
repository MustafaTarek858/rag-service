"""
PostgreSQL + pgvector implementation.

Key behaviours:
- Uses a connection pool (efficient: reuses connections instead of reopening).
- upsert() inserts all chunks in ONE transaction (fast + all-or-nothing).
- Re-ingesting identical content is skipped via a (namespace, content_hash) unique
  index + ON CONFLICT DO NOTHING -- so the same PDF twice never duplicates chunks.
- search() uses cosine distance (<=>); score = 1 - distance (higher = more similar).

Vectors are passed as pgvector text literals ("[0.1,0.2,...]") and cast with ::vector,
which works for both INSERT and the <=> operator without relying on type inference.
"""

import hashlib

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from app.core.config import settings
from app.modules.vector_db.base import VectorDb, ChunkItem, SearchResult


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _vec(vector: list[float]) -> str:
    """Format a Python list as a pgvector text literal, e.g. [0.1,0.2,0.3]."""
    return "[" + ",".join(repr(float(x)) for x in vector) + "]"


class PgVectorDb(VectorDb):
    def __init__(self) -> None:
        self.pool = ConnectionPool(
            conninfo=settings.vector_db_url,
            min_size=1,
            max_size=10,
            open=True,
        )

    def upsert(self, namespace: str, items: list[ChunkItem]) -> int:
        if not items:
            return 0

        rows = [
            (namespace, item.text, _hash(item.text), _vec(item.vector), Jsonb(item.metadata))
            for item in items
        ]

        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                before = self._count(cur, namespace)
                cur.executemany(
                    """
                    INSERT INTO rag_chunks (namespace, content, content_hash, embedding, metadata)
                    VALUES (%s, %s, %s, %s::vector, %s)
                    ON CONFLICT (namespace, content_hash) DO NOTHING
                    """,
                    rows,
                )
                after = self._count(cur, namespace)
        return after - before

    def search(self, namespace: str, vector: list[float], top_k: int) -> list[SearchResult]:
        vec = _vec(vector)
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT content, metadata, 1 - (embedding <=> %s::vector) AS score
                    FROM rag_chunks
                    WHERE namespace = %s
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s
                    """,
                    (vec, namespace, vec, top_k),
                )
                results = cur.fetchall()

        return [
            SearchResult(text=row[0], metadata=row[1] or {}, score=float(row[2]))
            for row in results
        ]

    def delete(self, namespace: str) -> None:
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM rag_chunks WHERE namespace = %s", (namespace,))

    @staticmethod
    def _count(cur, namespace: str) -> int:
        cur.execute("SELECT COUNT(*) FROM rag_chunks WHERE namespace = %s", (namespace,))
        return cur.fetchone()[0]
