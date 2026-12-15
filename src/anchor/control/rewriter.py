"""Bounded query rewriter stripping conversational filler and isolating retrieval entities."""

from __future__ import annotations

import logging
import re

from anchor.control.grader import extract_json_object
from anchor.core.models import DataPolicy
from anchor.generate.cascade import ProviderCascade, StructuredCallStats

logger = logging.getLogger("anchor.control.rewriter")

_FILLER_RE = re.compile(
    r"^(?:hey|hi|please|could\s+you|can\s+you|tell\s+me|explain|i\s+want\s+to\s+know)\s+",
    re.I,
)
_CONSTRAINT_RE = re.compile(r"\b(?:\d[\w.-]*|[a-z]+[-_]\d[\w.-]*|without|except|never|not)\b", re.I)
_QUESTION_PREFIX = re.compile(
    r"^(?:how (?:long|many|much)(?: (?:can|does|do|should|will))?|"
    r"(?:when|which|what|how) (?:is|are|do|does|can|will|should))\s+", re.I,
)


class QueryRewriter:
    """Rewrites poorly matched queries for CRAG retry loops."""

    def __init__(self, *, cascade: ProviderCascade) -> None:
        self.cascade = cascade

    @staticmethod
    def deterministic_rewrite(query: str, attempt: int) -> str:
        cleaned = _FILLER_RE.sub("", query.strip()).strip(" ?.!").strip()
        cleaned = _QUESTION_PREFIX.sub("", cleaned).strip()
        return cleaned or query

    async def rewrite(
        self,
        *,
        original_query: str,
        previous_queries: list[str],
        attempt: int,
        allowed_policies: list[DataPolicy] | None = None,
    ) -> tuple[str, int]:
        messages = [
            {
                "role": "system",
                "content": (
                    "Rewrite the search query to improve hybrid BM25 + semantic retrieval. "
                    "Strip conversational noise, keep exact identifiers intact, add focused keywords. "
                    'Respond with JSON ONLY: {"rewritten_query": "..."}'
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Original query: {original_query}\n"
                    f"Previous attempts: {previous_queries}\n"
                    f"Attempt number: {attempt + 1}"
                ),
            },
        ]
        stats = StructuredCallStats()
        try:
            raw, _ = await self.cascade.call_structured(
                messages=messages,
                allowed_policies=allowed_policies,
                max_tokens=128,
                json_mode=True,
                stats=stats,
            )
            obj = extract_json_object(raw)
            raw_rewrite = obj.get("rewritten_query")
            if isinstance(raw_rewrite, str) and raw_rewrite.strip():
                rewritten = raw_rewrite.strip()
                constraints = set(_CONSTRAINT_RE.findall(original_query.casefold()))
                if constraints.issubset(_CONSTRAINT_RE.findall(rewritten.casefold())):
                    return rewritten, stats.attempts
            return self.deterministic_rewrite(original_query, attempt), stats.attempts
        except Exception:
            logger.debug("LLM query rewrite failed; using deterministic rewrite", exc_info=True)
        return self.deterministic_rewrite(original_query, attempt), stats.attempts
