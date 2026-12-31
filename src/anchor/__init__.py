"""Anchor standalone RAG engine package.

Zero-infra local-first hybrid RAG (SQLite FTS5 + dense cosine + RRF + CRAG),
ACL-in-query security, PII/injection gates, and automatic .env LLM routing.
"""

from __future__ import annotations

__version__ = "0.1.4"

from anchor import advanced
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
from anchor.sdk.local import (
    Answer,
    Passage,
    add_text,
    add_text_async,
    answer,
    answer_async,
    ask,
    ask_async,
    delete_document,
    delete_document_async,
    search,
    search_async,
    stream_answer,
    stream_answer_async,
)
from anchor.sdk.simple import session, session_async
from anchor.security.compliance import ComplianceFinding, ComplianceReport, evaluate_compliance

__all__ = [
    "ACL",
    "AnchorClient",
    "AnchorEngine",
    "Answer",
    "AnswerResponse",
    "AsyncAnchorClient",
    "AuditEvent",
    "Citation",
    "CollectionInfo",
    "ComplianceFinding",
    "ComplianceReport",
    "DocumentInput",
    "Passage",
    "PipelineConfig",
    "Principal",
    "SearchResponse",
    "__version__",
    "add_text",
    "add_text_async",
    "advanced",
    "answer",
    "answer_async",
    "ask",
    "ask_async",
    "create_app",
    "delete_document",
    "delete_document_async",
    "evaluate_compliance",
    "load_anchor_env",
    "load_pipeline_config",
    "search",
    "search_async",
    "session",
    "session_async",
    "stream_answer",
    "stream_answer_async",
]


def __getattr__(name: str) -> object:
    if name == "create_app":
        from anchor.api.app import create_app

        return create_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
