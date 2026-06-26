"""Builds the RAG strategy chosen in config (RAG_STRATEGY)."""

from app.core.config import settings
from app.strategies.base import RagStrategy
from app.strategies.naive import NaiveRagStrategy
from app.strategies.advanced import AdvancedRagStrategy


def create_rag_strategy() -> RagStrategy:
    strategy = settings.rag_strategy.lower()
    print(f"[RAG] Loading strategy: {strategy}")
    if strategy == "naive":
        return NaiveRagStrategy()
    if strategy == "advanced":
        return AdvancedRagStrategy()
    raise ValueError(
        f"Unknown RAG_STRATEGY: {settings.rag_strategy!r}. Valid options: naive, advanced"
    )
