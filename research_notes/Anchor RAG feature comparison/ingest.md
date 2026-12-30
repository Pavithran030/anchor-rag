# Ingestion, provenance and infrastructure

## What would change during ingestion?

### Takeaway
The report's production plan extends visual understanding, reproducible parsing and token-aware chunk sizing. Its described downloadable PoC uses a narrower parser than Anchor. [Report](../../deep-research-report%20(1).md) · [Parser implementations](../../src/anchor/ingest/parsers.py)

### Cited findings
- Anchor already has tiered PDF extraction, optional PyMuPDF, an injected OCR callback, heading and table handling, and parsers for Office, HTML, Markdown and Python code. Proposed additions include Docling, Unstructured or Tika adapters, handwriting/diagram-aware VLM routing, indexed visual evidence and bounding-region citations. [Parsers](../../src/anchor/ingest/parsers.py) · [Citations](../../src/anchor/core/models.py) · [Report](../../deep-research-report%20(1).md)
- Child/parent chunking exists. The report proposes roughly 300–800 **tokens** per child, whereas Anchor uses character lengths with defaults of 800 characters per child and 2,000 per parent. Whole-document contextualization also differs: Anchor's optional contextualizer receives a short gist from the first segment, section, title and excerpt. [Config](../../src/anchor/core/config.py) · [Chunkers](../../src/anchor/ingest/chunkers.py) · [Ingestion](../../src/anchor/ingest/pipeline.py) · [Contextualizer](../../src/anchor/ingest/contextualizer.py)
- Document and passage IDs, content hashes, generation, source, page, section, order, language, timestamps on documents and ACL data exist. The chunk fingerprint includes embedding model name and dimension. Searchable parser/model revisions per passage and first-class figure/region IDs would extend lineage. [Models](../../src/anchor/core/models.py) · [Fingerprint](../../src/anchor/ingest/pipeline.py)

### Inferences
- A visual parser and a visual retriever are separate changes. A text callback can extract text from a page while losing the image evidence or coordinates.

### Gaps
- The report links to sandbox PoC artifacts. This comparison describes its text and checks Anchor's source.

## What would change in storage or deployment?

### Takeaway
Qdrant already exists as an optional dense backend. The report changes the baseline deployment and discusses additional capabilities of external platforms. [Qdrant adapter](../../src/anchor/store/qdrant.py) · [Report](../../deep-research-report%20(1).md)

### Cited findings
- Anchor defaults to SQLite FTS5 BM25 plus dense cosine. Its Qdrant adapter retains SQLite for records and sparse retrieval. Qdrant-first deployment with Docker Compose and dependency-light standalone BM25 is a different arrangement. Native Qdrant sparse/multistage queries, explicit quantization, tenant sharding and strict tenant-mode provisioning are further options discussed in the report. [Embedded store](../../src/anchor/store/embedded.py) · [Qdrant adapter](../../src/anchor/store/qdrant.py) · [Report](../../deep-research-report%20(1).md)
- Anchor supports embedded, memory, PostgreSQL and Qdrant backends. Elasticsearch/OpenSearch, Weaviate, Milvus/Zilliz, and Pinecone are infrastructure alternatives in the report. HNSW/IVF/DiskANN and configurable ANN accuracy/latency experiments are likewise alternatives. Current native pgvector ranks an ACL-filtered materialized candidate set by exact distance. [Store factory](../../src/anchor/sdk/engine.py) · [Postgres store](../../src/anchor/store/postgres.py) · [Report](../../deep-research-report%20(1).md)

### Inferences
- Adding global approximate filtering indiscriminately could undermine the semantics of Anchor's scoped top-k results. Measure recall under restrictive ACLs when testing approximate indexes.

### Gaps
- Backend support for an index type or feature alone does not establish that Anchor configures it, or that the supplied PoC implements it.
