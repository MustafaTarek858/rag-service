# RAG Service — Final Blueprint (Python Edition)
> Reusable, configurable, strategy-based RAG microservice
> Built with **Python + FastAPI** — integrates with any project over HTTP/JSON
> Status: **FOR APPROVAL — no code is written yet**

---

## 1. What this service does

A standalone HTTP microservice that any project can call to:
1. **Ingest** text → chunk → embed → store in a vector DB
2. **Query** with a question → retrieve the most relevant chunks → return them as context

The **caller** (Dorosna, clinic, any project) takes that returned context and builds
its *own* LLM prompt to write the final answer. **This service never writes answers.**
It only finds and returns relevant text.

```
Caller sends question ──► RAG SERVICE ──► returns relevant chunks ──► Caller's LLM writes the answer
```

---

## 2. The decisions we locked in

| Area              | Choice                                                        |
|-------------------|--------------------------------------------------------------|
| Language          | **Python 3.11+**                                              |
| Web framework     | **FastAPI** (+ Uvicorn server)                                |
| Vector DB         | **pgvector** (PostgreSQL)                                     |
| Embedder          | **Cohere** `embed-multilingual-v3.0` (1024 dims) — configurable |
| Reranker          | **Cohere** `rerank-multilingual-v3.0` — reuses the embed key  |
| Query rewriter    | **Claude** `claude-haiku-4-5` (LLM) — configurable           |
| Strategy default  | `advanced` (naive also available via env)                    |
| AI hosting        | **Outsourced APIs** (no local models)                        |
| Validation        | **Pydantic** (built into FastAPI)                            |

Everything (providers, models, keys, sizes) lives in `.env`. Switching any provider
or model is an env change, not a code change.

---

## 3. Folder structure

```
rag-service/
├── app/
│   ├── api/
│   │   ├── ingest.py            # POST /ingest
│   │   ├── query.py             # POST /query
│   │   └── health.py            # GET  /health  (NO auth — fixes bug #1)
│   │
│   ├── strategies/
│   │   ├── base.py              # IRagStrategy (abstract base class)
│   │   ├── factory.py           # reads RAG_STRATEGY from config
│   │   ├── naive.py             # NaiveRagStrategy
│   │   └── advanced.py          # AdvancedRagStrategy
│   │
│   ├── modules/
│   │   ├── chunker/
│   │   │   ├── base.py
│   │   │   ├── simple.py            # fixed-size chunks (naive)
│   │   │   └── sliding_window.py    # overlapping chunks (advanced)
│   │   ├── embedder/
│   │   │   ├── base.py
│   │   │   ├── factory.py
│   │   │   └── cohere_embedder.py
│   │   ├── vector_db/
│   │   │   ├── base.py
│   │   │   ├── factory.py
│   │   │   └── pgvector_db.py
│   │   └── retrieval/
│   │       ├── rewriter.py          # Claude query rewriter
│   │       └── reranker.py          # Cohere reranker
│   │
│   ├── core/
│   │   ├── config.py            # single source of truth (Pydantic Settings)
│   │   ├── auth.py              # x-api-key dependency
│   │   └── schemas.py          # Pydantic request/response models
│   │
│   └── main.py                  # FastAPI app entry point
│
├── sql/
│   └── init.sql                 # creates rag_chunks table + indexes
│
├── .env.example                 # template, no real values
├── .env                         # real values (gitignored)
├── requirements.txt             # Python dependencies
├── Dockerfile
└── docker-compose.yml           # rag-service + postgres(pgvector)
```

---

## 4. `.env.example`  (you only fill in keys + pick models)

```bash
# ───────────── RAG STRATEGY ─────────────
# options: naive | advanced
RAG_STRATEGY=advanced

# ───────────── VECTOR DATABASE ─────────────
VECTOR_DB_PROVIDER=pgvector
VECTOR_DB_URL=postgresql://raguser:ragpassword@localhost:5433/rag_db

# ───────────── EMBEDDING (required) ─────────────
EMBEDDING_PROVIDER=cohere
EMBEDDING_API_KEY=your-cohere-key
EMBEDDING_MODEL=embed-multilingual-v3.0
EMBEDDING_DIMENSIONS=1024          # MUST match the DB column + the model

# ───────────── RERANKER (advanced only) ─────────────
RERANK_PROVIDER=cohere
RERANK_API_KEY=your-cohere-key     # can be the same Cohere key
RERANK_MODEL=rerank-multilingual-v3.0

# ───────────── QUERY REWRITER (advanced only) ─────────────
REWRITER_PROVIDER=claude
REWRITER_API_KEY=your-anthropic-key
REWRITER_MODEL=claude-haiku-4-5

# ───────────── CHUNKING ─────────────
CHUNK_SIZE=500                     # words per chunk
CHUNK_OVERLAP=100                  # advanced only

# ───────────── RETRIEVAL ─────────────
TOP_K=5

# ───────────── SERVICE ─────────────
PORT=3000
SERVICE_API_KEY=your-service-secret-key   # callers must send this as x-api-key
```

---

## 5. Public API (what callers use)

### `POST /ingest`
Headers: `x-api-key: <SERVICE_API_KEY>`
```json
{ "namespace": "dorosna-course-12", "content": "raw text...", "metadata": { "courseId": 12 } }
```
→ `{ "success": true, "namespace": "dorosna-course-12", "chunks": 14 }`

> Note: `content` is **plain text**. PDF→text extraction happens on the caller's side.

### `POST /query`
Headers: `x-api-key: <SERVICE_API_KEY>`
```json
{ "namespace": "dorosna-course-12", "question": "اشرح التفاضل والتكامل", "top_k": 5 }
```
→
```json
{
  "context": "chunk1 text\n\n---\n\nchunk2 text",
  "sources": [
    { "text": "chunk1 text", "score": 0.94, "metadata": { "courseId": 12 } }
  ]
}
```

### `GET /health`  (no auth)
→ `{ "status": "ok", "strategy": "advanced" }`

---

## 6. How a query flows (advanced strategy)

```
question
   │
   ├─1─► QueryRewriter (Claude)      cleans/clarifies the question
   │
   ├─2─► Embedder (Cohere)           turns rewritten question into a vector
   │
   ├─3─► pgvector search             fetch TOP_K * 2 candidate chunks
   │
   ├─4─► Reranker (Cohere)           re-score candidates, keep best TOP_K
   │
   └─► return { context, sources }
```

Naive strategy = steps 2, 3 only (no rewrite, no rerank).

---

## 7. Database (pgvector)

```sql
-- sql/init.sql  (runs once)
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE rag_chunks (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  namespace   TEXT NOT NULL,
  content     TEXT NOT NULL,
  embedding   vector(1024),          -- MUST equal EMBEDDING_DIMENSIONS
  metadata    JSONB DEFAULT '{}',
  created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- HNSW index: better recall, no training step (fixes bug #8 vs ivfflat-on-empty)
CREATE INDEX ON rag_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX ON rag_chunks (namespace);
```

⚠️ **Dimension rule:** if you ever change the embedding *model*, you must
(a) change `EMBEDDING_DIMENSIONS`, (b) `ALTER` the column, (c) re-ingest everything.
The service will refuse to start on a mismatch and tell you exactly what to fix.

---

## 8. The 9 review bugs — and how this blueprint fixes them

| # | Original bug                                   | Fix in this blueprint                                  |
|---|------------------------------------------------|--------------------------------------------------------|
| 1 | `/health` required auth → 401                   | `/health` registered with **no** auth dependency       |
| 2 | Two strategy instances → double DB pools        | **One** strategy created at startup, shared (DI)        |
| 3 | "upsert" only inserted → duplicates on re-ingest| Real upsert: delete namespace's rows, then insert       |
| 4 | `GROQ_API_KEY` undeclared / missing             | All provider keys in `config.py` + `.env.example`       |
| 5 | Embedding dimension hardcoded                    | `EMBEDDING_DIMENSIONS` env + startup validation         |
| 6 | No error checks on API calls                     | Every API response checked, clear errors raised         |
| 7 | Cohere 96-text batch limit ignored               | Embedding done in batches of ≤96                        |
| 8 | ivfflat index on empty table                     | **HNSW** index instead                                  |
| 9 | Modules read env directly                         | Everything reads from `config.py` only                  |

---

## 9. Client SDK (drop into any project)

A tiny `rag_client.py` (and/or `rag-client.ts` for Node callers) with two methods:
`ingest(namespace, content, metadata)` and `query(namespace, question, top_k)`.
Sends `x-api-key`, handles errors. Shipped to every project that integrates.

---

## 10. Build order (Phase plan)

```
PHASE 1 — Core (get it working end-to-end)
  config → simple chunker → cohere embedder → pgvector → naive strategy
  → /ingest + /query + /health → auth → docker-compose(postgres) → client SDK

PHASE 2 — Advanced strategy
  sliding-window chunker → Claude rewriter → Cohere reranker → advanced strategy

PHASE 3 — Extras (when needed)
  OpenAI embedder · Qdrant · DELETE /namespace · rate limiting · logging
```

---

## 11. What you'll need before we build

1. **Python 3.11+** installed
2. **Docker Desktop** (for the Postgres+pgvector container)
3. **API keys:** one **Cohere** key (embeddings + rerank) and one **Anthropic/Claude** key (rewriter)
4. A **`SERVICE_API_KEY`** you invent (any random secret string)

---

## ✅ Approval checklist

If you're happy with all of the above, we proceed to **Step 2: environment setup**.
Tell me:
- [ ] Blueprint approved as-is, **or**
- [ ] Changes you want first
```