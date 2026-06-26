"""GET /health - liveness check. No auth required."""

from fastapi import APIRouter

from app.core.config import settings
from app.core.schemas import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", strategy=settings.rag_strategy)
