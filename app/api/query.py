"""POST /query - retrieve the most relevant chunks for a question. Requires x-api-key."""

from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import require_api_key
from app.core.config import settings
from app.core.deps import get_strategy
from app.core.schemas import QueryRequest, QueryResponse, Source
from app.strategies.base import RagStrategy

router = APIRouter()

_SEPARATOR = "\n\n---\n\n"


@router.post("/query", response_model=QueryResponse, dependencies=[Depends(require_api_key)])
def query(body: QueryRequest, strategy: RagStrategy = Depends(get_strategy)) -> QueryResponse:
    top_k = body.top_k or settings.top_k
    try:
        results = strategy.query(body.namespace, body.question, top_k)
    except Exception as exc:  # noqa: BLE001
        print(f"[query error] {exc}")
        raise HTTPException(status_code=500, detail=str(exc))

    context = _SEPARATOR.join(r.text for r in results)
    sources = [Source(text=r.text, score=r.score, metadata=r.metadata) for r in results]
    return QueryResponse(context=context, sources=sources)
