# Decision: Diagnostic Suite Fixes (Fix #3 Per-Doc Cap + Fix #5 Per-Doc Allocation)

**Tags**: #decision #multi-doc

## Status

✅ Accepted; implemented and verified on the 4-query diagnostic suite.

## Date

2026-05-11

## Context

The 4-query diagnostic suite ([[Diagnostic-Suite]]) was designed to surface multi-doc retrieval failures across all 3 paradigms. The first run revealed **6 distinct failure modes**, two of which were **fixable engineering bugs** (not paradigm-level limitations):

- **Failure #3** (Normal RAG): reranker pulled 5/5 chunks from one doc when query terms were doc-specific (e.g., "export controls" → all ECP, no FH)
- **Failure #5** (PageIndex): when LLM tree-selection picked 2 docs, naive concatenation of tree-walk results clipped the second doc out (e.g., Q3: ECP:5, FH:0 even though FH was selected)

The other 4 failure modes are paradigm-level limitations (Graph RAG keyword false positives, provenance collapse, no cross-doc conflict detection, etc.) and were deliberately left in place as thesis findings.

## Decision

Implement two surgical fixes:

### Fix #3 — Normal RAG per-doc cap diversification

In [`src/normal_rag/pipeline.py`](../../src/normal_rag/pipeline.py):

1. Modify the reranker call to score **all** candidates (not just top-K), so diversification has the full scored pool
2. Add a `_diversify_by_doc()` static method with a **60% per-doc soft cap** (`ceil(top_k * 0.6)` = 3 for top_k=5)
3. Fall back to highest-scored skipped candidates if cap leaves us under top-K (so single-doc-relevant queries still get top-K filled)

Full details: [[Per-Doc-Diversification]].

### Fix #5 — PageIndex per-doc allocation

In [`src/pageindex_rag/pipeline.py`](../../src/pageindex_rag/pipeline.py):

1. After LLM picks N docs, allocate `per_doc_k = ceil(top_k / N)` to each tree-walk
2. Concat results, then clip to `top_k` overall

Previously each tree-walk got `top_k=top_k`, so concatenation could fill all `top_k` slots from the first doc before the second doc's results were even considered.

Full details: [[Multi-Tree-Routing]].

## Why both fixes had to happen simultaneously

The two fixes are independent (different paradigms), but they were observed in the same diagnostic re-run and applied as a single deployment. The diagnostic re-run after applying both validated each fix independently:

| Query | Failure mode addressed | Before fix | After fix |
|---|---|---|---|
| Q3 cross-doc synthesis | Normal RAG (Fix #3) | ECP:5 | **ECP:4 FH:1** ✅ |
| Q3 cross-doc synthesis | PageIndex (Fix #5) | ECP:5 | **ECP:3 FH:2** ✅ |
| Q4 conflict probe | Normal RAG (Fix #3) | ECP:5 | **ECP:4 FH:1** ✅ |
| Q2 ORSP | Normal RAG (Fix #3) | FH:4 ECP:1 | **FH:3 ECP:2** ✅ |
| Q1 BIS (single-doc) | Normal RAG (Fix #3) | ECP:5 | ECP:5 (correctly unchanged) |

Q1 confirms that the cap doesn't fire when single-doc dominance is correct — important property.

## What we deliberately did NOT fix

The other 4 failure modes from the diagnostic suite (per [[2026-05-11_six-paradigm-failure-modes]]) were left in place:

| # | Failure mode | Why not fixed |
|---|---|---|
| 1 | Graph RAG keyword false positives | Paradigm-level limitation of keyword-based graph retrieval |
| 2 | Graph RAG provenance collapse | Initially planned as paradigm finding; later [[2026-05-13_lexical-graph-rework-option-b|reversed]] |
| 4 | PageIndex doc-selection too shallow | Deferred to doc-catalog work at 5+ docs |
| 6 | No cross-doc conflict detection | Decision B in [upgrade.md](../../upgrade.md) §6 — implemented separately (pending) |

## Alternatives Considered

For Fix #3:
- Hard per-doc cap (no fallback) — too rigid; single-doc queries would underfill
- MMR with embedding-similarity term — overkill; per-doc cap is much simpler and addresses the observed failure
- Doc-aware reranker — would require retraining; not warranted

For Fix #5:
- Interleave results (round-robin per doc) — slightly different but similar outcome
- Score-based fusion across trees — PageIndex doesn't natively produce comparable scores
- Per-doc-k allocation (chosen) — simplest, preserves doc-selection order

## Consequences

### Positive
- Cross-doc retrieval works correctly in 3 of the 4 diagnostic queries
- Validates that **half** the diagnostic failures were engineering, not paradigm
- Clarifies which failures are genuinely paradigm-level for the thesis findings

### Negative
- Slightly more code in two pipelines
- Minor latency overhead (reranker now scores all candidates, not just top-K — but the candidate count is small, <20)

## Related decisions

- [[2026-05-11_skip-graph-rag-schema-rework]] — context for which failures we *do* document vs fix

## Related concepts

- [[Per-Doc-Diversification]]
- [[Multi-Tree-Routing]]
- [[Diagnostic-Suite]]

## See also

- Implementation: [[Normal-RAG-Pipeline]], [[PageIndex-Pipeline]]
- Findings: [[2026-05-11_six-paradigm-failure-modes]]
