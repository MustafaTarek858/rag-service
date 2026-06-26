"""
Pydantic models that define the request and response shapes for the API.
FastAPI validates incoming JSON against these automatically.
"""

from typing import Any
from pydantic import BaseModel, Field


# ---------- /ingest ----------
class IngestRequest(BaseModel):
    namespace: str = Field(..., min_length=1, description="Logical bucket to store chunks under")
    content: str = Field(..., min_length=1, description="Plain text to ingest")
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestResponse(BaseModel):
    success: bool
    namespace: str
    chunks: int


# ---------- /query ----------
class QueryRequest(BaseModel):
    namespace: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1)
    top_k: int | None = Field(default=None, ge=1, le=50)


class Source(BaseModel):
    text: str
    score: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class QueryResponse(BaseModel):
    context: str
    sources: list[Source]


# ---------- /health ----------
class HealthResponse(BaseModel):
    status: str
    strategy: str
