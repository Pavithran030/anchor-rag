"""Unit tests for RRF fusion, reranker calibration, parallel retrieval, and context builder."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from anchor.core.models import ACL, ChunkRecord, DocumentRecord, Principal, ScoredChunk
from anchor.retrieve.context import ContextBuilder
from anchor.retrieve.embedders import HashDenseEmbedder
from anchor.retrieve.hybrid import HybridRetriever, reciprocal_rank_fusion
from anchor.retrieve.rerankers import LexicalCrossEncoderReranker
from anchor.store.memory import InMemoryStore


def _chunk(cid: str, text: str, pos: int = 0, parent_id: str | None = None, is_parent: bool = False) -> ChunkRecord:
    return ChunkRecord(
        chunk_id=cid,
        tenant_id="t1",
        collection_id="kb",
        generation_id="gen1",
        document_id="doc1",
        position=pos,
        parent_id=parent_id,
        is_parent=is_parent,
        text=text,
        display_name="Architecture Guide",
        acl=ACL(visibility="public"),
    )


@pytest.mark.unit
def test_reciprocal_rank_fusion_deterministic_tie_break() -> None:
    c_a = ScoredChunk(chunk=_chunk("chunk_a", "A"), dense_rank=1, dense_score=0.9)
    c_b = ScoredChunk(chunk=_chunk("chunk_b", "B"), sparse_rank=1, sparse_score=5.0)
    c_both = ScoredChunk(chunk=_chunk("chunk_c", "C"), dense_rank=2, dense_score=0.8)
    c_both_s = ScoredChunk(chunk=_chunk("chunk_c", "C"), sparse_rank=2, sparse_score=4.0)

    fused = reciprocal_rank_fusion([[c_a, c_both], [c_b, c_both_s]], k=60)
    assert fused[0].chunk.chunk_id == "chunk_c"
    # c_a and c_b tie at 1/(60+1), must break deterministically by chunk_id
    assert [r.chunk.chunk_id for r in fused[1:]] == ["chunk_a", "chunk_b"]


@pytest.mark.unit
async def test_mmr_selects_complementary_passages_after_permission_filtered_search() -> None:
    store = AsyncMock(spec=InMemoryStore)
    hits = [ScoredChunk(chunk=_chunk(str(i), passage), calibrated_score=1 - i / 10)
            for i, passage in enumerate(("Reset the switch first", "Reset the switch first", "Inspect the blue fuse"))]
    store.search_sparse.return_value = hits
    reranker = AsyncMock(spec=LexicalCrossEncoderReranker)
    reranker.rerank.side_effect = lambda query, candidates, top_k: candidates[:top_k]
    principal = Principal(user_id="technician")
    for weight, expected in [(1.0, ["0", "1"]), (0.5, ["0", "2"])]:
        retriever = HybridRetriever(store=store, embedder=HashDenseEmbedder(), reranker=reranker,
                                    dense_weight=0, diversity_lambda=weight)
        selected = await retriever.retrieve_and_rerank(tenant_id="t1", collection_id="kb", query="reset and inspect",
                                                      principal=principal, top_k=2, generation_id="gen1")
        assert [item.chunk.chunk_id for item in selected] == expected
        assert store.search_sparse.await_args.kwargs["principal"] == principal
        assert store.search_sparse.await_args.kwargs["require_acl"]


@pytest.mark.unit
async def test_reranker_calibration_and_hybrid_context_builder_parent_expansion() -> None:
    store = InMemoryStore()
    await store.initialize()
    embedder = HashDenseEmbedder(dimension=64)
    col = await store.ensure_collection("t1", "kb")

    parent_txt = "Parent full section: Anchor uses RRF k=60 followed by calibrated cross-encoder reranking."
    child1_txt = "Anchor uses RRF k=60."
    child2_txt = "Followed by calibrated cross-encoder reranking."

    parent_c = _chunk("p1", parent_txt, pos=0, is_parent=True)
    c1 = _chunk("c1", child1_txt, pos=0, parent_id="p1")
    c2 = _chunk("c2", child2_txt, pos=1, parent_id="p1")
    c1.embedding = await embedder.embed_query(child1_txt)
    c2.embedding = await embedder.embed_query(child2_txt)

    doc = DocumentRecord(
        document_id="doc1",
        tenant_id="t1",
        collection_id="kb",
        generation_id=col.active_generation_id,
        source_uri="/secret/local/path/arch.md",
        display_name="Architecture Guide",
        content_hash="h1",
        acl=ACL(visibility="public"),
    )
    await store.upsert_document_and_chunks(doc, [parent_c, c1, c2])

    reranker = LexicalCrossEncoderReranker()
    retriever = HybridRetriever(store=store, embedder=embedder, reranker=reranker)
    principal = Principal(tenant_id="t1", user_id="u1")

    results = await retriever.retrieve_and_rerank(
        tenant_id="t1",
        collection_id="kb",
        query="RRF k=60 cross-encoder reranking",
        principal=principal,
        candidates_per_arm=10,
        top_k=3,
    )
    assert len(results) >= 1
    assert 0.0 <= (results[0].calibrated_score or 0.0) <= 1.0

    ctx_builder = ContextBuilder(store=store, token_budget=1000, expand_parents=True)
    built = await ctx_builder.build(
        tenant_id="t1",
        collection_id="kb",
        principal=principal,
        scored_chunks=results,
    )
    assert "Document 1" in built.formatted_context
    assert "/secret/local/path" not in built.formatted_context
    assert "Parent full section" in built.formatted_context
    assert len(built.citations) == 1  # parent deduplicated children sharing same parent!


@pytest.mark.unit
async def test_local_reranker_breaks_relevance_ties_with_distinctive_terms() -> None:
    candidates = [
        ScoredChunk(chunk=_chunk("a", "Reset instructions.")),
        ScoredChunk(chunk=_chunk("b", "Reset your password.")),
        ScoredChunk(chunk=_chunk("z", "XZ900 troubleshooting manual.")),
    ]
    hits = await LexicalCrossEncoderReranker().rerank("XZ900 reset", candidates, top_k=1)
    assert hits[0].chunk.chunk_id == "z"


@pytest.mark.unit
async def test_oversized_parent_preserves_each_retrieved_passage() -> None:
    first = _chunk("a", "Refunds take seven days.", parent_id="p")
    second = _chunk("b", "Returns require a receipt.", parent_id="p")
    parent = _chunk("p", "Introduction. " * 80 + first.text + second.text, is_parent=True)
    store = AsyncMock(spec=InMemoryStore)
    store.get_chunks_by_ids.return_value = [parent]
    context = await ContextBuilder(store=store, token_budget=96).build(
        tenant_id="t1", collection_id="kb", principal=Principal(tenant_id="t1"),
        scored_chunks=[ScoredChunk(chunk=first), ScoredChunk(chunk=second)],
    )
    assert list(context.evidence.values()) == [first.text, second.text]
    assert [citation.excerpt for citation in context.citations] == [first.text, second.text]
    assert context.estimated_tokens == (len(context.formatted_context) + 3) // 4 <= 96


@pytest.mark.unit
@pytest.mark.parametrize(("dense", "sparse"), [(0, 1), (1, 0), (1, 1), (0, 0)])
async def test_retrieval_executes_only_enabled_arms(dense: int, sparse: int) -> None:
    store = AsyncMock(spec=InMemoryStore)
    store.search_dense.return_value = store.search_sparse.return_value = []
    embedder = AsyncMock(spec=HashDenseEmbedder)
    retriever = HybridRetriever(store=store, embedder=embedder, reranker=LexicalCrossEncoderReranker(),
                                dense_weight=dense, sparse_weight=sparse)
    await retriever.retrieve_and_rerank(tenant_id="t1", collection_id="kb", query="returns",
                                        principal=Principal(tenant_id="t1"))
    assert store.search_sparse.await_count == sparse
    assert store.search_dense.await_count == embedder.embed_query.await_count == dense
