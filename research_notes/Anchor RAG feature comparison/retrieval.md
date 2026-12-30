# Retrieval and generation

## Which retrieval architectures would add capabilities?

### Takeaway
Seven report directions would change how Anchor obtains or uses evidence.

### Cited Findings
- HyDE would generate a hypothetical passage used only to retrieve real evidence. Anchor rewrites the query and preserves key constraints. [Rewriter](../../src/anchor/control/rewriter.py)
- IRCoT-style multi-hop retrieval would make later searches depend on facts retrieved earlier. Anchor's agentic runner fixes its subqueries up front, searches each and merges hits. [Agentic runner](../../src/anchor/control/agentic.py)
- RAPTOR builds a recursive tree of semantic clusters and summaries. Anchor expands stored structural parents or neighboring chunks without building summary levels. [Context builder](../../src/anchor/retrieve/context.py)
- GraphRAG indexes entities, relationships and community summaries for corpus-wide questions. Anchor searches ranked passages. [Hybrid retrieval](../../src/anchor/retrieve/hybrid.py)
- SPLADE or BGE-M3 learned sparse vectors and ColBERT-style token-level late interaction represent two different additions. Anchor's dense contract produces one vector per text, and the sparse arm searches lexical postings. [Embedders](../../src/anchor/retrieve/embedders.py) [Retriever](../../src/anchor/retrieve/hybrid.py)
- Whole-corpus long-context QA would be an alternative to benchmark for small authorized collections. Anchor's no-retrieval lane and retrieved-passage context builder do not feed an entire authorized corpus into the prompt. [Controller](../../src/anchor/control/state_machine.py)
- Formal Self-RAG reflection tokens or a trained reflection model would differ from Anchor's corrective retrieval, grading, verification and bounded retries. The report discusses Self-RAG as research, not PoC functionality. [Controller](../../src/anchor/control/state_machine.py) [Report](<../../deep-research-report (1).md>)

### Inferences
- Conditional first experiments include a better benchmarked dense model or HyDE for vocabulary mismatch, IRCoT for questions requiring a second lookup, and graph/tree indexes only for corpus-wide questions.

### Gaps
- The text reports two PoC unit tests and no end-to-end model/Qdrant benchmark. No demonstrated model or architecture advantage over Anchor follows.

## Which differences are defaults and partial overlaps?

### Takeaway
Several recommendations change packaging, defaults or evaluation rather than adding a first implementation.

### Cited Findings
- Qwen3-Embedding-0.6B and optional Qwen3-Reranker-0.6B are the report's baseline model choices. Anchor defaults to a 384-dimensional hash embedder and local lexical reranking, with optional Sentence Transformers and hosted adapters. Named BGE, E5, Qwen and newer managed models are candidate configurations or compatibility work. BGE-M3's sparse and multivector modes would require additional interfaces. [Configuration](../../src/anchor/core/config.py) [Rerankers](../../src/anchor/retrieve/rerankers.py)
- The report proposes top 20 per arm, fusion constant 60, then 4–10 evidence chunks, initially without a neural reranker or query rewriting. Anchor already fuses at 60, uses 20 candidates/3 retained on simple queries and 30/5 on complex ones, and allows up to three complex-lane rewrites. Current workspace includes opt-in MMR. [Config](../../src/anchor/core/config.py) [Retriever](../../src/anchor/retrieve/hybrid.py)
- The report's contextual retrieval uses whole-document context. Anchor's optional contextualizer already indexes contextualized text, using title, section, a short gist and a per-chunk excerpt for optional generation. [Contextualizer](../../src/anchor/ingest/contextualizer.py) [Pipeline](../../src/anchor/ingest/pipeline.py)
- Adaptive routing, rank fusion, cited generation, explicit abstention and extractive answers already exist. A trained Adaptive-RAG classifier is a distinct implementation choice. [Router](../../src/anchor/retrieve/router.py) [Controller](../../src/anchor/control/state_machine.py) [Generation cascade](../../src/anchor/generate/cascade.py)

### Inferences
- Reported external-model numbers do not measure the Anchor implementation.

### Gaps
- Generic model-name configuration alone does not verify a particular model's prompts, loading support, scoring or multilingual quality.
