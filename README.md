# Anchor RAG

Anchor is a local-first retrieval-augmented generation (RAG) engine for Python. It combines keyword and vector search, applies document permissions during retrieval, and answers with citations or declines when it cannot find enough evidence.

Start with a persistent local Qdrant vector index and no model API key. Use Anchor as a Python library, from the command line, or through its HTTP and MCP servers. The project is in beta.

## Install

Requires Python 3.11 or later. The distribution is named `anchor-rag`. The Python import and CLI command are both `anchor`.

```bash
python -m pip install anchor-rag
```

## Add document chat to a Python app

Index the text once, then call `anchor.ask()` whenever the user sends a message.

```python
import anchor

anchor.add_text("Customers can request a refund within 30 days of purchase.", name="refund-policy.txt")
reply = anchor.ask("How long do I have to request a refund?")
print(reply)
```

`reply` is a Python string. Display it as the assistant message in your existing chat UI. For follow-up questions, pass earlier turns from the same conversation as `history`. Your application owns that history. A runnable [terminal chat example](https://github.com/Pavithran030/anchor-rag/blob/main/examples/chat.py) shows the complete loop.

```python
history = [
    {"role": "user", "content": "How long do I have to request a refund?"},
    {"role": "assistant", "content": reply},
]
reply = anchor.ask("When does that period start?", history=history)
```

The functions open the workspace index for each call. By default, Qdrant stores the vector index in `.anchor_data/qdrant/`. SQLite in the same workspace stores document records and the FTS5 keyword index. Reuse a document name to update its contents. An existing `pipeline.yaml` supplies workspace configuration. Without a configured model, Anchor can return cited excerpts.

For several calls, use a session to open the index once. The same module functions work inside the session.

```python
import anchor

with anchor.session():
    anchor.add_text("Refunds are available for 30 days.", name="refunds.txt")
    for text in anchor.stream_answer("How long is the refund window?"):
        print(text, end="", flush=True)
```

### Work with named documents

The standalone interface uses one local workspace. Give each document a name, such as a filename. Calling `add_text` again with that name replaces its contents. If you omit the name, keep the generated name returned by `add_text`.

```python
for passage in anchor.search("refund window", top_k=3):
    print(passage.name, passage.text)

answer = anchor.answer("When can I request a refund?")
for source in answer.sources:
    print(source.name, source.page)

anchor.delete_document("refunds.txt")
```

Use the corresponding `_async` functions in an async app. For instance, `await anchor.ask_async(message, history=history)` returns the reply text. A session reuses the index across calls.

### Migrating from the scoped SDK

The standalone `add_text` returns the document name, `search` returns a list of passages, `answer` returns an object with `text` and `sources`, and `delete_document` accepts the name used with `add_text`. Existing documents added by the default local user retain their names in the same workspace.

Applications that already pass principals, use stored document IDs, or need raw SDK responses can use `import anchor.advanced as rag` and call the previous functions through `rag`. Index administration and registered-source operations also live there. Use the scoped SDK for an authenticated multi-user service.

## CLI and web console

For a persistent local index and web console, run the following in a new project directory.

```bash
anchor init
python -c "from pathlib import Path; Path('policy.txt').write_text('Customers can request a refund within 30 days of purchase.', encoding='utf-8')"
anchor ingest policy.txt
anchor serve
```

Open the [web console](http://127.0.0.1:8000/) or the [interactive API docs](http://127.0.0.1:8000/docs). In the same workspace, use `anchor ask "What is the refund window?"` to query the local index from the CLI or `anchor mcp` to start the stdio MCP server.

## Features

- **Hybrid retrieval** combines BM25 keyword search and vector similarity with reciprocal rank fusion and reranking.
- **Access control** applies tenant and document permissions before results reach the reranker or model when ACL enforcement is enabled.
- **Grounded answers** cite retrieved evidence. The pipeline can retry weak retrieval with a rewritten query and decline when evidence remains insufficient.
- **Provider policy** restricts which model providers a collection can use. Configure Gemini, Groq, OpenAI-compatible APIs, Anthropic, or Ollama, or use the built-in extractive fallback.
- **Ingestion and evaluation** cover formats such as Markdown, HTML, PDF, and Office documents. Evaluation and AutoTune help measure and adjust retrieval and answer behavior.
- **Interfaces** include an async Python SDK, CLI, REST API, server-sent events, an OpenAI-compatible chat endpoint, and MCP.

## Configuration and deployment

Qdrant runs in-process by default. An existing workspace with `store.backend: embedded` keeps its SQLite vector backend. To switch it, set `backend: qdrant` under `store` and keep the same `data_dir`. On first open Anchor builds the Qdrant collection from stored embeddings.

Local Qdrant requires exclusive access to its directory. For concurrent handlers, share an open async engine or session. For multiple processes accessing vectors, configure a running Qdrant server:

```yaml
store:
  backend: qdrant
  url: http://localhost:6333
```

When overlapping documents crowd the search results, enable **maximal marginal relevance (MMR)** in `pipeline.yaml`. Anchor keeps the highest-ranked passage, then selects passages using their relevance rank and word overlap with the evidence already selected. It considers up to three times the requested result count from the permission-filtered pool. The setting applies to both search and answer retrieval. [Original MMR paper](https://doi.org/10.1145/290941.291025)

```yaml
retrieval:
  reranker:
    diversity_lambda: 0.65
```

The default weight of `1.0` preserves relevance ranking. Lower values favor different passages. To compare on the included support questions, run `python examples/calibration/field_eval.py` with and without `--diversity-lambda 0.65`.

`anchor init` creates `pipeline.yaml` and a local data directory. To enable model generation, configure a provider in the YAML file or start with the [example environment file](https://github.com/Pavithran030/anchor-rag/blob/main/.env.example). The server defaults to loopback for local development. Before exposing it to a network, configure API keys or JWT authentication and use `anchor serve --require-auth`. Operator endpoints use a separate `X-Admin-Key`.

The default setup needs no external database. Install an extra and configure the associated backend when needed.

| Extra | Adds |
| --- | --- |
| `postgres` | PostgreSQL storage with pgvector support |
| `qdrant` | Compatibility extra. The base install includes Qdrant. |
| `redis` | Redis semantic cache |
| `local-ml` | Local sentence-transformer embeddings and cross-encoder reranking |
| `all` | PostgreSQL, Qdrant, and Redis extras |
| `pdf-agpl` | Optional PyMuPDF support for scanned PDF rendering, subject to its AGPL or commercial license |

For example, install PostgreSQL support with `python -m pip install "anchor-rag[postgres]"`. Run one API worker per deployment because jobs, source registrations, audit records, and rate limits depend on local state.

With ACL enforcement enabled, retrieval limits apply to eligible passages. Native pgvector ranks the scoped vectors by exact cosine distance. An ACL-only update changes document and passage permissions across stored generations without re-embedding. Cache keys include the caller's access scope, the index generation, and the collection version, so a revoked caller cannot reuse a cached answer on a subsequent request.

## Evaluate refusals and clarification

From the source checkout, run the [offline calibration pilot](https://github.com/Pavithran030/anchor-rag/tree/main/examples/calibration) with `uv run python -m examples.calibration.run`. It tunes on 45 synthetic questions and reports outcomes for 15 held-back questions. Reports distinguish unsupported answers, unnecessary refusals, clarification requests, and provider failures.

To ask a clarifying question for versioned or otherwise similar content, tag documents with a shared metadata key and different values, such as `plan: Standard` and `plan: Premium`. Enable the matching key in `pipeline.yaml`.

```yaml
retrieval:
  clarification_metadata_key: plan
  clarification_question: Which plan do you mean?
```

Anchor asks only when multiple matching values appear in strong, authorized evidence and the user has not named a matching value. Pass the original question in conversation history when submitting the user's answer.

## Project links

- [Source and issue tracker](https://github.com/Pavithran030/anchor-rag)
- [Changelog](https://github.com/Pavithran030/anchor-rag/blob/main/CHANGELOG.md)
- [Security and vulnerability reporting](https://github.com/Pavithran030/anchor-rag/blob/main/SECURITY.md)
- [Privacy, data policies, and erasure](https://github.com/Pavithran030/anchor-rag/blob/main/PRIVACY.md)
- [Contributing](https://github.com/Pavithran030/anchor-rag/blob/main/CONTRIBUTING.md)
- [Apache 2.0 license](https://github.com/Pavithran030/anchor-rag/blob/main/LICENSE) and [third-party notices](https://github.com/Pavithran030/anchor-rag/blob/main/THIRD_PARTY_LICENSES.md)
