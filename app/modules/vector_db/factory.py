"""Builds the vector DB chosen in config (VECTOR_DB_PROVIDER)."""

from app.core.config import settings
from app.modules.vector_db.base import VectorDb
from app.modules.vector_db.pgvector_db import PgVectorDb


def create_vector_db() -> VectorDb:
    provider = settings.vector_db_provider.lower()
    if provider == "pgvector":
        return PgVectorDb()
    # future: qdrant, etc.
    raise ValueError(f"Unknown VECTOR_DB_PROVIDER: {settings.vector_db_provider!r}")
