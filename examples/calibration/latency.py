"""Measure SQLite indexing, retrieval and cold/warm answers using a local stub generator."""

from __future__ import annotations

import asyncio
import json
import tempfile
import time
import tracemalloc

from anchor import AnchorEngine, PipelineConfig
from anchor.eval.metrics import percentile
from anchor.generate.providers import StaticTestProvider


async def measure(size: int) -> dict:
    config = PipelineConfig(collection="bench")
    config.store.backend = "embedded"
    provider = StaticTestProvider(handler=lambda *args, **kwargs: "Inspect the intake filter [Document 1].")
    samples: dict[str, list[float]] = {"search": [], "cold_answer": [], "warm_answer": []}
    calls = 0
    with tempfile.TemporaryDirectory() as directory:
        config.store.data_dir = directory
        async with AnchorEngine(config=config, providers=[provider]) as engine:
            tracemalloc.start()
            try:
                start = time.perf_counter()
                for index in range(size):
                    await engine.ingest_text(f"Service code MX-{index}: inspect the intake filter.",
                                             display_name=f"service-{index}.txt", visibility="public")
                index_seconds = time.perf_counter() - start
                _, peak_bytes = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            for index in range(20):
                question = f"What should I inspect for service code MX-{index}?"
                await engine.cache.invalidate_collection("default", "bench")
                start = time.perf_counter()
                await engine.search(question)
                samples["search"].append((time.perf_counter() - start) * 1000)
                for label in ("cold_answer", "warm_answer"):
                    start = time.perf_counter()
                    result = await engine.answer(question)
                    samples[label].append((time.perf_counter() - start) * 1000)
                    if result.cache_hit != (label == "warm_answer") or not result.verified:
                        raise RuntimeError(f"Unexpected cache or verification outcome for {label}")
                    calls += result.llm_calls
    return {"documents": size, "index_seconds_with_tracing": round(index_seconds, 2),
            "peak_python_indexing_mib": round(peak_bytes / (1024 ** 2), 2), "stub_calls": calls,
            "latency_ms": {key: {"p50": round(percentile(values, 50), 2), "p95": round(percentile(values, 95), 2)}
                           for key, values in samples.items()}}


async def main() -> None:
    print(json.dumps([await measure(size) for size in (50, 500)], indent=2))


if __name__ == "__main__":
    asyncio.run(main())
