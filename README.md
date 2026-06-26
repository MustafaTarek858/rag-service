# RAG Service

A standalone, configurable **Retrieval-Augmented Generation (RAG)** microservice.
Any project can call it over HTTP to **ingest** text and **retrieve** the most
relevant chunks for a question. The service returns *context* — the calling
application uses that context to build its own LLM prompt and generate the final answer.

> **The service finds relevant text. It does not write answers.**
> Answer generation stays in the calling application.

Built with **Python + FastAPI + pgvector**, using a strategy/factory architecture so
every part (strategy, embedder, reranker, rewriter, vector DB) is swappable from `.env`
with **zero code changes**.

---

## Table of contents

- [Features](#features)
- [Tech stack](#tech-stack)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Setup](#setup)
- [Running the service](#running-the-service)
- [Quick test](#quick-test)
- [Configuration reference](#configuration-reference)
- [API summary](#api-summary)
- [Integrate with AI assistance (copy-paste prompt)](#integrate-with-ai-assistance-copy-paste-prompt)
- [More documentation](#more-documentation)

---

## Features

- **Two RAG strategies** — `naive` (fast, simple) and `advanced` (rewrite → embed → search → rerank). See [RAG_STRATEGIES.md](RAG_STRATEGIES.md).
- **Pluggable providers** — embedder, reranker, rewriter, and vector DB are all chosen via env vars.
- **Multilingual** — defaults tuned for Arabic + English (Cohere multilingual models, Qwen rewriter).
- **Namespaced storage** — isolate content per course / patient / project.
- **Safe re-ingestion** — identical chunks are de-duplicated automatically (content hashing).
- **API-key auth** — callers must send `x-api-key`.
- **Self-validating startup** — refuses to start if the embedding dimension doesn't match the database.

---

## Tech stack

| Concern        | Choice                                       |
|----------------|----------------------------------------------|
| Language       | Python 3.11+                                  |
| Web framework  | FastAPI + Uvicorn                             |
| Vector DB      | PostgreSQL + pgvector                         |
| Embeddings     | Cohere `embed-multilingual-v3.0` (1024 dims)  |
| Reranker       | Cohere `rerank-multilingual-v3.0`             |
| Query rewriter | Groq (Qwen) — or Claude                       |
| Validation     | Pydantic                                      |

All provider/model choices are **configurable** — see [Configuration reference](#configuration-reference).

---

## Architecture

```
app/
├── api/            HTTP routes: health, ingest, query
├── core/           config · schemas · auth · shared deps
├── modules/
│   ├── chunker/    simple (fixed) · sliding_window (overlap)
│   ├── embedder/   Cohere (+ factory)
│   ├── vector_db/  pgvector (+ factory)
│   └── retrieval/  rewriter (Qwen/Claude) · reranker (Cohere)
├── strategies/     naive · advanced (+ factory)
└── main.py         app entry point + startup validation
sql/
└── init.sql        creates the pgvector table + indexes
```

See [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) for how a request flows through these layers.

---

## Prerequisites

- **Python 3.11+**
- **Docker Desktop** (runs PostgreSQL + pgvector)
- API keys:
  - **Cohere** key (used for both embeddings and reranking) — https://dashboard.cohere.com
  - **Groq** key (for the Qwen query rewriter) — https://console.groq.com/keys
    *(or an Anthropic/Claude key if you set `REWRITER_PROVIDER=claude`)*

---

## Setup

### 1. Clone and enter the project

```bash
git clone <your-repo-url>
cd "Rag System"
```

### 2. Create a virtual environment and install dependencies

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env          # Windows: copy .env.example .env
```

Open `.env` and fill in:

```bash
EMBEDDING_API_KEY=<your-cohere-key>
RERANK_API_KEY=<your-cohere-key>        # can be the same Cohere key
REWRITER_API_KEY=<your-groq-key>
SERVICE_API_KEY=<invent-a-random-secret>   # callers send this as x-api-key
```

### 4. Start the database (PostgreSQL + pgvector)

```bash
docker compose up -d
```

This launches Postgres on host port **5433** and auto-creates the `rag_chunks`
table and indexes from `sql/init.sql` on first run.

---

## Running the service

```bash
# with the virtual environment activated:
python -m uvicorn app.main:app --host 0.0.0.0 --port 3000
```

You should see:

```
[startup] embedding dimensions OK: 1024
[RAG] Loading strategy: advanced
[startup] strategy=advanced embedding=cohere vector_db=pgvector
Uvicorn running on http://0.0.0.0:3000
```

Health check:

```bash
curl http://localhost:3000/health
# {"status":"ok","strategy":"advanced"}
```

---

## Quick test

```bash
# Ingest some text
curl -X POST http://localhost:3000/ingest \
  -H "Content-Type: application/json" \
  -H "x-api-key: YOUR_SERVICE_API_KEY" \
  -d '{"namespace":"demo","content":"RAG retrieves relevant text for a question.","metadata":{}}'

# Ask a question
curl -X POST http://localhost:3000/query \
  -H "Content-Type: application/json" \
  -H "x-api-key: YOUR_SERVICE_API_KEY" \
  -d '{"namespace":"demo","question":"What does RAG do?","top_k":3}'
```

Interactive API docs are auto-generated at **http://localhost:3000/docs**.

---

## Configuration reference

| Variable               | Description                                            | Default                        |
|------------------------|--------------------------------------------------------|--------------------------------|
| `RAG_STRATEGY`         | `naive` or `advanced`                                  | `advanced`                     |
| `VECTOR_DB_PROVIDER`   | Vector DB backend                                      | `pgvector`                     |
| `VECTOR_DB_URL`        | Postgres connection string                             | (see `.env.example`)           |
| `EMBEDDING_PROVIDER`   | Embedding provider                                     | `cohere`                       |
| `EMBEDDING_API_KEY`    | Embedding API key                                      | —                              |
| `EMBEDDING_MODEL`      | Embedding model                                        | `embed-multilingual-v3.0`      |
| `EMBEDDING_DIMENSIONS` | Vector size — **must match the DB column & model**     | `1024`                         |
| `RERANK_PROVIDER`      | Reranker provider (advanced)                           | `cohere`                       |
| `RERANK_API_KEY`       | Reranker API key (can reuse Cohere key)               | —                              |
| `RERANK_MODEL`         | Reranker model                                         | `rerank-multilingual-v3.0`     |
| `REWRITER_PROVIDER`    | `groq` or `claude` (advanced)                          | `groq`                         |
| `REWRITER_API_KEY`     | Rewriter API key                                       | —                              |
| `REWRITER_MODEL`       | Rewriter model                                         | `qwen/qwen3-32b`               |
| `CHUNK_SIZE`           | Words per chunk                                        | `500`                          |
| `CHUNK_OVERLAP`        | Overlapping words (advanced)                           | `100`                          |
| `TOP_K`                | Default number of chunks returned                      | `5`                            |
| `PORT`                 | Service port                                           | `3000`                         |
| `SERVICE_API_KEY`      | Secret callers must send as `x-api-key`               | —                              |

> ⚠️ **Changing the embedding model later** changes the vector dimension. You must
> update `EMBEDDING_DIMENSIONS`, `ALTER` the DB column, and **re-ingest all content**.
> Pick your embedding model up front.

---

## API summary

| Method | Path      | Auth | Purpose                                   |
|--------|-----------|------|-------------------------------------------|
| GET    | `/health` | No   | Liveness check                            |
| POST   | `/ingest` | Yes  | Chunk + embed + store text                |
| POST   | `/query`  | Yes  | Retrieve most relevant chunks             |

Full request/response details and client code: **[INTEGRATION.md](INTEGRATION.md)**.

---

## Integrate with AI assistance (copy-paste prompt)

Want an AI assistant (ChatGPT, Claude, Gemini, Copilot, etc.) to write the integration
code for **your** stack? Copy the prompt below, **replace the `<PLACEHOLDERS>`**, and
paste it into your AI assistant. It contains everything the assistant needs to generate
a working client.

````text
You are helping me integrate an EXISTING RAG (Retrieval-Augmented Generation)
microservice into my application. Do NOT build a RAG system from scratch — it already
exists and runs as an HTTP service. Your job is to write client code that calls it.

# How the service works
- It stores text and retrieves the most relevant chunks for a question.
- It returns CONTEXT only. It does NOT generate answers. My app builds its own LLM
  prompt using the returned context and calls my own LLM to produce the final answer.

# Connection
- Base URL: <BASE_URL>            (e.g. http://localhost:3000)
- Auth: every endpoint except /health requires the header:
    x-api-key: <SERVICE_API_KEY>
- Errors return JSON: { "detail": "..." }. Codes: 401 (bad/missing key),
  422 (invalid body), 500 (server/provider error).

# Endpoints
1) GET /health   (no auth)
   Response: { "status": "ok", "strategy": "advanced" }

2) POST /ingest  (auth) — chunk + embed + store text
   Request body:
     {
       "namespace": "string",        // required: the bucket to store under
       "content": "plain text",      // required: plain text only (extract PDFs yourself)
       "metadata": { }               // optional: any JSON, stored with each chunk
     }
   Response:
     { "success": true, "namespace": "string", "chunks": 14 }
   Notes: "chunks" = number of NEW chunks stored. Re-ingesting identical content
   returns 0 (duplicates are skipped automatically).

3) POST /query   (auth) — retrieve the most relevant chunks
   Request body:
     {
       "namespace": "string",        // required: the bucket to search within
       "question": "string",         // required: user's question (Arabic or English)
       "top_k": 5                    // optional: how many chunks to return
     }
   Response:
     {
       "context": "chunk1 text\n\n---\n\nchunk2 text",
       "sources": [
         { "text": "chunk1 text", "score": 0.94, "metadata": { } }
       ]
     }

# Namespaces
A namespace is the smallest unit I want to search within (e.g. one per course,
per patient, or per project). Queries only search within their namespace.

# What I want you to build
Write integration code in <MY LANGUAGE / FRAMEWORK — e.g. Node.js + Express,
Python + FastAPI, Laravel/PHP, .NET, etc.> that:
1. Provides a reusable client/helper with two methods:
     ingest(namespace, content, metadata?)  and  query(namespace, question, topK?)
2. Reads the base URL and API key from environment variables
   (RAG_BASE_URL and RAG_API_KEY).
3. Sends the x-api-key header and handles 401 / 422 / 500 errors cleanly.
4. Includes a usage example that:
     a. ingests a sample document into a namespace, then
     b. on a user question, calls /query to get { context, sources }, then
     c. builds a prompt combining the returned `context` with the user's question
        and sends it to <MY LLM — e.g. OpenAI / Claude / Gemini> to generate the
        final answer for the user.

Produce complete, ready-to-run code with the placeholders filled in.
````

> **Tip:** the more specific you are in `<MY LANGUAGE / FRAMEWORK>` and `<MY LLM>`,
> the more tailored the generated code will be.

---

## More documentation

- **[INTEGRATION.md](INTEGRATION.md)** — how to call the service from your app (API reference + Python/TypeScript clients)
- **[RAG_STRATEGIES.md](RAG_STRATEGIES.md)** — naive vs advanced RAG, explained
- **[PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md)** — architecture, design decisions, and request flow
