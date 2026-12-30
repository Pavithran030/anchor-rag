# Retrieval-Augmented Generation Research and Project-Ready PoC

## Executive assessment

**Research date:** December 30, 2026. Because no domain, budget, corpus size, or existing infrastructure was specified, this research assumes a **domain-agnostic document question-answering system**, with a Python/open-source-first local deployment and optional hosted LLMs.

The strongest general-purpose production pattern is no longer the early “chunk → embed → top-k vector search → LLM” implementation. The practical architecture is a modular retrieval system with reliable parsing, structure-aware chunks and metadata, hybrid lexical+dense retrieval, rank fusion, optional reranking, evidence expansion, citations, explicit abstention, ACL-aware retrieval, observability, and continuous evaluation. The original RAG work established the combination of parametric model memory and externally retrieved non-parametric memory; DPR established learned dual-encoder dense passage retrieval; later BEIR results showed that BM25 remains an unusually robust baseline and that late-interaction/reranking approaches can provide higher zero-shot quality at greater computational cost. citeturn203284academia0turn203284academia1turn131907academia5

For a new project, I recommend **hybrid retrieval as the baseline rather than dense-only retrieval**. Dense embeddings handle semantic paraphrases and concept similarity, whereas lexical retrieval is particularly valuable for identifiers, names, model numbers, error codes, acronyms, and exact terminology. Modern search systems increasingly expose this pattern directly: Qdrant supports dense, sparse and BM25-style hybrid/multi-stage queries; Weaviate combines vector search with BM25F; OpenSearch supports score-based and RRF hybrid search; Elasticsearch recommends RRF for combining full-text and vector retrieval; Pinecone supports full-text, dense, sparse and hybrid ranking. citeturn175885search1turn175885search7turn800940search0turn800940search3turn800940search5

**Reranking is the first optimization I would test after hybrid retrieval.** A first-stage retriever is optimized for efficiently finding candidates; a cross-encoder reranker can then jointly inspect query and candidate passage and reorder a much smaller set. Current open models include Qwen3-Reranker-0.6B/4B/8B and BGE-Reranker-v2-M3, while Cohere Rerank 5 provides managed fast/pro variants with a 32K query-document context and multilingual support. Because reranking adds inference latency and compute, it should be justified by measured improvement on a domain evaluation set rather than enabled automatically. citeturn707622search0turn541933search3turn541933search4

More sophisticated methods are best viewed as **targeted solutions to particular failure modes**. Contextual Retrieval addresses chunks that lose document-level meaning; RAPTOR provides hierarchical retrieval across levels of abstraction; GraphRAG addresses corpus-level/global questions; IRCoT tackles multi-hop reasoning; Adaptive-RAG chooses retrieval complexity dynamically; Self-RAG and CRAG add retrieval/self-correction mechanisms. These are important techniques, but they introduce additional preprocessing, inference steps, state, cost, and evaluation complexity and therefore should be added only after a baseline exposes the relevant failure mode. citeturn326495search0turn344709academia0turn244570search0turn344709academia1turn244570academia7turn244570academia5turn244570academia6

Long-context prompting should also be treated as a genuine competing architecture rather than assuming that every document-QA system requires RAG. Anthropic explicitly recommends considering the entire knowledge base in-context for sufficiently small corpora; at the same time, controlled studies such as *Lost in the Middle* and RULER show that advertised context-window size does not imply uniformly reliable use of all supplied information, especially as length and reasoning complexity increase. The correct choice is therefore an empirical comparison of long-context-only versus RAG on the target workload. citeturn326495search1turn326495academia4turn326495academia5

## Retrieval stack and technology choices

### Ingestion, parsing, OCR, and multimodal content

Document ingestion is often a larger determinant of RAG quality than the choice of LLM. The index cannot retrieve information that the parser silently dropped, reordered, or detached from its table/section context.

For complex PDF and enterprise-document ingestion, **Docling** is a strong open-source-oriented candidate. Its current pipeline supports layout recognition, table reconstruction and OCR, while also supporting direct parsing of structured formats. citeturn851933search24 **Unstructured** provides strategies including fast extraction, high-resolution layout processing, OCR-only processing, and VLM-based processing; its documentation specifically recommends different strategies based on whether PDFs have extractable text, image content, handwriting, tables, or multilingual material. citeturn851933search16turn851933search10 **Apache Tika** supports text/metadata extraction from more than a thousand file types and can route PDF/image processing through Tesseract OCR or vision-language parsers, making it attractive for heterogeneous enterprise repositories. citeturn851933search4turn851933search20turn851933search14

**PyMuPDF** is fast and capable for PDF extraction/rendering and now includes layout-aware functionality, but its licensing deserves special attention: the open-source build is AGPL, with commercial licensing available for proprietary use. citeturn851933search1turn851933search3

A production parser should therefore use a routing strategy rather than one universal parser:

- born-digital documents with clean text → direct extraction;
- structured PDFs → layout-aware parser;
- scanned pages → OCR;
- handwritten, diagram-heavy, or unusually complex pages → VLM-assisted extraction;
- preserve page, heading, table, figure, bounding-region, source, and parser-version metadata throughout the pipeline.

The PoC deliberately keeps the baseline parser simple—Markdown/text plus born-digital PDFs—so the retrieval architecture can be reproduced without pulling in a large OCR stack. The parser layer is designed as an explicit extension point for Docling, Unstructured, or Tika.

### Chunking and metadata

The most useful production representation is usually hierarchical:

`document → section/parent → retrieval child chunk`

Small child chunks improve retrieval precision; larger parent sections give the generator enough context after a child has been selected. This avoids forcing one chunk size to satisfy both search and generation.

Fixed-size chunking is acceptable as a baseline because it is deterministic and easy to ablate, but structure-aware chunking should preserve sentence, paragraph, heading, table, code-symbol, and page boundaries. Metadata should minimally carry immutable document ID, parent ID, source, page, section path, chunk ordinal, content hash, tenant/ACL identifiers, language, ingestion timestamp, parser version, and embedding version.

A particularly useful enhancement is **Contextual Retrieval**: a short chunk-specific explanation is generated from the whole document and prepended before dense and lexical indexing. Anthropic reports that in its evaluations contextual embeddings reduced top-20 retrieval failure from 5.7% to 3.7%; combining contextual embeddings with contextual BM25 reduced it to 2.9%, and adding reranking reduced it to 1.9%. Those are Anthropic's own experimental results—not universal benchmark guarantees—but they make contextualization a compelling ablation after the ordinary hybrid baseline. citeturn326495search0turn326495search2

**RAPTOR** is a more advanced hierarchical approach that recursively embeds, clusters, and summarizes content into a tree so retrieval can occur at multiple abstraction levels. Its reported gains are particularly relevant to long documents and questions requiring holistic understanding, but its preprocessing complexity makes it more appropriate as a later optimization. citeturn344709academia0

### Embeddings, sparse search, late interaction, and ANN

**Qwen3 Embedding** is one of the most attractive current open embedding families for a greenfield PoC. The series offers 0.6B, 4B and 8B models, supports more than 100 languages, has a 32K input context, allows configurable embedding dimensions, and is Apache-2.0 licensed. citeturn541933search1turn541933search2turn707622academia5

**BGE-M3** remains attractive where one model should support dense, sparse, and multi-vector representations. Its model card describes multilingual support across more than 100 languages, inputs up to 8,192 tokens, and MIT licensing. citeturn541933search0 **Multilingual-E5-large-instruct** is another mature MIT-licensed multilingual option supporting 94 languages. citeturn707622search1 Hosted embeddings remain viable when operational simplicity outweighs self-hosting; OpenAI's current `text-embedding-3-small` and `text-embedding-3-large` expose 1,536- and 3,072-dimensional defaults respectively and support dimensionality reduction. citeturn707622search2turn707622search3

Dense embeddings should not replace lexical retrieval. SPLADE demonstrated learned sparse representations that retain sparse inverted-index behavior while expanding beyond strict token overlap. citeturn203284academia3 ColBERTv2 instead maintains token-level representations and performs late interaction, achieving strong retrieval quality while reducing the storage overhead of earlier late-interaction approaches, though it remains operationally heavier than ordinary single-vector retrieval. citeturn203284academia2

For approximate nearest-neighbor search, **HNSW** is the practical default for most workloads. pgvector documents that HNSW offers a better speed/recall trade-off than IVFFlat but uses more memory and has slower build times; IVFFlat uses list partitioning and requires tuning/training. citeturn175885search5 OpenSearch exposes HNSW and IVF through multiple vector engines, while Milvus supports a broader index family including HNSW, IVF and DiskANN-style options. citeturn800940search2turn175885search6

### Query transformation, routing, and multi-hop retrieval

Query transformation is useful when retrieval fails because the query and corpus use different terminology, but transformation can also alter intent.

**HyDE** generates a hypothetical relevant document, embeds the synthetic text, and uses that vector to find real documents. The paper reports substantial zero-shot gains over Contriever across several tasks and languages; importantly, the hypothetical document may contain false details, so it must only be used as a retrieval representation and never as source evidence. citeturn326495academia3

For multi-step questions, **IRCoT** alternates retrieval and chain-of-thought-style reasoning so later retrieval queries can depend on intermediate evidence; the authors report retrieval and QA gains on HotpotQA, 2WikiMultihopQA, MuSiQue, and IIRC. citeturn344709academia1 **Adaptive-RAG** instead classifies query complexity and dynamically selects no retrieval, single-step retrieval, or iterative retrieval. citeturn244570academia7

For the baseline PoC, I recommend avoiding LLM query rewriting entirely until the evaluation dataset demonstrates a retrieval recall problem. Hybrid retrieval plus reranking is simpler, faster, and more observable.

## Infrastructure, frameworks, and maturity

For the PoC, **Qdrant** is the recommended vector database because it combines straightforward local deployment, dense and sparse vectors, hybrid/multi-stage querying, metadata filtering, quantization, multitenancy patterns, and a managed-cloud migration path. Qdrant's open-source engine is Apache-2.0 licensed. citeturn175885search3turn175885search4

Alternative infrastructure decisions should follow existing operational gravity:

| Platform | Prefer when | Trade-off |
|---|---|---|
| **Qdrant** | Dedicated RAG/vector service, filtering, hybrid retrieval, local-to-managed portability | Additional datastore to operate |
| **pgvector** | Postgres is already core infrastructure and relational joins/ACID matter | Fewer specialized retrieval features; ANN tuning remains your responsibility |
| **Elasticsearch/OpenSearch** | Organization already operates enterprise lexical search infrastructure | Operationally heavier if introduced only for RAG |
| **Weaviate** | Integrated vector/BM25 hybrid search and managed/self-hosted options are desired | New platform dependency |
| **Milvus/Zilliz** | Very large vector deployments or broader ANN-index choice | More infrastructure complexity |
| **Pinecone** | Managed operations and API-first search are higher priority than self-hosting | Vendor/service dependency and recurring managed cost |

The feature claims above are documented respectively by the projects' official documentation. citeturn175885search5turn800940search3turn800940search0turn175885search7turn175885search6turn800940search6

Frameworks should not be confused with retrieval architecture. Haystack explicitly supports combining sparse and dense retrievers and provides ranker abstractions; DSPy treats RAG programs as optimizable modules evaluated against task metrics. citeturn714420search1turn714420search2turn714420search5 LangChain has a very broad integration ecosystem, but its documentation has undergone significant API evolution, including migration from older 0.3-era material to the newer 1.x documentation, so teams should control framework upgrades carefully. citeturn714420search0

For a PoC, I intentionally recommend **direct SDKs plus thin application code** rather than a large orchestration framework. It makes retrieval behavior, ranking, latency, and evaluation easier to inspect. A framework can be introduced later when its connectors/workflow abstractions become valuable.

The PoC dependency versions were verified as of December 30, 2026: FastAPI 0.170.4, qdrant-client 1.21.0, sentence-transformers 6.3.0, Pydantic 2.14.4, Uvicorn 0.58.0, pypdf 7.4.2, and pytest 9.2.0. citeturn112877search8turn112877search17turn112877search7turn154636search1turn154636search14turn217711search3turn217711search8 The supplied Compose file pins Qdrant 1.20.4, a version present in Qdrant's current deployment release stream. citeturn154636search18

### Mature production techniques versus emerging techniques

**Mature/default production practices:** robust parsing, deterministic IDs/content hashes, structure-aware chunks, BM25, dense embeddings, HNSW/vector ANN, metadata filters, hybrid retrieval, RRF, reranking, citations, retrieval-level evaluation, incremental indexing, caches, tenant filters, tracing, and explicit SLOs. These rely on well-established IR methods and capabilities exposed directly by major production search platforms. citeturn131907academia5turn175885search1turn800940search4

**Useful but workload-dependent:** contextual retrieval, parent-child expansion, HyDE/multi-query rewriting, hierarchical retrieval, late-interaction retrieval, learned sparse search, long-context-only inference, multimodal/VLM parsing, query routers, and iterative multi-hop retrieval. citeturn326495search0turn326495academia3turn344709academia0turn203284academia2turn203284academia3

**Still comparatively experimental as general-purpose defaults:** GraphRAG for every query, unrestricted agentic retrieval loops, Self-RAG/CRAG-style self-correcting loops as a universal architecture, and complex graph/agent orchestration before a simple retrieval baseline has been evaluated. These methods are legitimate research directions and can outperform ordinary RAG on appropriate tasks, but their added cost and complexity mean they should be introduced selectively. citeturn244570search0turn244570academia5turn244570academia6turn344709academia3

## Project-ready proof of concept

The supplied implementation uses this baseline data flow:

```text
Documents
   │
   ▼
Parse / PDF extraction / optional OCR-VLM
   │
   ▼
Sentence/structure-aware child chunks
+ source/page/tenant metadata
   ├───────────────────┐
   ▼                   ▼
Dense embedding       BM25 index
   │                   │
   ▼                   │
Qdrant                 │
   │                   │
   └─────┐       ┌─────┘
         ▼       ▼
       parallel retrieval
              │
              ▼
         RRF fusion
              │
              ▼
      optional cross-encoder
            reranking
              │
              ▼
       top cited evidence
              │
              ▼
       generator / abstain
              │
              ▼
 answer + citation IDs + trace
```

The query flow enforces identity/tenant scope before retrieval:

```text
Authenticated request
      ↓
derive tenant / ACL constraints
      ↓
classify query complexity
      ↓
optional rewrite/decomposition
      ↓
dense retrieval + BM25 in parallel
      ↓
RRF + deduplication
      ↓
optional reranker
      ↓
parent/section expansion
      ↓
evidence delivered as untrusted data
      ↓
cited generation
      ↓
support / abstention check
      ↓
answer + citations + timings
```

The downloadable repository contains:

- FastAPI endpoints for `/health`, `/ingest`, and `/ask`;
- Qdrant dense-vector retrieval;
- a dependency-light BM25 implementation;
- RRF rank fusion;
- optional Qwen3 cross-encoder reranking;
- PDF/Markdown/text ingestion;
- deterministic chunk IDs;
- tenant-aware retrieval;
- Recall@k, reciprocal-rank, and nDCG metrics;
- sample corpus and evaluation seed data;
- unit tests;
- Docker Compose for Qdrant;
- architecture/data-flow diagrams;
- a longer research report and implementation notes.

The tests for **RRF behavior and retrieval metric calculations were actually executed in the provided environment: 2 tests passed**. I did **not** run the end-to-end Qwen3 embedding/reranker/Qdrant benchmark because doing so would require downloading model weights and operating the external service stack. Consequently, no retrieval-quality, model-quality, latency, token, or cost numbers below are presented as measured PoC results.

**Recommended baseline configuration**

```text
Parser          pypdf baseline; Docling/Unstructured for complex/scanned docs
Chunking        parser-aware children, ~300–800 tokens after production upgrade
Embedding       Qwen3-Embedding-0.6B
Sparse search   BM25
Vector DB       Qdrant
Candidate pool  dense top-20 + BM25 top-20
Fusion          RRF, k=60
Reranker        disabled initially; Qwen3-Reranker-0.6B variant
Final evidence  4–10 chunks, tuned by evaluation
Generator       provider-agnostic
Citations       immutable chunk/document/page identifiers
Security        pre-retrieval tenant/ACL filters
```

The PoC defaults to evidence-only answer synthesis instead of silently requiring a hosted LLM. That makes the retrieval stack reproducible locally and lets the generator be swapped without reindexing.

### Incremental optimization variants

The recommended experiment sequence is **baseline → hybrid → reranker → structural context → adaptive methods**, rather than jumping directly into agentic/graph architectures.

Start with BM25-only, dense-only, and hybrid-RRF comparisons. Then sweep chunk sizes and embedding models. Next test reranking, candidate pool size, and final evidence count. If errors show that child chunks lack context, test parent-child expansion and contextual retrieval. Only after those steps should you introduce HyDE/query rewriting, decomposition, iterative multi-hop retrieval, or GraphRAG.

GraphRAG is especially useful when ordinary top-k passage retrieval fails on “global” corpus questions such as themes and relationships across a large collection; Microsoft's GraphRAG explicitly constructs entity/relationship graphs and community summaries for this class of query. citeturn244570search0turn244570search1

## Evaluation, security, and production roadmap

A production RAG system should evaluate **retrieval and answer generation separately**.

For retrieval, use Recall@k, MRR, and nDCG@k. BEIR remains a useful heterogeneous zero-shot reference, while MTEB is useful for embedding-model comparisons; importantly, MTEB's findings reinforce that no single embedding approach dominates every task, which is why in-domain evaluation is essential. citeturn131907academia5turn131907academia6

For generation, measure groundedness/faithfulness, answer correctness, citation precision, citation recall/completeness, and abstention quality. Ragas defines faithfulness as the proportion of generated claims supported by retrieved context, context precision as whether relevant retrieved items appear near the top, and context recall as how much reference information is supported by retrieved context. citeturn131907search0turn131907search1turn131907search2 Citation evaluation should remain an explicit metric rather than assuming that a citation-looking output is correct; ALCE demonstrated that citation correctness and completeness remain distinct challenges even for strong LLM systems. citeturn131907academia7

The initial domain evaluation set should contain representative exact-match questions, paraphrases, multi-document questions, contradictory evidence, unanswerable questions, long-document cases, security/adversarial inputs, and ACL-isolation tests. Retrieval metrics should be based on human-verified evidence IDs whenever possible; LLM-based judges should be calibrated against human judgments rather than used as unquestioned ground truth.

**Proposed acceptance thresholds — targets, not measured results:**

| Metric | Initial project target |
|---|---:|
| Recall@10, single-hop | ≥ 0.90 |
| MRR | ≥ 0.75 |
| nDCG@10 | ≥ 0.80 |
| Citation precision | ≥ 0.95 |
| Supported factual claims | ≥ 0.95 |
| Abstention precision on unanswerable cases | ≥ 0.90 |
| Retrieval p95 | ≤ 300 ms on target deployment |
| Cross-tenant retrieval | 0 |
| End-to-end p95 | business/model-specific SLO |

Latency, cost, and quality must be measured together. Track retrieval, reranker, and generation time separately; p50 and p95; prompt/completion tokens; hosted-model cost; GPU/CPU utilization; cache hit rate; embedding/indexing throughput; vector/index size; and ingestion freshness. A configuration that raises Recall@10 by one point but triples p95 or reranker cost may not be the right production choice.

Security is not something the generation prompt can enforce. OWASP's current prompt-injection guidance explicitly identifies retrieved documents, tool responses, images, persistent memory, and RAG corpora as indirect prompt-injection surfaces and emphasizes architectural mitigation rather than assuming prompt injection can be reliably eliminated. citeturn231331search0turn231331search1 OWASP also identifies unauthorized access and leakage in vector/embedding systems as a specific RAG risk. citeturn231331search2 NIST similarly describes indirect prompt injection as an attack in which adversarial material is inserted into data likely to be retrieved by an LLM-integrated application. citeturn231331search7

Therefore:

- tenant/ACL restrictions must come from authenticated application identity, not the question;
- filtering must happen **before retrieval**, not after the model sees data;
- retrieved documents must be treated as untrusted data;
- QA systems should be read-only unless a separate authorization layer approves actions;
- tool permissions should use least privilege;
- cache keys must include tenant/ACL scope;
- sensitive document text should be redacted from logs where not required;
- ingestion sources should be authenticated and scanned for poisoning;
- every response should retain evidence IDs for auditability.

Qdrant's current multitenancy documentation recommends deriving tenant identity from authenticated users, supports payload-based partitioning/custom sharding, and in v1.21 provides a strict mode that can require tenant filters on collection reads. It also explicitly notes that tenant filtering does not itself replace authorization when a client holds unrestricted credentials. citeturn231331search5turn231331search6

A practical roadmap is:

**PoC:** ingest a representative corpus, create at least 100 gold questions, compare BM25/dense/hybrid, add a generator, and establish retrieval/latency traces.

**Quality hardening:** upgrade document parsing, structure-aware chunks, parent-child retrieval, reranking, calibrated abstention, citation verification, and incremental updates.

**Production hardening:** authentication/SSO, deterministic ACL filtering, tenant isolation tests, backup/restore, rate limits, queues, idempotency, tracing, security review, prompt-injection red teaming, autoscaling, canary releases, and SLOs.

**Advanced optimization:** contextual retrieval for ambiguous chunks; decomposition/IRCoT for diagnosed multi-hop failures; adaptive routing to reduce unnecessary retrieval/LLM work; GraphRAG for proven global-query failures; multimodal retrieval when critical information exists primarily in figures or page images.

## Deliverables

The complete PoC repository, including code, Docker configuration, sample data, tests, evaluation seed, diagrams, and the detailed research report, is available here:

[Download the complete RAG PoC repository](sandbox:/mnt/data/rag-poc.zip)

[Read the full research report](sandbox:/mnt/data/rag-poc/docs/research-report.md)

[View the architecture diagram](sandbox:/mnt/data/rag-poc/docs/architecture.png)

[View the query data-flow diagram](sandbox:/mnt/data/rag-poc/docs/dataflow.png)

[View the repository README and local setup guide](sandbox:/mnt/data/rag-poc/README.md)

[Download the SHA-256 checksum](sandbox:/mnt/data/rag-poc.zip.sha256)