# Evaluation and operations

## Which evaluation capabilities differ?

### Takeaway
The report adds evaluation design, ground truth and workload-specific acceptance criteria. Anchor already implements the core IR metrics and an offline calibration process. [Report](</D:/RAG/deep-research-report (1).md:221>) · [Evaluation runner](/D:/RAG/src/anchor/eval/runner.py:214)

### Cited Findings
- The report proposes at least 100 domain gold questions, human-verified evidence IDs and human calibration of model judges. Anchor includes a synthetic 45/15 tuning/holdout split and a separate 60-question synthetic support benchmark. [Report](</D:/RAG/deep-research-report (1).md:261>) · [Pilot](/D:/RAG/examples/calibration/run.py:39) · [Field cases](/D:/RAG/examples/calibration/field_eval.py:45)
- Anchor reports Recall@5 and @20, precision@5, MRR, nDCG@10, citation overlap, lexical faithfulness estimates, behavioral counts and latency. Generic recall@k exists. Single-hop Recall@10, human-calibrated claim support and abstention precision across predicted abstentions are distinct from the current report metrics. The report references BEIR, MTEB, Ragas and ALCE as evaluation approaches. [Runner](/D:/RAG/src/anchor/eval/runner.py:221) · [Metrics](/D:/RAG/src/anchor/eval/metrics.py:55) · [Report](</D:/RAG/deep-research-report (1).md:221>)

### Inferences
- A 100+ real-domain set with human evidence labels would address a different question from adding more templated items. The documented thresholds are candidates for validation. [Report](</D:/RAG/deep-research-report (1).md:227>)

### Gaps
- No measured score on that proposed gold set appears in the supplied report.

## Which operations and governance differences matter?

### Takeaway
Anchor has application-level auth, ACL scoping, audit, erasure, rate limits and tracing. SSO integration, backup/restore drills, autoscaling, canary rollout and deployment-specific SLOs are additional operational work proposed by the report. [Security](/D:/RAG/SECURITY.md:24) · [Deployment](/D:/RAG/README.md) · [Roadmap](</D:/RAG/deep-research-report (1).md:265>)

### Cited Findings
- Anchor documents single-worker operation because some state is local. PyPI publishing OIDC is separate from end-user SSO. Index rollback and erasure semantics address different problems from disaster recovery. [README](/D:/RAG/README.md) · [Release workflow](/D:/RAG/.github/workflows/release.yml:3) · [Privacy](/D:/RAG/PRIVACY.md:38)
- Anchor tracks pipeline timing and model call counts and benchmarks indexing time, Python allocations and cold/warm latency. The report additionally proposes token and monetary cost accounting, GPU/CPU utilization, vector/index size and freshness. [Telemetry](/D:/RAG/src/anchor/core/telemetry.py:258) · [Latency benchmark](/D:/RAG/examples/calibration/latency.py:32) · [Report](</D:/RAG/deep-research-report (1).md:241>)

### Inferences
- New operational checks belong in deployment/evaluation tooling, independent of the public chat API. [Current interface](/D:/RAG/README.md)

### Gaps
- The report supplies no recovery drill, live SSO deployment or autoscaling result.

## What PoC evidence exists?

### Takeaway
The report records two passing tests for RRF and retrieval metric arithmetic and explicitly states its end-to-end Qwen3 + Qdrant benchmark was not run. [Report](</D:/RAG/deep-research-report (1).md:188>)

### Cited Findings
- Target figures such as Recall@10 ≥ 0.90, citation precision ≥ 0.95 and retrieval p95 ≤ 300 ms are proposed thresholds. They are independent of paper-reported experiment results and of Anchor’s in-repository benchmarks. [Report](</D:/RAG/deep-research-report (1).md:227>) · [Anchor performance test](/D:/RAG/tests/performance/test_latency_and_scale.py)

### Inferences
- The supplied evidence does not support a performance or accuracy advantage over Anchor. [Report](</D:/RAG/deep-research-report (1).md:188>)

### Gaps
- The linked PoC artifacts use sandbox locations from the report; this comparison concerns the supplied Markdown and local Anchor code. [Deliverables](</D:/RAG/deep-research-report (1).md:269>)
