# Multi-Tree Routing (PageIndex)

**Tags**: #multi-doc #thesis-finding

## Definition

**Multi-tree routing** is our extension of [[PageIndex-Paradigm]] from single-doc to multi-doc operation. The vanilla PageIndex library supports one tree per pipeline instance. To handle our N-document corpus, we extended `PageIndexPipeline` to discover all cached trees at init, then at query time use an LLM to **select which 1–2 documents most likely contain the answer** before running tree-walk on those specific docs.

Introduced as **Change #3** of the multi-doc upgrade — see [upgrade.md](../../upgrade.md) §4.

## The original limitation

`PageIndexPipeline(pdf_path=PDF_PATH)` from vanilla PageIndex loads exactly one tree from one PDF. Multi-doc would require either:
- Multiple pipeline instances (one per doc) — clumsy, no doc routing
- A rewrite to load all trees and route queries to the right one(s)

We chose the rewrite.

## How it works

Implementation in [`src/pageindex_rag/pipeline.py`](../../src/pageindex_rag/pipeline.py). See [[PageIndex-Pipeline]] for full code-anchored details.

### Init phase

```python
def __init__(self, pdf_path: str | None = None):
    self.trees = {}      # doc_name → tree
    self.pdf_paths = {}  # doc_name → pdf_path
    
    if pdf_path is not None:
        # Single-tree mode (backward compat / CLI)
        ...
    else:
        # Multi-tree mode (default)
        self._discover_all_trees()
```

`_discover_all_trees()` scans `data/pageindex/*_tree.json`, loads each into a dict, locates the matching PDF by stem-search in `data/documents/`.

### Retrieve phase

```python
def retrieve(self, query, top_k=5):
    # Step A — LLM picks docs (skips if only 1 tree exists)
    if len(self.trees) == 1:
        selected_docs = list(self.trees.keys())
    else:
        selected_docs = self._select_trees(query)  # LLM call
    
    # Step B — tree-walk each selected tree (per-doc allocation)
    per_doc_k = ceil(top_k / len(selected_docs))
    raw_results = []
    for doc_name in selected_docs:
        per_doc = self.retriever.search(
            query=query,
            tree=self.trees[doc_name],
            pdf_path=self.pdf_paths[doc_name],
            top_k=per_doc_k,
        )
        raw_results.extend(per_doc)
    
    # Step C — clip to top_k overall
    raw_results = raw_results[:top_k]
```

### Tree-selection LLM prompt

`_select_trees(query)` builds a brief description of each doc (using the first top-level node's summary as a hint) and asks GPT-5.4:

```
"Given the user question and the list of available documents, decide which 
 document(s) most likely contain the answer. Pick 1 or up to 2 docs.

 User question: [query]

 Available documents:
 - Faculty Handbook: This page presents the University of Michigan's mission, ...
 - Export Control Policy: This partial document is an Export Control Program Manual ...
 - Procurement Policy: ...

 Return ONLY this JSON: {\"docs\": [\"doc name 1\", ...]}"
```

Returns: list of selected `doc_name`s.

## Two important sub-fixes

### Fix #5 — Per-doc allocation

Originally `top_k=top_k` was passed to each tree-walk, then results concatenated and clipped. This meant for 2 selected docs, Doc-A's 5 results came first, Doc-B's 5 came second, clip to 5 → all Doc-A.

Fix: allocate `per_doc_k = ceil(top_k / N_selected)` per doc, then clip overall. For top_k=5 and 2 selected docs, each gets up to 3, and we end up with 3+2 balanced.

Validated in [[2026-05-11_diagnostic-suite-fixes]] re-run: Q3 PageIndex went from ECP:5 to ECP:3 + FH:2 ✅.

### Backward compatibility

If user passes explicit `pdf_path`, single-tree mode kicks in — preserves the original PageIndex CLI behavior. Tests that exercised the single-tree code path still work.

## Where doc-selection sometimes fails

Per the diagnostic suite re-run, two cases where tree-selection picked the wrong doc:

| Query | What happened |
|---|---|
| Q2 (ORSP — "Office of Research and Sponsored Projects") | LLM picked only Faculty Handbook; missed ECP's mention on page 15 |
| Q4 (research-sharing internationally) | LLM picked only ECP; missed FH's "International Initiatives" section |

This is a **doc-selection shallowness issue**, not an allocation issue. The first-top-level-summary heuristic doesn't always capture all relevant topics in a doc. The deep research recommends a richer **doc catalog** ([upgrade.md](../../upgrade.md) §2 Change #1) for 5+ docs.

At 2–3 docs the current heuristic works well enough; at 5+ docs we'll need to upgrade to summaries that explicitly enumerate topic coverage.

## Latency observations

| Tree size | Tree-walk latency |
|---|---|
| ECP (36 nodes) | ~3 s |
| Procurement Policy (36 nodes) | ~3 s |
| Faculty Handbook (185 nodes) | ~100 s ⚠️ |

Tree-walk time scales with tree size. FH's 185 top-level nodes make it slow. The deep research notes parallelizing across selected trees with `asyncio.gather` as a future optimization candidate.

For the diagnostic suite, when FH is among the selected docs, the query takes ~100s. Mitigation: don't parallelize for now (keeps GPT rate-limit pressure low); plan to add parallelization at 5+ doc scale.

## Status update — 2026-05-18 research verdict

A Deep Research round + code check ([[PageIndex-At-Scale-Research-2026-05-18]], [[2026-05-18_pageindex-four-problems-classified]]) refined the two problems noted above. **The observations in the two sections above are preserved as the original diagnostic record; the verdicts below supersede their *interpretation*.**

- **Doc-selection shallowness (P1) — confirmed engineering bug, ✅ FIXED & verified.** The first-top-level-summary signal in [`pipeline.py`](../../src/pageindex_rag/pipeline.py) was *strictly worse than every documented PageIndex pattern*. Fixed in **two steps**: (1) VectifyAI's "Doc Search by Description" (one whole-tree-derived sentence per doc) — implemented but **still misrouted Q2/Q4**; (2) escalated to **description + full section-title list** per doc with an inclusive prompt — Q2 → `['FH','ECP']`, Q4 → `['ECP','FH']`, no Q1/Q3 regression. Stays vectorless. This supersedes both the "doc catalog at 5+ docs" framing *and* the *Where doc-selection sometimes fails* table above (those Q2/Q4 failures are now resolved). Full history: [[2026-05-18_pageindex-doc-description-routing]] (ADR), [[2026-05-18_pageindex-four-problems-classified]] (Resolution).
- **Latency (P2) — re-diagnosed.** The *Latency observations* table's implicit "tree-walk scales with tree size; parallelize later" framing is **wrong about the mechanism**. [`tree_retriever.py`](../../src/pageindex_rag/tree_retriever.py) already uses the **one-shot whole-tree** pattern (single LLM call), not iterative descent. The ~100s is GPT-5.4 reasoning-token *variance* on the over-flat 185-node FH prompt (same FH tree took 6.7s in Q3, 100s in Q2 — same run). **P2 collapses into the tree-granularity problem (P4)**, not a parallelization gap. `asyncio.gather` would help throughput across docs but is not the cause of the FH outlier.

## Why it matters for the thesis

Multi-tree routing is the only one of the three paradigms that **explicitly** uses an LLM call for doc routing. [[Vector-RAG-Paradigm]] retrieves blindly across all chunks; [[Graph-RAG-Paradigm]] retrieves via entity keyword match. PageIndex's hierarchical reasoning extends naturally to a meta-level: "which document's TOC should I navigate?"

This adds an interpretability and provenance angle the thesis can highlight: PageIndex's doc routing decision is itself a citation-able decision ("this question routes to Procurement Policy because…").

## Citations

- [[VectifyAI-PageIndex]] — original library; multi-tree routing is our extension
- No direct prior work on per-doc LLM routing for hierarchical retrieval

## Related concepts

- [[PageIndex-Paradigm]] — the paradigm this extends
- [[Per-Doc-Diversification]] — analogous multi-doc fix for Vector RAG
- [[Multi-Doc-Entity-Disambiguation]] — analogous concern for Graph RAG

## See also

- Implementation: [[PageIndex-Pipeline]]
- Decision: [[2026-05-11_multi-tree-routing-change-c]]
- Finding: [[2026-05-11_diagnostic-suite-fixes]]
