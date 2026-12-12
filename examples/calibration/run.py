"""Run the offline calibration pilot from the repository root."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from anchor import AnchorEngine, PipelineConfig
from anchor.eval.runner import EvalItem, EvalReport, evaluate_engine

THRESHOLDS = (0.35, 0.45, 0.55, 0.65, 0.75)
VARIANTS = ("Standard", "Premium")
HELD_BACK_TOPICS = {2, 6, 10, 14, 18}


def prepare_cases(topics: list[list[str]]) -> tuple[list[EvalItem], list[EvalItem]]:
    tuning, holdout = [], []
    for index, (topic, standard, _, absent) in enumerate(topics):
        split = holdout if index in HELD_BACK_TOPICS else tuning
        split.extend([
            EvalItem(
                id=f"{index}-answer", question=f"What is the {topic} for Standard?",
                expected_behavior="answer", expected_answer=standard,
                relevant_doc_ids=[f"{index}-standard"], required_terms=[topic, "Standard"],
            ),
            EvalItem(
                id=f"{index}-clarify", question=f"What is the {topic}?",
                expected_behavior="clarify", clarification_question="Which plan do you mean?",
                rationale="The value depends on the plan.",
            ),
            EvalItem(
                id=f"{index}-abstain", question=f"Where can I find the {absent}?",
                expected_behavior="abstain", unanswerable=True,
                rationale="The collection does not contain that information.",
            ),
        ])
    assert len(tuning) == 45 and len(holdout) == 15
    return tuning, holdout


def summarize(report: EvalReport) -> dict[str, Any]:
    counts = report.by_expected_behavior
    yes, no, ambiguous = counts["answer"], counts["abstain"], counts["clarify"]
    return {
        "outcomes": {label: bucket.model_dump() for label, bucket in counts.items()},
        "unsupported_answers": {"count": sum(bucket.unsupported_answers for bucket in counts.values()), "total": report.total_queries},
        "unnecessary_refusals": {"count": yes.abstained, "total": yes.total},
        "clarifications": {"count": ambiguous.clarified, "total": ambiguous.total},
        "correct_actions": yes.answered - yes.unsupported_answers + no.abstained + ambiguous.clarified,
    }


async def main() -> None:
    dataset = json.loads(Path(__file__).with_name("pilot.json").read_text(encoding="utf-8"))
    topics = dataset["topics"]
    collection = dataset["collection"]
    training, holdout = prepare_cases(topics)
    config = PipelineConfig(collection=collection)
    config.store.backend = "memory"
    config.cache.semantic.enabled = False
    config.retrieval.grader_failure = "fail_closed"
    config.retrieval.clarification_metadata_key = "plan"
    config.retrieval.clarification_question = "Which plan do you mean?"

    async with AnchorEngine(config=config, providers=[]) as engine:
        for index, (topic, standard, premium, _) in enumerate(topics):
            for variant, detail in zip(VARIANTS, (standard, premium), strict=True):
                await engine.ingest_text(
                    f"The {topic} for the {variant} plan is {detail}.",
                    display_name=f"topic-{index}-{variant.lower()}.txt",
                    visibility="public", metadata={"plan": variant},
                )
        # The SDK derives IDs from the file URI; resolve them after ingestion.
        records = await engine.store.list_documents("default", collection)
        doc_ids = {
            record.display_name.removeprefix("topic-").removesuffix(".txt"): record.document_id
            for record in records
        }
        for item in training + holdout:
            item.relevant_doc_ids = [doc_ids[key] for key in item.relevant_doc_ids]

        tuning_results = []
        for threshold in THRESHOLDS:
            config.retrieval.confidence_threshold = threshold
            report = await evaluate_engine(engine=engine, items=training, collection_id=collection)
            tuning_results.append({"threshold": threshold, **summarize(report)})
        best = max(tuning_results, key=lambda row: (
            row["correct_actions"], -row["unsupported_answers"]["count"], row["threshold"],
        ))
        config.retrieval.confidence_threshold = best["threshold"]
        final = await evaluate_engine(engine=engine, items=holdout, collection_id=collection)

    print(json.dumps({
        "dataset_version": dataset["version"], "collection": collection,
        "selected_threshold": best["threshold"], "tuning": tuning_results,
        "holdout": {**summarize(final), "rewrite_diagnostics": final.rewrite_diagnostics},
    }, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
