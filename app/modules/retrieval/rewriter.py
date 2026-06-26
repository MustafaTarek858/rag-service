"""
Query rewriter — turns a vague question into a clean, specific search query
before embedding. Provider is chosen via REWRITER_PROVIDER (claude | groq).

Preserves the original language (Arabic or English). If the API call fails for any
reason, it falls back to the original question so a rewriter outage never breaks search.
"""

import re
from abc import ABC, abstractmethod

from app.core.config import settings

# Reasoning models (e.g. Qwen3) may wrap their thinking in <think>...</think>.
# We only want the final query, so strip any such block.
_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def _clean(text: str) -> str:
    return _THINK_BLOCK.sub("", text).strip().strip('"').strip()

_SYSTEM_PROMPT = (
    "You are a search query optimizer. Rewrite the user's question into a clear, "
    "specific search query. Return ONLY the rewritten query - no explanation, no "
    "quotes, no extra text. Preserve the original language (Arabic or English)."
)


class Rewriter(ABC):
    @abstractmethod
    def rewrite(self, question: str) -> str:
        raise NotImplementedError


class ClaudeRewriter(Rewriter):
    def __init__(self) -> None:
        import anthropic

        self.client = anthropic.Anthropic(api_key=settings.rewriter_api_key)
        self.model = settings.rewriter_model

    def rewrite(self, question: str) -> str:
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=120,
                system=_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": question}],
            )
            return response.content[0].text.strip() or question
        except Exception as exc:  # noqa: BLE001 - resilience: never fail the whole query
            print(f"[rewriter:claude] failed, using original question: {exc}")
            return question


class GroqRewriter(Rewriter):
    def __init__(self) -> None:
        from groq import Groq

        self.client = Groq(api_key=settings.rewriter_api_key)
        self.model = settings.rewriter_model

    def rewrite(self, question: str) -> str:
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=120,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": question},
                ],
            )
            return _clean(response.choices[0].message.content or "") or question
        except Exception as exc:  # noqa: BLE001 - resilience
            print(f"[rewriter:groq] failed, using original question: {exc}")
            return question


def create_rewriter() -> Rewriter:
    provider = settings.rewriter_provider.lower()
    if provider == "claude":
        return ClaudeRewriter()
    if provider == "groq":
        return GroqRewriter()
    raise ValueError(
        f"Unknown REWRITER_PROVIDER: {settings.rewriter_provider!r}. Valid options: claude, groq"
    )
