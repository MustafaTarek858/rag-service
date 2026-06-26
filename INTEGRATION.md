# Integration Guide

How to integrate your application with the RAG Service.

This service exposes a small HTTP/JSON API. Your application sends text to
**ingest** and questions to **query**; the service returns relevant context that
**your** application feeds to its own LLM to generate the final answer.

```
┌─────────────────┐   1. ingest text        ┌──────────────┐
│  Your App       │ ──────────────────────► │              │
│  (Dorosna,      │                          │ RAG Service  │
│   clinic, ...)  │ ◄────────────────────── │              │
│                 │   2. query → context     └──────────────┘
│                 │
│   3. build prompt(context + question) → your LLM → answer to user
└─────────────────┘
```

---

## Table of contents

- [Authentication](#authentication)
- [Endpoints](#endpoints)
  - [GET /health](#get-health)
  - [POST /ingest](#post-ingest)
  - [POST /query](#post-query)
- [Namespaces](#namespaces)
- [End-to-end integration flow](#end-to-end-integration-flow)
- [Client SDK — Python](#client-sdk--python)
- [Client SDK — TypeScript / Node](#client-sdk--typescript--node)
- [Error handling](#error-handling)
- [Best practices](#best-practices)

---

## Authentication

Every endpoint except `/health` requires an API key in the `x-api-key` header.
The key is whatever you set as `SERVICE_API_KEY` in the service's `.env`.

```
x-api-key: <SERVICE_API_KEY>
```

Requests with a missing or wrong key receive **401 Unauthorized**.

---

## Endpoints

Base URL (local): `http://localhost:3000`

### GET /health

Liveness check. **No auth required.**

**Response `200`**
```json
{ "status": "ok", "strategy": "advanced" }
```

---

### POST /ingest

Chunk, embed, and store text under a namespace.

**Headers**
```
Content-Type: application/json
x-api-key: <SERVICE_API_KEY>
```

**Body**

| Field       | Type   | Required | Description                                  |
|-------------|--------|----------|----------------------------------------------|
| `namespace` | string | yes      | Logical bucket to store/search within        |
| `content`   | string | yes      | Plain text to ingest (extract PDFs yourself) |
| `metadata`  | object | no       | Arbitrary JSON stored with every chunk       |

```json
{
  "namespace": "dorosna-course-12",
  "content": "raw text content here...",
  "metadata": { "courseId": 12, "lessonId": 5 }
}
```

**Response `200`**
```json
{ "success": true, "namespace": "dorosna-course-12", "chunks": 14 }
```

> `chunks` is the number of **new** chunks stored. Re-ingesting identical content
> returns `0` (duplicates are skipped automatically).

> **Note:** `content` must be plain text. If you have PDFs/Word/HTML, extract the
> text in your application before calling `/ingest`.

---

### POST /query

Retrieve the most relevant chunks for a question.

**Headers**
```
Content-Type: application/json
x-api-key: <SERVICE_API_KEY>
```

**Body**

| Field       | Type   | Required | Description                                   |
|-------------|--------|----------|-----------------------------------------------|
| `namespace` | string | yes      | The namespace to search within                |
| `question`  | string | yes      | The user's question (Arabic or English)       |
| `top_k`     | int    | no       | Number of chunks to return (defaults to `TOP_K`) |

```json
{
  "namespace": "dorosna-course-12",
  "question": "اشرح التفاضل والتكامل",
  "top_k": 5
}
```

**Response `200`**
```json
{
  "context": "chunk1 text\n\n---\n\nchunk2 text",
  "sources": [
    { "text": "chunk1 text", "score": 0.94, "metadata": { "courseId": 12 } },
    { "text": "chunk2 text", "score": 0.87, "metadata": { "courseId": 12 } }
  ]
}
```

- `context` — all retrieved chunks joined with `\n\n---\n\n`, ready to drop into an LLM prompt.
- `sources` — the individual chunks with relevance `score` and their `metadata`.

---

## Namespaces

A **namespace** is the smallest unit you want to search within. Use it to keep
unrelated content from mixing.

| Use case          | Suggested namespace            |
|-------------------|--------------------------------|
| One course        | `dorosna-course-{courseId}`    |
| One patient       | `clinic-patient-{patientId}`   |
| One project       | `project-{projectName}`        |

**Rule of thumb:** too broad mixes unrelated content; too narrow misses related
context. Pick the smallest unit that still contains everything an answer might need.

---

## End-to-end integration flow

```
1. Content is created/uploaded in your app
   └─► extract plain text  ─►  POST /ingest  (namespace + content + metadata)

2. User asks a question
   └─► POST /query  (namespace + question)  ─►  { context, sources }

3. Build your LLM prompt:
      "Use the following context to answer the question.
       Context: {context}
       Question: {question}"
   └─► call YOUR LLM (Claude, etc.)  ─►  return the answer to the user
```

The RAG service handles steps 1–2. Step 3 (answer generation) lives in your app.

---

## Client SDK — Python

Copy this into your project (`rag_client.py`):

```python
import requests


class RagClient:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.headers = {"x-api-key": api_key, "Content-Type": "application/json"}

    def ingest(self, namespace: str, content: str, metadata: dict | None = None) -> dict:
        res = requests.post(
            f"{self.base_url}/ingest",
            headers=self.headers,
            json={"namespace": namespace, "content": content, "metadata": metadata or {}},
            timeout=60,
        )
        res.raise_for_status()
        return res.json()

    def query(self, namespace: str, question: str, top_k: int = 5) -> dict:
        res = requests.post(
            f"{self.base_url}/query",
            headers=self.headers,
            json={"namespace": namespace, "question": question, "top_k": top_k},
            timeout=60,
        )
        res.raise_for_status()
        return res.json()


# ---- usage ----
# rag = RagClient("http://localhost:3000", "YOUR_SERVICE_API_KEY")
# rag.ingest(f"dorosna-course-{course_id}", extracted_text, {"courseId": course_id})
# result = rag.query(f"dorosna-course-{course_id}", student_question)
# context = result["context"]   # feed this to your own LLM
```

---

## Client SDK — TypeScript / Node

Copy this into your project (`rag-client.ts`):

```typescript
export class RagClient {
  constructor(private baseUrl: string, private apiKey: string) {
    this.baseUrl = baseUrl.replace(/\/$/, "");
  }

  private headers() {
    return { "Content-Type": "application/json", "x-api-key": this.apiKey };
  }

  async ingest(namespace: string, content: string, metadata: Record<string, any> = {}) {
    const res = await fetch(`${this.baseUrl}/ingest`, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({ namespace, content, metadata }),
    });
    if (!res.ok) throw new Error(`RAG ingest failed: ${await res.text()}`);
    return res.json();
  }

  async query(namespace: string, question: string, topK = 5) {
    const res = await fetch(`${this.baseUrl}/query`, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({ namespace, question, top_k: topK }),
    });
    if (!res.ok) throw new Error(`RAG query failed: ${await res.text()}`);
    return res.json() as Promise<{ context: string; sources: any[] }>;
  }
}

// ---- usage ----
// const rag = new RagClient("http://localhost:3000", "YOUR_SERVICE_API_KEY");
// await rag.ingest(`dorosna-course-${courseId}`, extractedText, { courseId });
// const { context } = await rag.query(`dorosna-course-${courseId}`, studentMessage);
// // feed `context` to your own LLM to generate the answer
```

---

## Error handling

| Status | Meaning                                | What to do                                   |
|--------|----------------------------------------|----------------------------------------------|
| `200`  | Success                                | —                                            |
| `401`  | Missing/invalid `x-api-key`            | Check the key matches `SERVICE_API_KEY`      |
| `422`  | Invalid request body (validation)      | Check required fields and types              |
| `500`  | Server error (provider/DB failure)     | Inspect the `detail` field + service logs    |

Error responses are JSON: `{ "detail": "..." }`.

---

## Best practices

- **One namespace per logical unit** (course, patient, project) — see [Namespaces](#namespaces).
- **Extract text before ingesting.** The service accepts plain text only.
- **Send `metadata`** (ids, titles) so you can trace results back to their source via `sources[].metadata`.
- **Re-ingest freely** — identical chunks are de-duplicated, so re-uploading the same document won't create duplicates.
- **Tune `top_k`** per use case — more chunks = more context but a longer prompt for your LLM.
- **Keep `SERVICE_API_KEY` secret** and rotate it if exposed.
