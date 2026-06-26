# RAG Strategies: Naive vs Advanced

This service ships with two RAG strategies. You choose which one runs by setting
`RAG_STRATEGY` in `.env` — **no code changes required**.

```bash
RAG_STRATEGY=naive      # simple and fast
RAG_STRATEGY=advanced   # higher retrieval quality (default)
```

---

## First, what is RAG?

**Retrieval-Augmented Generation** solves a core problem: LLMs don't know your
private data, and stuffing entire documents into a prompt is impossible (too big)
and expensive.

RAG fixes this in two phases:

1. **Ingestion (offline):** split documents into chunks → convert each chunk into a
   vector (an embedding that captures meaning) → store the vectors in a vector database.
2. **Retrieval (at query time):** convert the question into a vector → find the chunks
   whose vectors are closest in meaning → return them as *context*.

The calling app then gives that small, relevant context to an LLM to answer — accurate,
cheap, and grounded in your data.

This service implements **both phases**. Generating the final answer is the caller's job.

---

## Naive RAG

The simplest pipeline that works.

### Ingestion
```
text ─► fixed-size chunks ─► embed each chunk ─► store in vector DB
```
- **Chunker:** `SimpleChunker` — splits text into fixed-size, **non-overlapping** chunks.

### Query
```
question ─► embed ─► vector search (top_k) ─► return chunks
```
- Embed the question exactly as the user wrote it.
- Return the `top_k` nearest chunks directly.

### Characteristics
- ✅ **Fast** — one embedding call + one DB query per question.
- ✅ **Cheap** — no extra LLM/rerank calls.
- ✅ **Simple** to reason about and debug.
- ❌ Vague or messy questions retrieve worse.
- ❌ Important info split across a chunk boundary can be missed.
- ❌ No second pass to filter out loosely-related chunks.

### When to use
Prototyping, small/clean datasets, latency-sensitive use cases, or when cost must be minimal.

---

## Advanced RAG

Adds three quality-boosting steps around the same core.

### Ingestion
```
text ─► sliding-window (overlapping) chunks ─► embed each chunk ─► store in vector DB
```
- **Chunker:** `SlidingWindowChunker` — chunks **overlap** (`CHUNK_OVERLAP` words), so an
  answer that sits on a boundary appears whole in at least one chunk.

### Query
```
question
   ├─1─► REWRITE   (Qwen via Groq, or Claude): clean/clarify the question
   ├─2─► EMBED     the rewritten query
   ├─3─► SEARCH    fetch top_k × 2 candidate chunks (over-fetch)
   └─4─► RERANK    (Cohere): re-score candidates, keep the best top_k
```

1. **Query rewriting** — an LLM turns a vague question into a clear search query,
   preserving the original language (Arabic/English). *Falls back to the original
   question if the rewriter is unavailable.*
2. **Over-fetch** — retrieve more candidates than needed so the reranker has options.
3. **Reranking** — a dedicated rerank model scores each candidate's true relevance to
   the question (more accurate than vector distance alone) and keeps the best ones.
   *Falls back to the top candidates if reranking is unavailable.*

### Characteristics
- ✅ **Higher quality** retrieval, especially for vague or conversational questions.
- ✅ **Boundary-safe** thanks to overlapping chunks.
- ✅ **Precision** — reranking filters out "close but irrelevant" chunks.
- ❌ **Slower** — adds a rewrite LLM call + a rerank call per query.
- ❌ **More cost** — extra API calls.
- ❌ More moving parts (but each fails gracefully).

### When to use
Production question-answering, messy/large knowledge bases, multilingual content, or
whenever answer quality matters more than a few hundred milliseconds.

---

## Side-by-side comparison

| Aspect                | Naive                          | Advanced                                            |
|-----------------------|--------------------------------|-----------------------------------------------------|
| Chunking              | Fixed-size, no overlap         | Sliding window, overlapping                         |
| Query rewriting       | ❌ none                         | ✅ Qwen (Groq) / Claude                              |
| Retrieval             | top_k directly                 | top_k × 2 candidates, then reranked to top_k        |
| Reranking             | ❌ none                         | ✅ Cohere rerank                                     |
| API calls per query   | 1 (embed)                      | 3 (rewrite + embed + rerank)                        |
| Latency               | Lowest                         | Higher                                              |
| Cost                  | Lowest                         | Higher                                              |
| Retrieval quality     | Good                           | Best                                                |
| Boundary handling     | Can cut answers                | Preserved via overlap                               |
| Best for              | Prototypes, clean data, speed  | Production, messy data, multilingual, quality       |

---

## How they share code

Both strategies implement the same `RagStrategy` interface and reuse the same
embedder and vector DB. The advanced strategy simply **adds** a chunker with overlap,
a rewriter, and a reranker around the shared core. This is the **Strategy pattern**:
the API routes don't know or care which strategy is active.

```
RagStrategy (interface)
├── NaiveRagStrategy     → SimpleChunker + Embedder + VectorDb
└── AdvancedRagStrategy  → SlidingWindowChunker + Rewriter + Embedder + VectorDb + Reranker
```

Switching strategy = changing one env var. Adding a *new* strategy (e.g. graph RAG) =
adding one class + one line in the factory, with zero changes to routes or config.

---

## Tuning tips

| Goal                          | Setting                                             |
|-------------------------------|-----------------------------------------------------|
| Bigger/smaller chunks         | `CHUNK_SIZE` (words per chunk)                       |
| More/less boundary safety     | `CHUNK_OVERLAP` (advanced only)                      |
| More/less context per answer  | `TOP_K`                                              |
| Faster, cheaper rewriter      | `REWRITER_MODEL=llama-3.1-8b-instant`               |
| Better Arabic rewriting       | `REWRITER_MODEL=qwen/qwen3-32b` (default)           |
| Switch strategy               | `RAG_STRATEGY=naive` or `advanced`                  |
