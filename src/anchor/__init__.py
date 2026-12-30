"""Anchor standalone RAG engine package.

Zero-infra local-first hybrid RAG (SQLite FTS5 + dense cosine + RRF + CRAG),
ACL-in-query security, PII/injection gates, and automatic .env LLM routing.
"""

from __future__ import annotations

__version__ = "0.1.4"

from anchor.core.config import PipelineConfig, load_anchor_env, load_pipeline_config
from anchor.core.models import (
    ACL,
    AnswerResponse,
    AuditEvent,
    Citation,
    CollectionInfo,
    DocumentInput,
    Principal,
    SearchResponse,
)
from anchor.sdk.client import AnchorClient, AsyncAnchorClient
from anchor.sdk.engine import AnchorEngine
from anchor.sdk.simple import (
    add_text,
    add_text_async,
    answer,
    answer_async,
    ask,
    ask_async,
    compliance_report,
    delete_by_source,
    delete_by_source_async,
    delete_document,
    delete_document_async,
    delete_source,
    delete_source_async,
    enforce_source_policy,
    erase_owner_data,
    erase_owner_data_async,
    get_eval_run,
    ingest_document,
    ingest_document_async,
    ingest_text,
    ingest_text_async,
    purge_generations,
    purge_generations_async,
    register_source,
    register_source_async,
    reindex_collection,
    reindex_collection_async,
    rollback,
    rollback_async,
    run_source_sync_job,
    run_source_sync_job_async,
    save_eval_run,
    search,
    search_async,
    session,
    session_async,
    stream_answer,
    stream_answer_async,
    sync_source,
    sync_source_async,
)
from anchor.security.compliance import ComplianceFinding, ComplianceReport, evaluate_compliance

__all__ = [
    "ACL",
    "AnchorClient",
    "AnchorEngine",
    "AnswerResponse",
    "AsyncAnchorClient",
    "AuditEvent",
    "Citation",
    "CollectionInfo",
    "ComplianceFinding",
    "ComplianceReport",
    "DocumentInput",
    "PipelineConfig",
    "Principal",
    "SearchResponse",
    "__version__",
    "add_text",
    "add_text_async",
    "ask",
    "ask_async",
    "create_app",
    "evaluate_compliance",
    "load_anchor_env",
    "load_pipeline_config",
    "answer",
    "answer_async",
    "compliance_report",
    "delete_by_source",
    "delete_by_source_async",
    "delete_document",
    "delete_document_async",
    "delete_source",
    "delete_source_async",
    "enforce_source_policy",
    "erase_owner_data",
    "erase_owner_data_async",
    "get_eval_run",
    "ingest_document",
    "ingest_document_async",
    "ingest_text",
    "ingest_text_async",
    "purge_generations",
    "purge_generations_async",
    "register_source",
    "register_source_async",
    "reindex_collection",
    "reindex_collection_async",
    "rollback",
    "rollback_async",
    "run_source_sync_job",
    "run_source_sync_job_async",
    "save_eval_run",
    "search",
    "search_async",
    "session",
    "session_async",
    "stream_answer",
    "stream_answer_async",
    "sync_source",
    "sync_source_async",
]


def __getattr__(name: str) -> object:
    if name == "create_app":
        from anchor.api.app import create_app

        return create_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
