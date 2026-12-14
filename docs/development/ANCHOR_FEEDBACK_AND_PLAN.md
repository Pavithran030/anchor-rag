# Anchor feedback, replies, and development plan

This file preserves all 15 comments, the follow-up to comment 5, and the drafted replies. The original `comment.txt` is a local workspace file. The development plan records work to validate or build, including items discussed publicly.

## Project context

Anchor is a local-first retrieval-augmented generation (RAG) engine for answering questions from indexed documents. Its relevant features include tenant isolation, document access control lists (ACLs), hybrid retrieval, provider data policies, corrective RAG (CRAG) query rewrites, configurable ingestion redaction for personally identifiable information (PII), and evidence verification before returning an answer.

The public replies describe the design and work in progress at the time they were drafted. The [implementation and verification](#implementation-and-verification) section records the completed calibration pilot and backend coverage. See the [README](../../README.md), [privacy documentation](../../PRIVACY.md), and [package audit](PACKAGE_AUDIT.md).

## Which feedback maps to project work?

| Category | Comments | What to do |
|---|---|---|
| Implementation and behavior questions | 2, 3, 4, 5, 8 and the follow-up to 5 | Answer with the current behavior. Track the corresponding verification or development work below. |
| Concrete suggestions | 3, 8, 9, 10, 14 | Turn the suggestions into tests or clearly scoped features with acceptance checks. |
| Relevant encouragement | 1, 6, 7, 11, 12, 13, 15 | Thank the commenter. Use the feedback to validate the direction of the project. These messages do not create separate work items. |
| Outside project scope | The SAP comparison in 13 | Acknowledge the analogy. There is no SAP integration request. The access control and PII feedback still applies to Anchor. |
| Confirmed bug reports | None in the supplied comments | Track the concerns as verification or development work. A reproducible failure becomes a bug report. |

## Original comments and drafted replies

### Comment 1

**Category** — Relevant encouragement.

**Topics** — Abstention, security and privacy.

**Original comment**

> Knowing what not to retrieve is the part most RAG demos skip A system that refuses when evidence is weak earns more trust than one that guesses Building security and privacy in from the start beats bolting them on later

**Draft reply**

> Thanks. Anchor is still early in development, and I’m building refusal into the normal answer flow. If the evidence stays weak, I want it to say so plainly.

### Comment 2

**Category** — Implementation question.

**Topics** — Tenant isolation and document ACLs.

**Original comment**

> Anchor's local-first retrieval filter that blocks disallowed content is a neat privacy layer; how do you enforce the no-reveal rule at runtime?

**Draft reply**

> With ACL enforcement enabled, Anchor applies tenant and document permissions during both dense and keyword retrieval, before reranking. I’m working on broader tests to verify that restricted passages stay out of the model context and citations across backends.

### Comment 3

**Category** — Behavior question and feature suggestion.

**Topics** — Query rewrites, refusal and clarification.

**Original comment**

> The “know what not to retrieve” idea really stands out — when Anchor decides an answer lacks sufficient support, how does it handle that in practice: does it refuse, ask a clarifying question, or fall back to a broader search?

**Draft reply**

> Anchor can rewrite the query and retry retrieval within the same access boundaries. If it still lacks support, it returns an insufficient-context response. Asking a clarifying question is something I’d like to add for ambiguous queries.

### Comment 4

**Category** — Implementation question and test suggestion.

**Topics** — Provider policy and data egress.

**Original comment**

> The part of your README that matters more than the feature list is provider data policy.Tagging providers local, trusted-cloud, or public-free-tier, and keeping policy-restricted collections away from a free tier that trains on prompts, is the control most teams bolt on afterward and get wrong.Does that tag actually gate the retrieval and generation path, or just label it? If a restricted collection can still hit a public-free-tier provider through a default or a bad preference order, the label is documentation, not enforcement.

**Draft reply**

> The policy tags are enforced at runtime. Generation uses the intersection of the operator and collection policies, and fallback order operates within that allowed set. Network embedding and hosted reranking require `trusted-cloud` permission in both. I’m expanding the tests for defaults, provider aliases, and fallback order.

### Comment 5

**Category** — Evaluation question.

**Topics** — Confidence threshold and unsupported answers.

**Original comment**

> The 'when not to answer' part is the bit most demos skip. In client work that refusal path is usually what makes people trust the citations, because a confident wrong answer kills it fast. How are you deciding the threshold for refusing vs answering with a caveat?

**Draft reply**

> The retrieval threshold is configurable. Anchor uses it alongside relevance grading and checks the generated answer against its citations. I’m working on calibration with answerable, ambiguous, and unanswerable questions so I can see where it refuses too often or answers without enough support.

#### Follow-up to comment 5

**Category** — Calibration dataset question.

**Original follow-up**

> configurable is the right call, the right cutoff depends on the docs. The ambiguous ones are where it gets interesting, those are usually where a refusal looks wrong to the user even when it's honest. How big is the calibration set you're using?

**Draft reply**

> I don’t have a finalized calibration set yet. I’m starting with a 60-question pilot across answerable, ambiguous, and unanswerable cases. For the ambiguous ones, I want to distinguish an honest refusal from a case where one clarifying question would let Anchor answer. I’ll share the results once I’ve tested the cutoff on questions I held back from tuning.

### Comment 6

**Category** — Relevant encouragement.

**Topics** — Privacy and security by design.

**Original comment**

> Designing a RAG engine around what not to retrieve or reveal is a thoughtful take. Treating security and privacy as native features beats bolting them on later.

**Draft reply**

> Thanks. I’m treating access control and privacy as part of the retrieval design from the start so they can be tested alongside answer quality.

### Comment 7

**Category** — Relevant encouragement.

**Topics** — Local-first design and traceable decisions.

**Original comment**

> The emphasis on "knowing what not to retrieve" is a crucial distinction. Most RAG implementations fail because they treat retrieval as a black box rather than a decision point. Love that you're baking security and reliability into the core architecture rather than bolting them on as patches. It’s refreshing to see a local-first approach that doesn't sacrifice these controls.

**Draft reply**

> Thanks. I’m focusing on making retrieval decisions traceable, including why Anchor retried a query and why it declined to answer.

### Comment 8

**Category** — Evaluation question and test suggestion.

**Topics** — Restricted evidence and weak retrieval.

**Original comment**

> I agree with making boundaries and abstention part of the retrieval design itself. A strong RAG evaluation should test more than whether the answer is supported: it should also test whether restricted evidence stays out of the retrieved context, and whether the system declines when retrieval is weak. How are you measuring those failure cases in Anchor so far?

**Draft reply**

> I’ve started with access-control regression tests and eval cases labeled unanswerable. The next step is a repeatable benchmark that reports whether restricted evidence reached the context and how often Anchor answered without enough support.

### Comment 9

**Category** — Test and design suggestions.

**Topics** — ACLs, PII, query rewrites and evidence verification.

**Original comment**

> Knowing what not to retrieve is the rule I would build first, because a RAG system that answers from a document the user should not see has already failed, no matter how good the answer is. PII redaction at retrieval time is the control I would test hardest after that, since a redaction that happens only in the prompt can be talked around by the model. The CRAG self-correction loop is the second habit I would keep, because a pipeline that rewrites a bad query instead of answering from weak context is what separates a prototype from a system. One more check I would add is an evidence gate before the answer is shown, so a response without enough support is flagged instead of presented as fact.

**Draft reply**

> Thanks for the specific checks. Anchor can redact detected PII before indexing and embedding, retry weak retrieval with a rewritten query, and verify claims against cited evidence. I’m working on tests that follow those checks all the way through to the final answer.

### Comment 10

**Category** — Test suggestion.

**Topics** — ACLs before reranking and observable outputs.

**Original comment**

> Retrieval-level ACL filtering is the part I'd test hardest: in production, I verify tenant predicates are applied before reranking, because filtering after retrieval can leak existence through scores, citations, and even empty-result behavior.

**Draft reply**

> Agreed. With ACL enforcement enabled, tenant and document predicates apply in both retrieval paths before candidates reach the reranker. I’m adding backend coverage for what callers can observe through scores, citations, and empty results.

### Comment 11

**Category** — Relevant encouragement.

**Topics** — Retrieval boundaries.

**Original comment**

> This makes a lot of sense, knowing what not to pull in matters just as much as finding the right answer.

**Draft reply**

> Thanks. Deciding what stays out of the result is one of the core things I want Anchor to get right.

### Comment 12

**Category** — Relevant encouragement.

**Topics** — ACL enforcement before model input.

**Original comment**

> The retrieval-level ACL point is the one most RAG demos skip — filtering after generation is already too late if the model has seen data it shouldn't. Building that into the engine rather than bolting it on is the right call.

**Draft reply**

> Thanks! That’s why Anchor applies tenant and document permissions during retrieval, before passages reach the reranker or the model. I’m still early in development, and I’m expanding the tests across backends to make sure that boundary holds.

### Comment 13

**Category** — Relevant encouragement with an external analogy.

**Topics** — ACLs and PII. The SAP comparison is outside project scope.

**Original comment**

> Fair point, Pavithran. Knowing what not to retrieve matters just as much, especially with ACLs and PII. We see the same thing in SAP, access controls can't be an afterthought.

**Draft reply**

> Thanks! The SAP comparison makes sense. I want Anchor to respect the same access rules when it rewrites a query or retries retrieval.

### Comment 14

**Category** — Test and design suggestions.

**Topics** — Rewrite drift, trace privacy, backend parity and PII.

**Original comment**

> The CRAG routing decision is the part I would test first, because a self-correcting loop can also correct itself into the wrong answer. If the evaluator decides the context is insufficient and rewrites the query, the rewrite needs its own ground truth, otherwise the loop can drift to a question the documents answer more easily. I would log the original query, each rewrite and the evaluator's score together, and measure how often a rewrite changes the retrieved set for the better. The local-first SQLite start is sensible for a prototype, but tenant isolation and ACL filtering need a test that survives the move to PostgreSQL or Qdrant. A filter that works in SQLite and leaks in a different store is not a security feature, it is a test gap. PII redaction at retrieval time is the right place for it, since a redaction that happens only in the prompt can be talked around by the model.

**Draft reply**

> Thanks for the detailed feedback. A rewrite can improve retrieval and still drift from the user’s question. I’m working on an eval that records the original query, each rewrite, the grader’s score, and the evidence retrieved. I’ll use it to check both whether the rewrite finds better evidence and whether it preserves the original intent. I’m also expanding tenant and ACL tests across SQLite, PostgreSQL, and Qdrant. Anchor currently redacts detected PII during ingestion, before indexing and embedding, and I’m adding checks for what reaches the model and citations.

### Comment 15

**Category** — Relevant encouragement.

**Topics** — Permission checks before relevance ranking.

**Original comment**

> The reframing that matters: retrieval is a permissions problem before it is a relevance problem. Knowing what not to retrieve is where most RAG systems quietly fail.

**Draft reply**

> Thanks! That’s the principle I’m building around. Permissions determine which documents Anchor can consider. Relevance ranks the documents the caller is allowed to see.

## Development plan

### First iteration

| Priority | Work item | Comments | Deliverable and acceptance check |
|---|---|---|---|
| P0 | Verify tenant isolation and ACLs across backends | 2, 8, 9, 10, 12, 13, 15 | Use public and restricted synthetic documents with distinct markers. Test owners, allowed users and roles, unauthorized users, and a different tenant. Inspect both retrieval arms and reranker input, then check scores, citations, model inputs, and cached answers. Repeat after access is revoked and against SQLite, PostgreSQL with pgvector, and Qdrant in service mode. Restricted markers must stay out of every unauthorized result. |
| P0 | Verify provider policy under failure | 4 | Use recording adapters with restricted collections. Check normal calls, a failed or timed-out allowed provider, aliases, an explicit disable, fallback order, and an empty allowed set. A blocked adapter must receive zero calls. Include contextualization, JSON and streaming generation, and the separate network embedding and hosted reranking policy checks. |
| P0 | Verify redaction and the evidence gate | 8, 9, 13, 14 | Put synthetic PII in text, headings, and display names. With redaction enabled, validate what reaches stored chunks, embedding inputs, prompts, and citations. With blocking enabled, verify that affected documents are rejected. In strict answer verification, check that unsupported claims never reach the user, including streamed output. |
| P1 | Build the calibration pilot and measure refusals | 3, 5, 8 and the follow-up to 5 | Build the 60-case dataset below. Save the dataset version, collection, threshold settings, and results. Compare unsupported answers and unnecessary refusals separately on the held-back set. |
| P1 | Measure query rewrite drift | 3, 7, 9, 14 | For each rewrite case, label the original intent, required entities or constraints, and supporting documents. Compare retrieval before and after rewriting under the same identity. Record the rewrite, grader score, and evidence IDs with synthetic or redacted text. Report improved evidence and changed intent as separate outcomes. |

### Calibration pilot

- Use one representative document collection. Write **20 answerable, 20 ambiguous, and 20 unanswerable questions**.
- Split the cases into **45 for tuning** and **15 held back for evaluation**, with **five from each category** in the held-back set. Keep near-duplicate questions together so similar wording cannot appear in both sets.
- For answerable questions, record the supporting document or passage. For ambiguous questions, write the missing detail and a useful clarifying question. For unanswerable questions, record why the available evidence cannot support an answer.
- Compare threshold settings on the tuning set. On the held-back set, report the counts and denominators for **unsupported answers**, **unnecessary refusals**, and **ambiguous cases that would benefit from clarification**.
- Record clarification as an expected behavior in the dataset and measure the existing refusal behavior separately until Anchor supports asking a question. The pilot is a baseline for this collection.

### Subsequent iteration

1. **Add focused clarification for ambiguous requests.** Start with requests where a short question would identify the entity, time range, or version the user means. Compare this with the current refusal behavior against the ambiguous cases.
2. **Expose useful decision evidence for debugging.** Record why a query was retried or refused and which evidence IDs supported the decision. Prefer synthetic cases in test fixtures. If capturing user queries, use access restrictions and redaction so the added logging does not expose sensitive text.
3. **Review release evidence.** Record the tested configurations and results before updating public replies. If a backend or behavior has only been tested locally, say which setup passed. Keep vendor integrations and SAP outside this work unless requested separately.

## Implementation and verification

| Work item | Result |
|---|---|
| Access control | Added a shared contract case for owners, explicitly allowed users, role holders, unauthorized users, and a second tenant. It checks what reaches the reranker, model, citations, and answer cache before and after revocation. |
| Provider policy | Extended tests for retry and streaming fallback, an empty policy set, network embedding, and hosted reranking. |
| Privacy and evidence checks | Added checks for redacted embedding input, model prompts, and citations. Operational traces omit query text by default. Opted-in traces apply best-effort PII redaction. Saved evaluation reports are scoped to their creator or a tenant administrator. |
| Evaluation and query rewrites | Reports separate answers, refusals, clarification requests, and unavailable responses. Rewrite diagnostics show attempt scores, evidence IDs, and missing labeled terms. Numeric and negated constraints now survive rejected rewrites, and grading uses the original intent. |
| Clarification | Added an opt-in metadata rule that asks a configured question when strong results point to multiple authorized variants. JSON and streaming return the same clarification outcome. |
| Calibration pilot | Added a versioned synthetic dataset and runnable baseline in [examples/calibration](../../examples/calibration). Threshold 0.75 was selected on 45 cases. On the 15 held-back cases, all five answerable cases were answered, all five ambiguous cases prompted clarification, and all five unanswerable cases were refused. There were zero unsupported answers and zero unnecessary refusals on this pilot. |

The full local suite returned **184 passed and 4 skipped** with memory, SQLite, local Qdrant, and PostgreSQL array fallback. Live Redis, native pgvector, and Qdrant service mode still require backend CI. The calibration result describes this small synthetic collection. Repeat the pilot with representative documents before adopting its threshold for a deployment.

## Reply template for a reproducible bug

> Thanks for reporting this. Anchor is still in early development, and I’m working on it. I’ll share an update once I’ve verified the fix and include it in an upcoming release. If you can share the Anchor version, backend, and a small example with sensitive data removed, that’ll help me reproduce it.
