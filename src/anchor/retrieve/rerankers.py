"""Cross-encoder reranker adapters with calibrated [0, 1] scoring."""

from __future__ import annotations

import math
import os
import re
from collections import Counter
from itertools import pairwise
from typing import Any

import httpx
from asyncer import asyncify

from anchor.core.config import RerankerConfig
from anchor.core.errors import AnchorError, ProviderError
from anchor.core.models import ScoredChunk

_TOKEN_RE = re.compile(r"\w+")


def calibrate_logit_score(raw_score: float, *, scale: float = 1.0, bias: float = 0.0) -> float:
    """Calibrate an unbounded logit/relevance score onto [0.0, 1.0] via sigmoid."""
    if not math.isfinite(raw_score):
        return 0.0
    z = max(-30.0, min(30.0, scale * raw_score + bias))
    return float(1.0 / (1.0 + math.exp(-z)))


class LexicalCrossEncoderReranker:
    """Zero-download calibrated local reranker combining term coverage, bigrams, and fusion prior."""

    def __init__(self, model_name: str = "lexical-calibrated-v1", *, calibrate: bool = True) -> None:
        self._model_name = model_name
        self.calibrate = calibrate

    @property
    def model_name(self) -> str:
        return self._model_name

    async def rerank(
        self, query: str, candidates: list[ScoredChunk], top_k: int
    ) -> list[ScoredChunk]:
        if not candidates:
            return []
        q_tokens = _TOKEN_RE.findall(query.casefold())
        q_set = set(q_tokens)
        # Filter ultra-common function words when non-empty content words exist
        stop = {"the", "a", "an", "is", "are", "of", "to", "in", "for", "and", "or", "what", "how", "why"}
        q_content = {t for t in q_set if t not in stop} or q_set

        q_bigrams = set(pairwise(q_tokens))
        phrase = query.strip().casefold()
        frequencies: Counter[str] = Counter()
        matches: dict[str, set[str]] = {}
        out: list[ScoredChunk] = []
        for cand in candidates:
            d_text = cand.chunk.searchable_text.casefold()
            tokens = _TOKEN_RE.findall(d_text)
            matched = q_content.intersection(tokens)
            frequencies.update(matched)
            matches[cand.chunk.chunk_id] = matched
            coverage = len(matched) / len(q_content) if q_content else 0.0
            bigram_overlap = (
                len(q_bigrams.intersection(pairwise(tokens))) / len(q_bigrams)
                if q_bigrams else coverage
            )
            raw = 0.0
            if tokens and q_tokens:
                phrase_bonus = 0.25 if phrase in d_text else 0.0
                dense_prior = max(0.0, cand.dense_score or 0.0)
                raw = 3.2 * coverage + 1.6 * bigram_overlap + 1.2 * dense_prior + phrase_bonus - 1.8
            cal = calibrate_logit_score(raw) if self.calibrate else raw
            updated_why = {
                **cand.why,
                "rerank_raw": round(raw, 4),
                "calibrated_score": round(cal, 4),
            }
            out.append(
                cand.model_copy(
                    update={
                        "rerank_raw_score": raw,
                        "calibrated_score": cal,
                        "why": updated_why,
                    }
                )
            )
        # Prefer distinctive matched terms when primary relevance scores tie.
        idf = {term: math.log((1 + len(candidates)) / (1 + count)) for term, count in frequencies.items()}
        out.sort(
            key=lambda item: (
                -(item.calibrated_score or 0.0),
                -math.fsum(idf[t] for t in matches[item.chunk.chunk_id]),
                -item.rrf_score,
                item.chunk.chunk_id,
            )
        )
        return out[:top_k]


class SentenceTransformerCrossEncoderReranker:
    """Optional neural cross-encoder reranker (runs predict off the event loop)."""

    def __init__(
        self,
        model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
        *,
        device: str = "cpu",
        calibrate: bool = True,
    ) -> None:
        try:
            from sentence_transformers import CrossEncoder  # type: ignore[import-not-found]
        except ImportError as exc:
            raise AnchorError(
                "SentenceTransformerCrossEncoderReranker requires 'anchor-rag[local-ml]'."
            ) from exc
        self._model_name = model_name
        self._model: Any = CrossEncoder(model_name, device=device)
        self.calibrate = calibrate

    @property
    def model_name(self) -> str:
        return self._model_name

    def _predict_sync(self, pairs: list[tuple[str, str]]) -> list[float]:
        scores = self._model.predict(pairs)
        return [float(s) for s in scores]

    async def rerank(
        self, query: str, candidates: list[ScoredChunk], top_k: int
    ) -> list[ScoredChunk]:
        if not candidates:
            return []
        pairs = [(query, c.chunk.searchable_text) for c in candidates]
        raw_scores = await asyncify(self._predict_sync)(pairs)
        out: list[ScoredChunk] = []
        for cand, raw in zip(candidates, raw_scores, strict=True):
            cal = calibrate_logit_score(raw) if self.calibrate else raw
            out.append(
                cand.model_copy(
                    update={
                        "rerank_raw_score": raw,
                        "calibrated_score": cal,
                        "why": {**cand.why, "rerank_raw": round(raw, 4), "calibrated_score": round(cal, 4)},
                    }
                )
            )
        out.sort(key=lambda item: (-(item.calibrated_score or 0.0), item.chunk.chunk_id))
        return out[:top_k]


class HostedReranker:
    """Hosted HTTP reranker compatible with Cohere / Jina / TEI /v1/rerank APIs."""

    def __init__(
        self,
        *,
        model_name: str = "rerank-english-v3.0",
        base_url: str = "https://api.cohere.com/v1",
        api_key: str | None = None,
        timeout_s: float = 15.0,
    ) -> None:
        self._model_name = model_name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or os.environ.get("COHERE_API_KEY", "")
        self.timeout_s = timeout_s

    @property
    def model_name(self) -> str:
        return self._model_name

    async def rerank(
        self, query: str, candidates: list[ScoredChunk], top_k: int
    ) -> list[ScoredChunk]:
        if not candidates:
            return []
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            resp = await client.post(
                f"{self.base_url}/rerank",
                headers=headers,
                json={
                    "model": self._model_name,
                    "query": query,
                    "documents": [c.chunk.searchable_text for c in candidates],
                    "top_n": top_k,
                },
            )
            if resp.status_code >= 400:
                raise ProviderError(
                    f"Hosted reranker returned {resp.status_code}",
                    provider_name=self._model_name,
                    status_code=resp.status_code,
                    retryable=resp.status_code >= 500 or resp.status_code == 429,
                )
            results = resp.json().get("results", [])

        out: list[ScoredChunk] = []
        for item in results:
            idx = int(item["index"])
            score = float(item["relevance_score"])
            cand = candidates[idx]
            cal = max(0.0, min(1.0, score)) if math.isfinite(score) else 0.0
            out.append(
                cand.model_copy(
                    update={
                        "rerank_raw_score": score,
                        "calibrated_score": cal,
                        "why": {**cand.why, "rerank_raw": round(score, 4), "calibrated_score": round(cal, 4)},
                    }
                )
            )
        out.sort(key=lambda item: (-(item.calibrated_score or 0.0), item.chunk.chunk_id))
        return out[:top_k]


def build_reranker(config: RerankerConfig) -> LexicalCrossEncoderReranker | SentenceTransformerCrossEncoderReranker | HostedReranker:
    """Factory creating the configured Reranker adapter."""
    if config.provider == "local":
        return LexicalCrossEncoderReranker(model_name=config.model, calibrate=config.calibrate)
    if config.provider == "cross_encoder":
        return SentenceTransformerCrossEncoderReranker(model_name=config.model, calibrate=config.calibrate)
    if config.provider == "hosted":
        return HostedReranker(model_name=config.model)
    raise AnchorError(f"Unsupported reranker provider: {config.provider}")
