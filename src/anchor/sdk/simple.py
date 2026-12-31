"""Function-based access to a persistent Anchor index."""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import AsyncGenerator, AsyncIterator, Callable, Coroutine, Iterator
from contextlib import aclosing, asynccontextmanager, contextmanager, nullcontext
from contextvars import ContextVar, copy_context
from functools import wraps
from inspect import signature
from pathlib import Path
from typing import Any, Concatenate, ParamSpec, TypeVar
from urllib.parse import quote

from anchor.core.config import PipelineConfig, load_anchor_env, load_pipeline_config
from anchor.core.errors import ConfigError
from anchor.core.models import Principal
from anchor.sdk.engine import AnchorEngine

_T = TypeVar("_T")
_P = ParamSpec("_P")
_active: ContextVar[AnchorEngine | None] = ContextVar("anchor_session", default=None)
_runner: ContextVar[asyncio.Runner | None] = ContextVar("anchor_runner", default=None)


def _engine(*, persistent: bool = True, config: PipelineConfig | None = None) -> AnchorEngine:
    load_anchor_env()
    path = Path("pipeline.yaml")
    if config is None:
        config = load_pipeline_config(path) if path.is_file() else PipelineConfig()
    if persistent and (config.store.backend == "memory" or (config.store.backend == "qdrant" and config.store.url == ":memory:")):
        raise ConfigError("Module-level chat functions need a persistent index. For an in-memory index, reuse an AnchorEngine.")
    return AnchorEngine(config=config)


@asynccontextmanager
async def _use_engine() -> AsyncIterator[AnchorEngine]:
    engine = _active.get()
    if engine is not None:
        yield engine
    else:
        async with _engine() as engine:
            yield engine


@asynccontextmanager
async def session_async(config: PipelineConfig | None = None) -> AsyncIterator[AnchorEngine]:
    """Reuse one engine for module functions in this async context."""
    async with _engine(persistent=False, config=config) as engine:
        token = _active.set(engine)
        try:
            yield engine
        finally:
            _active.reset(token)


@contextmanager
def session(config: PipelineConfig | None = None) -> Iterator[None]:
    """Reuse an engine and event loop for a block of synchronous module calls."""
    _check_sync("session_async")
    with asyncio.Runner() as runner:
        engine = _engine(persistent=False, config=config)
        runner.run(engine.__aenter__())
        token = _active.set(engine)
        run_token = _runner.set(runner)
        try:
            yield
        finally:
            _runner.reset(run_token)
            _active.reset(token)
            runner.run(engine.close())


def _check_sync(async_name: str) -> None:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return
    raise RuntimeError(f"An event loop is running. Use anchor.{async_name}(...) here.")


def _run(task: Coroutine[Any, Any, _T], async_name: str) -> _T:
    try:
        _check_sync(async_name)
    except RuntimeError:
        task.close()
        raise
    runner = _runner.get()
    if runner is not None:
        return runner.run(task, context=copy_context())
    return asyncio.run(task)


def _text_name(text: str, name: str | None) -> str:
    if not text.strip() or (name is not None and not name.strip()):
        raise ValueError("Text and supplied document names must contain non-whitespace characters.")
    return name or hashlib.sha256(text.encode()).hexdigest() + ".txt"


def _text_source(owner: str, name: str) -> str:
    return f"chat://{quote(owner, safe='')}/{quote(name, safe='')}"


async def add_text_async(text: str, *, name: str | None = None, principal: Principal | None = None) -> str:
    """Index text for its owner and return the document ID. Reuse a name to update a document."""
    caller = principal or Principal(user_id="local-user")
    label = _text_name(text, name)
    source = _text_source(caller.user_id, label)
    async with _use_engine() as engine:
        result = await engine.ingest_text(text, display_name=label, source_uri=source,
                                          tenant_id=caller.tenant_id, owner_id=caller.user_id)
        return result.document_id


def add_text(text: str, *, name: str | None = None, principal: Principal | None = None) -> str:
    """Store a document in the local workspace for later questions. Return its ID."""
    return _run(add_text_async(text, name=name, principal=principal), "add_text_async")


async def ask_async(question: str, *, history: list[dict[str, str]] | None = None,
                    principal: Principal | None = None) -> str:
    """Answer a chat message using the caller's accessible documents and optional chat history."""
    if not question.strip():
        raise ValueError("The question must contain non-whitespace characters.")
    async with _use_engine() as engine:
        response = await engine.answer(question, principal=principal, conversation_history=history)
        return response.answer


def ask(question: str, *, history: list[dict[str, str]] | None = None,
        principal: Principal | None = None) -> str:
    """Return the reply text ready to display in a chat application."""
    return _run(ask_async(question, history=history, principal=principal), "ask_async")


def _operation(method: Callable[Concatenate[AnchorEngine, _P], Coroutine[Any, Any, _T]]) -> tuple[
    Callable[_P, _T], Callable[_P, Coroutine[Any, Any, _T]]
]:
    """Expose an SDK coroutine with its bound parameters in Python help and type checkers."""
    @wraps(method)
    async def asynchronous(*args: _P.args, **kwargs: _P.kwargs) -> _T:
        async with _use_engine() as engine:
            return await method(engine, *args, **kwargs)

    @wraps(method)
    def synchronous(*args: _P.args, **kwargs: _P.kwargs) -> _T:
        return _run(asynchronous(*args, **kwargs), asynchronous.__name__)

    sig = signature(method)
    bound = sig.replace(parameters=list(sig.parameters.values())[1:])
    for fn in (synchronous, asynchronous):
        fn.__signature__ = bound  # type: ignore[union-attr]
    asynchronous.__name__ += "_async"
    return synchronous, asynchronous


search, search_async = _operation(AnchorEngine.search)
answer, answer_async = _operation(AnchorEngine.answer)
ingest_document, ingest_document_async = _operation(AnchorEngine.ingest)
ingest_document_async.__name__ = "ingest_document_async"
ingest_text, ingest_text_async = _operation(AnchorEngine.ingest_text)
delete_document, delete_document_async = _operation(AnchorEngine.delete_document)
delete_by_source, delete_by_source_async = _operation(AnchorEngine.delete_by_source)
erase_owner_data, erase_owner_data_async = _operation(AnchorEngine.erase_owner_data)
register_source, register_source_async = _operation(AnchorEngine.register_source)
delete_source, delete_source_async = _operation(AnchorEngine.delete_source)
sync_source, sync_source_async = _operation(AnchorEngine.sync_source)
run_source_sync_job, run_source_sync_job_async = _operation(AnchorEngine.run_source_sync_job)
reindex_collection, reindex_collection_async = _operation(AnchorEngine.reindex_collection)
purge_generations, purge_generations_async = _operation(AnchorEngine.purge_generations)
rollback, rollback_async = _operation(AnchorEngine.rollback)


def _session_method(method: Callable[Concatenate[AnchorEngine, _P], _T]) -> Callable[_P, _T]:
    @wraps(method)
    def call(*args: _P.args, **kwargs: _P.kwargs) -> _T:
        engine = _active.get()
        if engine is None:
            raise RuntimeError(f"Use anchor.{method.__name__} inside anchor.session() or anchor.session_async().")
        return method(engine, *args, **kwargs)
    sig = signature(method)
    call.__signature__ = sig.replace(parameters=list(sig.parameters.values())[1:])  # type: ignore[attr-defined]
    return call


save_eval_run = _session_method(AnchorEngine.save_eval_run)
get_eval_run = _session_method(AnchorEngine.get_eval_run)
enforce_source_policy = _session_method(AnchorEngine.enforce_source_policy)
compliance_report = _session_method(AnchorEngine.compliance_report)


async def stream_answer_async(question: str, *, principal: Principal | None = None,
                              history: list[dict[str, str]] | None = None) -> AsyncGenerator[str, None]:
    """Yield chat reply text using the engine's streaming and verification policy."""
    async with _use_engine() as engine, aclosing(engine.stream_answer(
        question, principal=principal, conversation_history=history,
    )) as events:
        async for event, data in events:
            if event == "token":
                yield str(data["text"])


def stream_answer(question: str, *, principal: Principal | None = None,
                  history: list[dict[str, str]] | None = None) -> Iterator[str]:
    """Iterate over reply text synchronously."""
    _check_sync("stream_answer_async")
    existing = _runner.get()
    with nullcontext(existing) if existing is not None else asyncio.Runner() as runner:
        context = copy_context()
        stream = stream_answer_async(question, principal=principal, history=history)
        try:
            while True:
                try:
                    token = runner.run(anext(stream), context=context)
                except StopAsyncIteration:
                    break
                yield token
        finally:
            runner.run(stream.aclose(), context=context)
