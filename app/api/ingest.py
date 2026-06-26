"""POST /ingest - chunk, embed, and store text. Requires x-api-key."""

from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import require_api_key
from app.core.deps import get_strategy
from app.core.schemas import IngestRequest, IngestResponse
from app.strategies.base import RagStrategy

router = APIRouter()


@router.post("/ingest", response_model=IngestResponse, dependencies=[Depends(require_api_key)])
def ingest(body: IngestRequest, strategy: RagStrategy = Depends(get_strategy)) -> IngestResponse:
    try:
        chunks = strategy.ingest(body.namespace, body.content, body.metadata)
    except Exception as exc:  # noqa: BLE001
        print(f"[ingest error] {exc}")
        raise HTTPException(status_code=500, detail=str(exc))

    return IngestResponse(success=True, namespace=body.namespace, chunks=chunks)
