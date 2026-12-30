"""Parallel sparse + dense hybrid retrieval with Reciprocal Rank Fusion and reranking."""

from __future__ import annotations

import asyncio
import re
from collections import defaultdict
from typing import Any

from anchor.core.interfaces import Embedder, Reranker, Store
from anchor.core.models import Principal, ScoredChunk


def _diversify(ranked: list[ScoredChunk], top_k: int, weight: float) -> list[ScoredChunk]:
    """Rank-based maximal marginal relevance with lexical Jaccard redundancy."""
    if not ranked or top_k <= 0:
        return []
    terms = [set(re.findall(r"\w+", hit.chunk.text.casefold())) for hit in ranked]
    selected = [0]
    remaining = list(range(1, len(ranked)))
    redundancy = [0.0] * len(ranked)
    while remaining and len(selected) < top_k:
        previous = terms[selected[-1]]
        for i in remaining:
            common = len(previous & terms[i])
            union = len(previous) + len(terms[i]) - common
            redundancy[i] = max(redundancy[i], common / union if union else 1.0)
        # A normalized rank works for local logits and hosted relevance scores alike.
        best = max(remaining, key=lambda i: weight * (1 - i / len(ranked)) - (1 - weight) * redundancy[i])
        selected.append(best)
        remaining.remove(best)
    return [ranked[i] for i in selected]


def reciprocal_rank_fusion(
    result_lists: list[list[ScoredChunk]],
    *,
    k: int = 60,
    weights: list[float] | None = None,
) -> list[ScoredChunk]:
    """Fuse ranked retrieval arms using RRF with deterministic chunk_id tie-breaking."""
    if not result_lists:
        return []
    arm_weights = weights or [1.0] * len(result_lists)
    if len(arm_weights) != len(result_lists):
        raise ValueError("weights length must match result_lists length")

    scores: dict[str, float] = defaultdict(float)
    merged: dict[str, ScoredChunk] = {}

    for arm_list, weight in zip(result_lists, arm_weights, strict=True):
        if weight <= 0.0:
            continue
        for pos_idx, item in enumerate(arm_list, start=1):
            cid = item.chunk.chunk_id
            scores[cid] += weight * (1.0 / (k + pos_idx))
            if cid not in merged:
                merged[cid] = item.model_copy(deep=True)
            else:
                existing = merged[cid]
                if item.dense_score is not None:
                    existing.dense_score = item.dense_score
                    existing.dense_rank = item.dense_rank
                if item.sparse_score is not None:
                    existing.sparse_score = item.sparse_score
                    existing.sparse_rank = item.sparse_rank
                existing.why = {**existing.why, **item.why}

    ordered_ids = sorted(scores.keys(), key=lambda cid: (-scores[cid], cid))
    out: list[ScoredChunk] = []
    for cid in ordered_ids:
        item = merged[cid]
        item.rrf_score = scores[cid]
        item.why = {**item.why, "rrf_score": round(scores[cid], 6), "rrf_k": k}
        out.append(item)
    return out


class HybridRetriever:
    """Runs sparse and dense retrieval concurrently, fuses with RRF, and reranks."""

    def __init__(
        self,
        *,
        store: Store,
        embedder: Embedder,
        reranker: Reranker,
        rrf_k: int = 60,
        dense_weight: float = 1.0,
        sparse_weight: float = 1.0,
        diversity_lambda: float = 1.0,
    ) -> None:
        self.store = store
        self.embedder = embedder
        self.reranker = reranker
        self.rrf_k = rrf_k
        self.dense_weight = dense_weight
        self.sparse_weight = sparse_weight
        self.diversity_lambda = diversity_lambda

    async def retrieve_and_rerank(
        self,
        *,
        tenant_id: str,
        collection_id: str,
        query: str,
        principal: Principal,
        candidates_per_arm: int = 20,
        top_k: int = 5,
        metadata_filter: dict[str, Any] | None = None,
        require_acl: bool = True,
        generation_id: str | None = None,
        query_embedding: list[float] | None = None,
    ) -> list[ScoredChunk]:
        if self.dense_weight <= 0 and self.sparse_weight <= 0:
            return []

        async def sparse_search() -> list[ScoredChunk]:
            return await self.store.search_sparse(
                tenant_id=tenant_id,
                collection_id=collection_id,
                query=query,
                principal=principal,
                top_k=candidates_per_arm,
                metadata_filter=metadata_filter,
                generation_id=generation_id,
                require_acl=require_acl,
            )
        async def dense_search() -> list[ScoredChunk]:
            q_vec = query_embedding if query_embedding is not None else await self.embedder.embed_query(query)
            return await self.store.search_dense(
                tenant_id=tenant_id,
                collection_id=collection_id,
                query_embedding=q_vec,
                principal=principal,
                top_k=candidates_per_arm,
                metadata_filter=metadata_filter,
                generation_id=generation_id,
                require_acl=require_acl,
            )
        if self.dense_weight and self.sparse_weight:
            dense_hits, sparse_hits = await asyncio.gather(dense_search(), sparse_search())
        elif self.dense_weight:
            dense_hits, sparse_hits = await dense_search(), []
        else:
            dense_hits, sparse_hits = [], await sparse_search()

        fused = reciprocal_rank_fusion(
            [dense_hits, sparse_hits],
            k=self.rrf_k,
            weights=[self.dense_weight, self.sparse_weight],
        )
        if not fused:
            return []

        if self.diversity_lambda == 1 or top_k < 2:
            return await self.reranker.rerank(query, fused, top_k=top_k)
        ranked = await self.reranker.rerank(query, fused, top_k=min(len(fused), 3 * top_k))
        return _diversify(ranked, top_k, self.diversity_lambda)
