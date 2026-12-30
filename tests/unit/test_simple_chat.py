"""Integration of module-level chat helpers with the default SQLite engine."""

from pathlib import Path

import pytest

import anchor
from anchor.core.errors import ConfigError


def test_sync_chat_persists_and_updates_named_text(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    doc = anchor.add_text("The refund window is 30 days.", name="refund.txt")
    assert "30 days" in anchor.ask("What is the refund window?")
    assert anchor.add_text("The refund window is 14 days.", name="refund.txt") == doc
    reply = anchor.ask("What is the refund window?")
    assert isinstance(reply, str) and "14 days" in reply and "30 days" not in reply
    assert anchor.add_text("Service hours are 9 AM to noon.") != doc


async def test_async_chat_scopes_same_name_to_each_owner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    alice = anchor.Principal(user_id="alice")
    bob = anchor.Principal(user_id="bob")
    name = "policy.txt"
    a = await anchor.add_text_async("The locker code is amber.", name=name, principal=alice)
    b = await anchor.add_text_async("The locker code is violet.", name=name, principal=bob)
    assert a != b
    question = "What is the locker code?"
    assert "amber" in await anchor.ask_async(question, principal=alice)
    reply = await anchor.ask_async(question, principal=bob)
    assert "violet" in reply and "amber" not in reply
    with pytest.raises(RuntimeError, match="ask_async"):
        anchor.ask(question)


def test_memory_only_workspace_explains_lifecycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    Path("pipeline.yaml").write_text("store:\n  backend: memory\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="persistent index"):
        anchor.add_text("A document")


def test_session_reuses_memory_for_sync_operations() -> None:
    config = anchor.PipelineConfig()
    config.store.backend = "memory"
    with anchor.session(config):
        doc = anchor.add_text("The exchange window is 17 days.", name="policy.txt")
        query = "What is the exchange window?"
        assert anchor.search(query).results[0].chunk.document_id == doc
        assert anchor.answer(query).citations[0].document_id == doc
        assert "17 days" in "".join(anchor.stream_answer(query))
        anchor.save_eval_run("default", "trial", {"samples": 1})
        assert anchor.get_eval_run("default", "trial") == {"samples": 1}
        assert anchor.delete_document(doc, expected_owner="local-user") > 0
        assert not anchor.search(query).results
    with pytest.raises(RuntimeError, match="session"):
        anchor.get_eval_run("default", "trial")


async def test_session_reuses_memory_for_async_operations() -> None:
    config = anchor.PipelineConfig()
    config.store.backend = "memory"
    async with anchor.session_async(config):
        await anchor.add_text_async("Atlas uses a blue handle.")
        assert (await anchor.search_async("Atlas handle")).results
        assert "blue" in "".join([part async for part in anchor.stream_answer_async("Which handle does Atlas use?")])


def test_module_operation_signatures_track_the_public_engine() -> None:
    import inspect

    managed = {"initialize", "warmup", "close"}
    for name, method in inspect.getmembers(anchor.AnchorEngine, inspect.iscoroutinefunction):
        if name.startswith("_") or name in managed:
            continue
        public_name = "ingest_document" if name == "ingest" else name
        expected = list(inspect.signature(method).parameters.values())[1:]
        for suffix in ("", "_async"):
            function = getattr(anchor, public_name + suffix)
            assert list(inspect.signature(function).parameters.values()) == expected
            assert inspect.iscoroutinefunction(function) == bool(suffix)
