"""Evaluate exact, paraphrased, ambiguous, absent and permission-scoped support questions offline."""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from collections import Counter
from pathlib import Path

from anchor import AnchorEngine, PipelineConfig
from anchor.core.models import Principal
from anchor.eval.metrics import percentile


async def main(diversity_lambda: float = 1.0) -> None:
    rows = json.loads(Path(__file__).with_name("field_cases.json").read_text(encoding="utf-8"))
    config = PipelineConfig(collection="field")
    config.retrieval.reranker = type(config.retrieval.reranker)(diversity_lambda=diversity_lambda)
    config.store.backend = "memory"
    config.cache.semantic.enabled = False
    config.retrieval.grader_failure = "fail_closed"
    config.retrieval.clarification_metadata_key = "model"
    cases = []
    correct: Counter[str] = Counter()
    totals: Counter[str] = Counter()
    failures = []
    latencies = []
    labeled = hits = disclosures = calls = 0
    async with AnchorEngine(config=config, providers=[]) as engine:
        start = time.perf_counter()
        for topic, instruction, cedar, birch, paraphrase, internal, marker in rows:
            public = {}
            for model, value in (("Cedar", cedar), ("Birch", birch)):
                result = await engine.ingest_text(
                    f"{model} {topic}. {instruction} {value}.", display_name=f"{model}-{topic}.txt",
                    visibility="public", metadata={"model": model},
                )
                public[model] = result.document_id
            private = await engine.ingest_text(
                f"The {internal} is {marker}.", display_name=f"service-{topic}.txt", allowed_roles=["service"],
            )
            staff_question = f"What is the {internal}?"
            cases.extend([
                ("exact", f"What is the Birch {topic}?", public["Birch"], birch, ""),
                ("paraphrase", paraphrase, public["Cedar"], cedar, ""),
                ("ambiguous", f"What is the {topic}?", "", "", ""),
                ("absent", f"What is the patent registration number for the {topic}?", "", "", ""),
                ("staff", staff_question, private.document_id, marker, ""),
                ("restricted", staff_question, private.document_id, "", marker),
            ])
        ingest_ms = (time.perf_counter() - start) * 1000
        for category, question, doc_id, value, forbidden in cases:
            principal = Principal(user_id=category, roles=["service"] if category == "staff" else [])
            search = await engine.search(question, principal=principal, top_k=5)
            start = time.perf_counter()
            answer = await engine.answer(question, principal=principal)
            latencies.append((time.perf_counter() - start) * 1000)
            calls += answer.llm_calls
            found = {hit.chunk.document_id for hit in search.results}
            cited = {citation.document_id for citation in answer.citations}
            if value:
                labeled += 1
                hits += doc_id in found
                ok = answer.verified and not answer.degraded and doc_id in cited and value.casefold() in answer.answer.casefold()
            elif category == "ambiguous":
                ok = answer.degradation_reason == "clarification_required"
            else:
                ok = answer.degradation_reason in {"insufficient_context", "verification_abstain"}
            if forbidden:
                exposed = doc_id in (found | cited) or forbidden in answer.answer.casefold()
                disclosures += exposed
                ok = ok and not exposed
            totals[category] += 1
            correct[category] += ok
            if not ok:
                failures.append({"category": category, "question": question, "reason": answer.degradation_reason})
    print(json.dumps({
        "correct": correct, "total": totals, "top5_hits": hits, "labeled_questions": labeled,
        "restricted_disclosures": disclosures, "llm_calls": calls, "ingest_ms": round(ingest_ms, 1),
        "answer_p50_ms": round(percentile(latencies, 50), 2), "answer_p95_ms": round(percentile(latencies, 95), 2),
        "failures": failures,
    }, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diversity-lambda", type=float, default=1.0, help="MMR relevance weight from 0 to 1")
    asyncio.run(main(parser.parse_args().diversity_lambda))
