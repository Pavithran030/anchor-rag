# Where the research report extends Anchor

**Anchor already implements most of the report’s baseline.** The substantial additions change the evidence Anchor can find: diagrams and tables with visual locations, facts reached through a second evidence-dependent lookup, and themes spanning an entire collection. The proof of concept (PoC) described in the report mainly changes the default models and deployment. Its two reported tests cover fusion and metric calculations. The report leaves its end-to-end Qwen3/Qdrant benchmark unrun, so it establishes no measured quality, speed or cost advantage over Anchor. This comparison covers the supplied Markdown and the current Anchor working tree, including the local module-level chat functions and opt-in MMR reranking. [Research report](<../deep-research-report (1).md>) · [Anchor README](../README.md)

## Eight approaches would change retrieval or generation

| Approach in the report | What it would add to Anchor |
| --- | --- |
| HyDE | Embed a hypothetical answer to locate real supporting passages. Only retrieved documents supply evidence. Anchor currently rewrites the search question. [Rewriter](../src/anchor/control/rewriter.py) |
| Evidence-dependent multi-hop retrieval (IRCoT) | Let the first result determine the next lookup. For example, find an affected product’s component, then look up that component’s recall notice. Anchor’s agentic lane determines its subqueries before searching. [Agentic runner](../src/anchor/control/agentic.py) |
| RAPTOR | Index recursive clusters and summaries so a question can retrieve a whole-document theme as well as a leaf passage. Current parent and sibling expansion follows the document’s original structure. [Context builder](../src/anchor/retrieve/context.py) |
| GraphRAG | Extract entities and relationships and summarize graph communities for collection-wide questions. The current index retrieves passages. [Hybrid retriever](../src/anchor/retrieve/hybrid.py) |
| Learned sparse retrieval | Use SPLADE or the sparse output of BGE-M3 to learn weighted vocabulary expansions. Today the sparse arm searches lexical postings. [Embedded store](../src/anchor/store/embedded.py) |
| Token-level late interaction | Score query tokens against document-token vectors, as in ColBERT. Anchor’s dense contract currently produces one vector per input. [Embedders](../src/anchor/retrieve/embedders.py) |
| Whole-corpus long-context baseline | Compare retrieval against supplying the complete **authorized** corpus for a small collection. Anchor’s existing no-retrieval lane serves a different purpose. [Controller](../src/anchor/control/state_machine.py) |
| Formal Self-RAG | Use a model trained to emit reflection signals about retrieval and support. Anchor already implements runtime grading, corrective retries, and citation checks. The report mentions formal Self-RAG as a research direction. [Controller](../src/anchor/control/state_machine.py) |

## Ingestion changes would preserve more evidence

| Report direction | Existing capability and difference |
| --- | --- |
| Layout-aware and visual ingestion | Anchor already parses office documents, handles headings and tables, and supports PDF extraction with an OCR callback. Docling, Unstructured or Tika adapters, routing handwritten or diagram-heavy pages to a vision-language model, retrieving visual evidence, and citing a figure or page region would extend that pipeline. [Parsers](../src/anchor/ingest/parsers.py) · [Citation model](../src/anchor/core/models.py) |
| Token-based chunk budgets | The report suggests roughly 300–800 tokens per retrieval child. Anchor uses character lengths, with default targets of 800 characters per child and 2,000 per parent. These units yield different passage boundaries. [Chunkers](../src/anchor/ingest/chunkers.py) · [Configuration](../src/anchor/core/config.py) |
| Whole-document contextual prefixes | Anchor already contextualizes chunks using the title, section, a short gist from the first segment, and a chunk excerpt. Giving the contextualizer the full document would let later sections influence the indexed description. [Contextualizer](../src/anchor/ingest/contextualizer.py) · [Ingestion pipeline](../src/anchor/ingest/pipeline.py) |
| Queryable parser and embedding revisions | Anchor already tracks document and chunk identity, source, hashes and index generations, and includes embedding model information in a fingerprint. The addition is explicit parser and model revision metadata on each passage for tracing and selective rebuilding. [Data models](../src/anchor/core/models.py) · [Ingestion pipeline](../src/anchor/ingest/pipeline.py) |

## The PoC chooses different defaults

| Decision | Report’s proposed PoC | Current Anchor |
| --- | --- | --- |
| Local runtime | Qdrant service, standalone BM25, Qwen3-Embedding-0.6B | SQLite FTS5 and cosine search with a zero-download hash embedder by default. Qdrant is optional and retains SQLite for sparse search and records. [Qdrant store](../src/anchor/store/qdrant.py) · [Embedders](../src/anchor/retrieve/embedders.py) |
| Ranking | Start with 20 results per arm, RRF at 60, 4–10 final passages and optional Qwen3 reranking | Anchor already uses RRF at 60, local lexical reranking, optional neural or hosted rerankers, and lane-specific limits. The working tree also offers MMR. Qwen, BGE and E5 require model-specific compatibility and quality checks. [Configuration](../src/anchor/core/config.py) · [Rerankers](../src/anchor/retrieve/rerankers.py) |
| Query control | Begin with a simple baseline and introduce rewriting or decomposition after measuring failure | Anchor already chooses retrieval lanes, can rewrite weak queries, and can opt into bounded decomposition. A trained complexity classifier is a further variation. [Router](../src/anchor/retrieve/router.py) · [Controller](../src/anchor/control/state_machine.py) |
| Scaling | Explore native Qdrant sparse/multistage search, quantization, sharding, strict tenant filters and approximate indexes; survey Elasticsearch/OpenSearch, Weaviate, Milvus/Zilliz and Pinecone | These are deployment options discussed in the report. Anchor provides embedded, memory, PostgreSQL and Qdrant backends. Native pgvector currently ranks the ACL-eligible vectors by exact distance, so any ANN experiment needs a restricted-user recall test. [Store factory](../src/anchor/sdk/engine.py) · [PostgreSQL store](../src/anchor/store/postgres.py) |

The report’s hybrid search, rank fusion, reranking, parent expansion, evidence-backed or extractive answers, abstention, ACL-aware retrieval, scoped caching, tracing and direct Python integration all overlap with existing Anchor functionality. Its sample FastAPI service also covers a narrower interface than Anchor’s SDK, streaming API, CLI and MCP server. [Anchor README](../README.md) · [Research report](<../deep-research-report (1).md>)

## Evaluation and operations would need new evidence

| Proposed change | Difference from Anchor today |
| --- | --- |
| Domain gold set and controlled comparisons | The report calls for at least 100 domain questions with human-verified evidence, covering multi-document, contradictory, long-document and unanswerable cases. Anchor ships a synthetic 45/15 calibration split and a separate 60-question support benchmark. An informative comparison would run identical questions, permissions and labels across BM25-only, dense-only, hybrid and reranked variants. [Calibration pilot](../examples/calibration/run.py) · [Support benchmark](../examples/calibration/field_eval.py) |
| Claim support and abstention precision | Anchor already measures retrieval rankings, citation overlap, estimated faithfulness, and answer/clarify/abstain behavior. The additions include human-calibrated claim support and the fraction of **all refusals** that were warranted. The report’s Recall@10 ≥ 0.90, citation precision ≥ 0.95 and retrieval p95 ≤ 300 ms are proposed acceptance criteria. [Evaluation runner](../src/anchor/eval/runner.py) · [Research report](<../deep-research-report (1).md>) |
| Cost and capacity accounting | Beyond timing, call counts, cold/warm benchmarks and Python allocation measurements, the report calls for prompt/completion tokens, monetary cost, hardware utilization, index size and ingestion freshness. [Telemetry](../src/anchor/core/telemetry.py) · [Latency benchmark](../examples/calibration/latency.py) |
| Deployment maturity | End-user SSO, tested backup/restore, autoscaling, canary releases, and deployment-specific service objectives extend Anchor’s authentication, rate limiting, generation rollback, audit logs and release workflow. These are operational projects with their own acceptance tests. [Security](../SECURITY.md) · [Deployment](../README.md) · [Release workflow](../.github/workflows/release.yml) |

For feature selection, the report’s most useful distinction is **which failure a change addresses**. A missing fact in a diagram points to ingestion. A question that needs an unknown entity from an earlier result points to multi-hop retrieval. A correct passage that the answer misstates points to verification and evaluation. Those three failures can look identical in a chat UI and require different engineering work.
