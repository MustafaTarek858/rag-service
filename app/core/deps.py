"""Shared FastAPI dependencies."""

from fastapi import Request

from app.strategies.base import RagStrategy


def get_strategy(request: Request) -> RagStrategy:
    """Return the single RAG strategy instance created at startup."""
    return request.app.state.rag
