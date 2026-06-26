# Project Overview (Interview Guide)

A walkthrough of **what this project is, why it's built this way, and how a request
flows through it** — written so you can confidently explain it in an interview.

---

## 1. Elevator pitch (30 seconds)

> "I built a reusable RAG microservice. It's a standalone HTTP service that any
> application can call to ingest documents and retrieve the most relevant passages
> for a question. It's strategy-based and fully configurable — you can swap the
> embedding model, the reranker, the query rewriter, the vector database, or the
> whole RAG strategy just by editing environment variables, with no code changes.
> The service only does *retrieval*; the calling app uses the returned context to
> generate the final answer with its own LLM. That clean separation lets one RAG
> service power many products."

---

## 2. The problem it solves

LLMs don't know your private/company data, and you can't paste whole documents into
a prompt (too large, too expensive, and the model gets lost). **RAG** solves this:
store your documents as searchable vectors, fetch only the few most relevant pieces
for each question, and feed *those* to the LLM.

Instead of rebuilding this for every product (a course platform, a clinic system,
etc.), I built it **once** as a shared service with a stable HTTP contract.

---

## 3. Key design decisions (and the "why")

| Decision | Why |
|----------|-----|
| **Microservice with HTTP/JSON boundary** | Any language/app can use it; one RAG service serves many products; the language of the service is decoupled from the callers. |
| **Service returns context, not answers** | Keeps the service generic. Each product builds its own prompt and uses its own LLM. The RAG service never touches the product's database, and products never touch the vector DB. |
| **Strategy pattern (`naive` / `advanced`)** | Different products/use-cases need different quality-vs-cost trade-offs. New strategies can be added without touching routes or config. |
| **Factory pattern for every provider** | Embedder, reranker, rewriter, and vector DB are chosen at runtime from env vars — true plug-and-play. |
| **Single config source (`config.py`)** | Nothing reads `os.environ` directly. Misconfiguration fails fast at startup with a clear message. |
| **pgvector (Postgres) for vectors** | One familiar database, simple ops, great up to millions of vectors. Swappable later (e.g. Qdrant) behind the interface. |
| **Outsourced AI via APIs** | No GPU/infra to manage; best-in-class multilingual quality (important for Arabic). Each piece is swappable. |
| **Content-hash de-duplication** | Re-ingesting the same document doesn't create duplicate chunks. |
| **Startup dimension validation** | The embedding vector size must match the DB column; the app refuses to start on a mismatch instead of failing mid-request. |
| **Graceful fallbacks** | If the rewriter or reranker API fails, the query still succeeds using sensible defaults. |

---

## 4. Architecture (layers)

```
            HTTP request (x-api-key)
                     │
            ┌────────▼─────────┐
            │   API layer       │  FastAPI routes: /health /ingest /query
            │  (auth + schemas) │  validates input, enforces the API key
            └────────┬─────────┘
                     │ calls the single shared strategy
            ┌────────▼─────────┐
            │  Strategy layer   │  Naive or Advanced (chosen by RAG_STRATEGY)
            └────────┬─────────┘
                     │ orchestrates modules
   ┌─────────┬───────┼─────────┬──────────┐
   ▼         ▼       ▼         ▼          ▼
 Chunker  Rewriter  Embedder  VectorDB  Reranker
 (split)  (clarify) (vectors) (store/    (re-score)
                              search)
```

Each module is an **interface + implementation(s) + a factory**. The strategy depends
on the *interfaces*, never the concrete classes — so swapping a provider changes one
factory line and one env var.

---

## 5. Request flows (the part interviewers love)

### Ingestion (`POST /ingest`)
```
1. Auth check (x-api-key)
2. Validate body (namespace, content) via Pydantic
3. Strategy.ingest():
   a. Chunk the text          (SimpleChunker or SlidingWindowChunker)
   b. Embed all chunks        (Cohere, batched ≤96 per request)
   c. Upsert into pgvector    (one transaction; duplicates skipped by content hash)
4. Return { success, namespace, chunks }   ← chunks = how many NEW were stored
```

### Query — Advanced (`POST /query`)
```
1. Auth check (x-api-key)
2. Validate body (namespace, question)
3. Strategy.query():
   a. REWRITE the question      (Qwen via Groq; falls back to original on failure)
   b. EMBED the rewritten query (Cohere)
   c. SEARCH pgvector for top_k × 2 candidates (cosine distance)
   d. RERANK candidates vs the original question (Cohere); keep best top_k
4. Join chunks into `context`; return { context, sources[] }
```

### Query — Naive
```
embed the question  ─►  vector search (top_k)  ─►  return chunks
```

### What the caller does next (not part of this service)
```
prompt = "Use this context to answer.\nContext: {context}\nQuestion: {question}"
answer = callLLM(prompt)   # the product's own LLM (e.g. Claude)
```

---

## 6. Component cheat-sheet

| Component | Responsibility | Implementation |
|-----------|----------------|----------------|
| **Chunker** | Split text into pieces | `SimpleChunker` (fixed), `SlidingWindowChunker` (overlap) |
| **Embedder** | Text → vector | `CohereEmbedder` (batched, query/document modes) |
| **VectorDb** | Store & similarity-search vectors | `PgVectorDb` (pgvector, HNSW index, pooled connections) |
| **Rewriter** | Clean the question | `GroqRewriter` (Qwen), `ClaudeRewriter` |
| **Reranker** | Re-score relevance | `Reranker` (Cohere rerank) |
| **Strategy** | Orchestrate the above | `NaiveRagStrategy`, `AdvancedRagStrategy` |

---

## 7. Why these specific technologies

- **Python + FastAPI** — async, fast, auto-validates requests with Pydantic, and
  auto-generates interactive API docs at `/docs`.
- **pgvector** — vector search inside plain PostgreSQL; one database, simple to run,
  uses an **HNSW** index for fast, high-recall similarity search.
- **Cohere** — strong **multilingual** embeddings + a dedicated rerank model (Arabic matters here).
- **Groq + Qwen** — fast, low-cost query rewriting; Qwen handles Arabic well.
- **Docker Compose** — one command to spin up the database with the schema pre-created.

---

## 8. Likely interview questions & crisp answers

**Q: What's the difference between embedding and reranking?**
Embedding turns text into a vector once, so we can find *approximately* similar chunks
quickly via vector distance. Reranking is a second, more accurate pass: a dedicated
model directly scores each candidate chunk's relevance to the exact question. Embedding
is fast and broad; reranking is slower but precise. Advanced RAG uses both.

**Q: Why not generate the answer inside the service?**
To keep it reusable. Different products want different prompts, tones, and LLMs.
The service stays a generic "retrieval engine"; products own the generation step.

**Q: How do you stop duplicate data when the same file is uploaded twice?**
Each chunk is hashed (SHA-256). The table has a unique constraint on
`(namespace, content_hash)` and inserts use `ON CONFLICT DO NOTHING`, so identical
chunks are silently skipped. The ingest response reports how many *new* chunks were added.

**Q: What happens if you change the embedding model?**
Embedding dimensions are model-specific (e.g. Cohere 1024, OpenAI 1536). The DB column
is a fixed-size vector, so changing the model means updating `EMBEDDING_DIMENSIONS`,
altering the column, and re-embedding all data. The service validates this at startup
and refuses to run on a mismatch.

**Q: What's a namespace?**
A logical partition for content (e.g. one per course or patient). Queries only search
within a namespace, which keeps unrelated content from contaminating results.

**Q: How is it secured?**
Every endpoint except `/health` requires an `x-api-key` header, compared in
constant time. Secrets live in `.env` (gitignored); only `.env.example` is committed.

**Q: What would you improve next?**
A `DELETE /namespace` endpoint, rate limiting, request logging/metrics, streaming
ingestion for very large documents, and an evaluation harness to measure retrieval
quality when tuning chunk size / top_k.

---

## 9. One-paragraph summary to memorize

> "It's a configurable RAG microservice in Python/FastAPI backed by pgvector. Callers
> ingest plain text into namespaces and query with natural-language questions; the
> service chunks, embeds (Cohere), stores, and on query rewrites (Qwen/Groq), searches,
> and reranks (Cohere) to return the most relevant context. It exposes a clean HTTP API,
> uses the strategy and factory patterns so every provider and the whole RAG approach
> are swappable via env vars, de-duplicates on ingest, validates its config at startup,
> and degrades gracefully when an AI provider is down. It returns context only —
> answer generation stays with the calling product."
