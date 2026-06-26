"""
Reranker (Cohere).

After the vector search returns candidate chunks, the reranker re-scores them by
true relevance to the question and keeps only the best `top_k`. This is a dedicated
rerank model (a cross-encoder), NOT a chat LLM.
If reranking fails, it falls back to the first `top_k` candidates.
"""

import cohere

from app.core.config import settings
from app.modules.vector_db.base import SearchResult


class Reranker:
    def __init__(self) -> None:
        self.client = cohere.Client(api_key=settings.rerank_api_key)
        self.model = settings.rerank_model

    def rerank(
        self, question: str, candidates: list[SearchResult], top_k: int
    ) -> list[SearchResult]:
        if not candidates:
            return []

        try:
            response = self.client.rerank(
                model=self.model,
                query=question,
                documents=[c.text for c in candidates],
                top_n=top_k,
            )
            reranked: list[SearchResult] = []
            for r in response.results:
                original = candidates[r.index]
                reranked.append(
                    SearchResult(
                        text=original.text,
                        metadata=original.metadata,
                        score=float(r.relevance_score),
                    )
                )
            return reranked
        except Exception as exc:  # noqa: BLE001 - resilience
            print(f"[reranker] failed, returning top_k candidates: {exc}")
            return candidates[:top_k]
