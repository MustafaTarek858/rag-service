-- Runs automatically the first time the Postgres container is created.
-- Creates the pgvector extension, the chunks table, and search indexes.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS rag_chunks (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    namespace     TEXT NOT NULL,
    content       TEXT NOT NULL,
    content_hash  TEXT NOT NULL,        -- sha256 of content, for dedup on re-ingest
    embedding     vector(1024),         -- MUST match EMBEDDING_DIMENSIONS in .env
    metadata      JSONB DEFAULT '{}',
    created_at    TIMESTAMPTZ DEFAULT NOW()
);

-- Same chunk (same namespace + content) is never stored twice.
CREATE UNIQUE INDEX IF NOT EXISTS rag_chunks_ns_hash_uniq
    ON rag_chunks (namespace, content_hash);

-- HNSW index for fast, high-recall similarity search (cosine distance).
CREATE INDEX IF NOT EXISTS rag_chunks_embedding_idx
    ON rag_chunks USING hnsw (embedding vector_cosine_ops);

-- Index for filtering by namespace.
CREATE INDEX IF NOT EXISTS rag_chunks_namespace_idx
    ON rag_chunks (namespace);
