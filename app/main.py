"""
FastAPI application entry point.

Startup (lifespan):
  1. Validate embedding dimensions match the DB column (pgvector) -- fail fast.
  2. Create the SINGLE shared RAG strategy and store it on app.state.
Routes:
  /health           -> no auth
  /ingest, /query   -> require x-api-key (enforced per-route)
"""

from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI

from app.core.config import settings
from app.strategies.factory import create_rag_strategy
from app.api import health, ingest, query


def _validate_embedding_dimensions() -> None:
    """For pgvector: ensure EMBEDDING_DIMENSIONS matches the DB column's vector size."""
    if settings.vector_db_provider.lower() != "pgvector":
        return
    with psycopg.connect(settings.vector_db_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT atttypmod
                FROM pg_attribute
                WHERE attrelid = 'rag_chunks'::regclass AND attname = 'embedding'
                """
            )
            row = cur.fetchone()
    if not row:
        raise RuntimeError("rag_chunks.embedding column not found - did init.sql run?")
    db_dims = row[0]
    if db_dims != settings.embedding_dimensions:
        raise RuntimeError(
            f"Embedding dimension mismatch: .env EMBEDDING_DIMENSIONS={settings.embedding_dimensions} "
            f"but DB column is vector({db_dims}). Fix .env or ALTER the column and re-ingest."
        )
    print(f"[startup] embedding dimensions OK: {db_dims}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    _validate_embedding_dimensions()
    app.state.rag = create_rag_strategy()
    print(
        f"[startup] strategy={settings.rag_strategy} "
        f"embedding={settings.embedding_provider} vector_db={settings.vector_db_provider}"
    )
    yield
    # (nothing to clean up explicitly; pools close on process exit)


app = FastAPI(title="RAG Service", version="1.0.0", lifespan=lifespan)

app.include_router(health.router)
app.include_router(ingest.router)
app.include_router(query.router)
