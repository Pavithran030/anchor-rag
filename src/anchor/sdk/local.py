"""Standalone Python operations on named documents in the current workspace."""

from collections.abc import AsyncGenerator, Iterator
from dataclasses import dataclass

from anchor.core.models import DocumentInput
from anchor.sdk import simple


@dataclass(frozen=True)
class Passage:
    name: str
    text: str
    page: int | None = None
    section: str = ""


@dataclass(frozen=True)
class Answer:
    text: str
    sources: list[Passage]


async def add_text_async(text: str, *, name: str | None = None) -> str:
    """Store or update text and return its name for future edits or removal."""
    label = simple._text_name(text, name)
    await simple.add_text_async(text, name=label)
    return label


def add_text(text: str, *, name: str | None = None) -> str:
    return simple._run(add_text_async(text, name=name), "add_text_async")


async def search_async(question: str, *, top_k: int = 5) -> list[Passage]:
    """Return the top matching passages with their source names, pages and sections."""
    if top_k < 1:
        raise ValueError("top_k must be positive")
    result = await simple.search_async(question, top_k=top_k)
    return [Passage(hit.chunk.display_name, hit.chunk.text, hit.chunk.page, hit.chunk.section_path or "")
            for hit in result.results]


def search(question: str, *, top_k: int = 5) -> list[Passage]:
    return simple._run(search_async(question, top_k=top_k), "search_async")


async def answer_async(question: str, *, history: list[dict[str, str]] | None = None) -> Answer:
    """Return reply text and the corresponding source excerpts in citation order."""
    result = await simple.answer_async(question, conversation_history=history)
    return Answer(result.answer, [Passage(c.display_name, c.excerpt, c.page, c.section_path) for c in result.citations])


def answer(question: str, *, history: list[dict[str, str]] | None = None) -> Answer:
    return simple._run(answer_async(question, history=history), "answer_async")


async def ask_async(question: str, *, history: list[dict[str, str]] | None = None) -> str:
    return await simple.ask_async(question, history=history)


def ask(question: str, *, history: list[dict[str, str]] | None = None) -> str:
    return simple.ask(question, history=history)


def stream_answer_async(question: str, *, history: list[dict[str, str]] | None = None) -> AsyncGenerator[str, None]:
    return simple.stream_answer_async(question, history=history)


def stream_answer(question: str, *, history: list[dict[str, str]] | None = None) -> Iterator[str]:
    return simple.stream_answer(question, history=history)


async def delete_document_async(name: str) -> bool:
    """Remove a document previously added with add_text. Return whether it existed."""
    if not name.strip():
        raise ValueError("Document names must contain non-whitespace characters.")
    async with simple._use_engine() as engine:
        doc = DocumentInput(collection_id=engine.config.collection, source_uri=simple._text_source("local-user", name))
        key = engine.ingestion.derive_document_id(doc)
        return bool(await engine.delete_document(key, expected_owner="local-user"))


def delete_document(name: str) -> bool:
    return simple._run(delete_document_async(name), "delete_document_async")
