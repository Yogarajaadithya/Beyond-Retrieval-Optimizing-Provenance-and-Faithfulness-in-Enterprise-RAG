# Per-Doc Diversification (MMR-lite)

**Tags**: #multi-doc #thesis-finding

## Definition

**Per-doc diversification** is a lightweight Maximal Marginal Relevance (MMR) variant we apply in [[Vector-RAG-Paradigm]]'s final retrieval step to prevent any single document from dominating the top-K results. It enforces a **60% per-doc soft cap** on results: no document may contribute more than `ceil(top_k * 0.6)` chunks to the final answer, unless removing them leaves us under top-K (in which case we fall back to highest-scored chunks regardless of doc).

Introduced as **Fix #3** of the diagnostic suite — see [[2026-05-11_six-paradigm-failure-modes]] and the corresponding [upgrade.md](../../upgrade.md) §13 entry.

## Why it was needed

Before diversification, the cross-encoder reranker would sometimes pull **all 5 top-K chunks from one document** even when the query touched multiple documents. Observed in diagnostic Q3 ("compliance responsibilities for research integrity AND export controls") — Normal RAG returned 5/5 chunks from Export Control Policy, completely missing Faculty Handbook's research-integrity perspective.

The cause: the reranker is very good at finding doc-specific keyword matches. "Export controls" produces high rerank scores on ECP chunks; those crowd out FH chunks even when both docs are relevant.

## How it works

Implementation in [`src/normal_rag/pipeline.py`](../../src/normal_rag/pipeline.py) — `_diversify_by_doc()` static method.

```python
@staticmethod
def _diversify_by_doc(candidates, top_k, max_per_doc_pct=0.6):
    if not candidates:
        return []
    
    cap = max(1, int(top_k * max_per_doc_pct + 0.5))  # ceil for top_k=5 → cap=3
    
    selected = []
    skipped = []
    doc_count = {}
    
    # Greedy pass: pick top-scored candidates, but skip if doc is at cap
    for c in candidates:
        doc = c.get("doc_name", "")
        if doc_count.get(doc, 0) >= cap:
            skipped.append(c)
            continue
        selected.append(c)
        doc_count[doc] = doc_count.get(doc, 0) + 1
        if len(selected) >= top_k:
            return selected
    
    # Underfilled fallback: take highest-scored skipped candidates
    for c in skipped:
        if len(selected) >= top_k:
            break
        selected.append(c)
    
    return selected[:top_k]
```

Key properties:
- **Greedy by reranker score**: walks candidates in score order
- **Soft cap, not hard cap**: if only one doc has candidates, falls back to filling from that doc (doesn't artificially pad with low-quality alternatives)
- **Score-order preserved within doc**: high-scoring chunks always come first for any given doc

## Important pipeline change for diversification to work

For diversification to have a *pool* to choose from, the reranker must score **more** candidates than `top_k`. Pre-fix, the reranker emitted only `top_k`, so by the time diversification ran, the doc-distribution was already locked.

Post-fix in [`src/normal_rag/pipeline.py`](../../src/normal_rag/pipeline.py):

```python
# Before fix: reranker emits only top_k
final_results = self.reranker.rerank(query, candidates, top_k=final_k)

# After fix: reranker scores ALL candidates; diversification picks top_k with doc balance
reranked = self.reranker.rerank(query, candidates, top_k=len(candidates))
final_results = self._diversify_by_doc(reranked, final_k)
```

## Behaviour analysis

| Case | Result |
|---|---|
| Single-doc dominant query (e.g., "What is BIS?" — clearly ECP) | All top-K from ECP (no FH-relevant content exists; cap doesn't bind) |
| Cross-doc balanced query (e.g., "compliance for research and exports") | 3 from one doc + 2 from another (cap binds) |
| Single doc has candidates only | Top-K all from one doc (skipped fallback kicks in) |

## Diagnostic results post-fix

From the re-run of the diagnostic suite after Fix #3:

| Diagnostic | Before fix | After fix |
|---|---|---|
| Q2 ORSP (shared entity) | FH:4 ECP:1 | FH:3 ECP:2 ✅ |
| Q3 cross-doc synthesis | ECP:5 | ECP:4 FH:1 ✅ |
| Q4 conflict probe | ECP:5 | ECP:4 FH:1 ✅ |
| Q1 BIS (single-doc) | ECP:5 | ECP:5 (correctly unchanged) |

Each "after fix" row shows the cap forcing at least one chunk from the second doc when the second doc has any relevant content.

## Why 60% specifically

60% cap → ceil(0.6 × 5) = 3 per doc for top_k=5. Tradeoffs:

- **50% (cap=3)**: equivalent to current setting at top_k=5; tighter at top_k=10 (cap=5)
- **60% (cap=3, current)**: forces diversification when reasonable
- **80% (cap=4)**: barely diversifies; ineffective in practice
- **100% (no cap)**: original broken behavior

60% is a reasonable middle: forces second-doc representation when available, but doesn't pad with low-quality chunks.

This parameter could itself be ablated in the thesis (e.g., compare diversification thresholds).

## Why it matters for the thesis

Per-doc diversification is one of two **paradigm-level fixes** introduced during multi-doc work (the other is [[Multi-Tree-Routing]] for PageIndex). It addresses a failure mode that doesn't exist at single-doc scale — diversification only matters when you have multiple docs.

The thesis can claim: "Vector RAG, at multi-doc scale, requires explicit per-doc diversification to prevent reranker-induced doc dominance. Without this, top-K results cluster in single docs even when the query spans multiple."

## Citations

- [[Carbonell-1998-MMR]] — original Maximal Marginal Relevance paper (Carbonell & Goldstein, SIGIR 1998); we use a simpler doc-diversity-only variant
- Our diversification is a domain-specific simplification (per-doc cap, no embedding-similarity terms) tuned to our use case

## Related concepts

- [[Vector-RAG-Paradigm]] — the paradigm this fix lives in
- [[Cross-Encoder-Reranking]] — the upstream stage whose doc-dominance this corrects
- [[Multi-Tree-Routing]] — analogous fix for PageIndex
- [[Query-Archetype-Taxonomy]] — multi-doc and cross-doc-synthesis archetypes are where diversification matters

## See also

- Decision: applied as part of [[2026-05-11_diagnostic-suite-fixes]]
- Finding: [[2026-05-11_six-paradigm-failure-modes]] (Failure #3)
- Implementation: [[Normal-RAG-Pipeline]]
