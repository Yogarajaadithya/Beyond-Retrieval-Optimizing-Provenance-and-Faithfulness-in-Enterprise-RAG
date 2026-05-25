# Decision: PageIndex P1 Fix — Doc Search by Description + TOC-titles (regenerate-at-init, no cache)

**Tags**: #decision #multi-doc

## Status

✅ Accepted; implemented in [`src/pageindex_rag/pipeline.py`](../../src/pageindex_rag/pipeline.py) and **verified on the 4-query diagnostic suite**. Took two steps: description-only (the research's primary recommendation) did **not** fix Q2/Q4; escalated to description + full section-title list (the research's pre-defined fallback), which did. See *Resolution* below.

## Date

2026-05-18

## Context

[[2026-05-18_pageindex-four-problems-classified]] classified P1 (doc-selection shallowness) as the only true engineering bug among PageIndex's four multi-doc problems, and the highest-leverage fix (it is the sole cause of the Q2/Q4 misroutes in the diagnostic suite).

**The bug**: [`pipeline.py`](../../src/pageindex_rag/pipeline.py) `_select_trees()` built each document's routing brief from `tree[0].get("summary")[:400]` — the **first top-level node's summary only**. For the Faculty Handbook that node describes only the Ann Arbor/Mission page-1 text, so the router never "sees" ORSP, international initiatives, etc. → wrong doc picked.

The deep research ([[PageIndex-At-Scale-Research-2026-05-18]]) identified VectifyAI's official **"Doc Search by Description"** as the SOTA vectorless routing signal at 3–10 doc scale: an LLM-generated one-sentence description computed from the *whole* tree, routed over `{doc_name, description}`.

## Decision

Replace the first-node-summary signal with a whole-TOC-derived one-sentence description per document:

1. `_generate_description(doc_name, tree)` — one GPT call over **every top-level node's title + summary** (the full TOC breadth, not node 0). This is the actual quality lever — it is what makes the routing signal representative of the whole document.
2. `_build_descriptions()` — runs on every multi-tree pipeline `__init__`, generating a fresh description per discovered tree. **No disk cache.**
3. `_select_trees()` routes the LLM over the descriptions; falls back to the old first-node summary only if generation failed (routing never hard-fails).

Single-tree mode is untouched (no routing needed). Stays fully vectorless.

## Resolution — escalated to description + TOC-titles (verified)

The description-only signal above was implemented and tested first. It did **not** resolve the Q2/Q4 misroutes (Q2 still `['FH']`, Q4 still `['ECP']`) — a one-sentence summary of a 145-page handbook washes out that FH *also* has an "International Initiatives" section and ECP *also* has an "Office of Research and Sponsored Projects (ORSP)" section. This is precisely the escalation the research pre-defined (transcript Recommendation #1).

**Escalation implemented**: added `_toc_titles()` (flattens every node title, indented by depth); `_select_trees()` routing signal is now **description + the full section-title list per doc**, and the prompt was rewritten to "include EVERY document that has at least one relevant section, not just the most obvious one". Verified on the 4-query suite:

| Query | Predicted | Description-only | + TOC-titles | Verdict |
|---|---|---|---|---|
| Q1 (BIS) | ECP | `['ECP']` | `['ECP']` | ✅ no regression |
| Q2 (ORSP) | FH+ECP | `['FH']` ❌ | `['FH','ECP']` | ✅ fixed |
| Q3 (compliance synth) | FH+ECP | `['ECP','FH']` | `['ECP','FH']` | ✅ no regression |
| Q4 (intl sharing) | FH+ECP | `['ECP']` ❌ | `['ECP','FH']` | ✅ fixed |

Full empirical detail in [[2026-05-18_pageindex-four-problems-classified]] (Resolution section). The description sentence is retained as the gist half of the signal; the section-title list is the high-specificity half. Both halves stay vectorless. The cost discussion below applies unchanged (TOC titles add prompt size, not LLM calls — still `N` description-generation calls per process, routing is still one call).

## The cost question (recorded explicitly for the professor)

> **Why this is recorded here**: the user explicitly stated cost is *not* a constraint for this thesis — quality/correctness is. This note preserves the cost-optimized alternative and the numbers, so the cost/quality tradeoff can be discussed if an examiner asks "isn't regenerating descriptions on every startup wasteful?"

- **Chosen (regenerate-at-init, no cache)**: `N` GPT calls (one per document, `N`=3 today, ≤10 at target) on every `PageIndexPipeline()` construction — i.e., every API server start/reload and every diagnostic run. With `temperature=0` the output is **deterministic**, so the description quality is *identical* to any cached variant. Justification: no cache-invalidation failure surface, simplest code, always consistent with the current tree.
- **Deferred alternative (lazy + disk cache)**: write descriptions to `data/pageindex/_doc_descriptions.json` keyed by doc_name with a `tree_mtime` staleness check; regenerate only when missing or the tree JSON is newer. Cost: ~`N` LLM calls **once**, then zero on subsequent starts. This was fully designed and could be reinstated in <1 hr if cost/startup-latency ever becomes a constraint (e.g., scaling well past 10 docs, or a cost-sensitive deployment). It produces a byte-identical description (temperature=0) — it is purely a cost/latency optimization, **not** a quality difference.

**Bottom line for the thesis**: the caching decision does not affect retrieval quality or any reported metric. The per-startup description-generation cost is `N` cheap completions (~120 output tokens each) and is a one-time-per-process offline-style cost, not a per-query cost — it does not enter the per-query latency/token tables.

## Alternatives Considered

| Option | Verdict |
|---|---|
| First top-level node's summary (status quo) | The bug — strictly worse than every documented PageIndex pattern |
| Doc Search by Description, regenerate-at-init (**chosen**) | Best correctness/robustness; cost irrelevant per user constraint |
| Doc Search by Description, lazy + disk cache | Quality-identical; deferred as the cost-optimized variant (documented above) |
| Separate build script (like tree-building) | Most explicit but adds an ingestion step to remember; hard-fails if forgotten |
| Doc Search by Semantics (vector DocScore) | **Rejected** — reintroduces embeddings, breaks the vectorless paradigm comparison |
| Full-TOC-titles routing signal | Viable alternative; description is cheaper at query time and equally faithful — kept as escalation if Q2/Q4 still misroute |

## Consequences

### Positive
- Router sees the whole document's topic coverage → fixes Q2/Q4 misroutes (to be verified)
- Stays vectorless — paradigm comparison intact
- No cache-staleness bug surface; deterministic and always tree-consistent

### Negative
- `N` LLM calls per pipeline construction (accepted — cost explicitly not a constraint; cost-optimized variant documented for reversal)
- Slightly slower multi-tree pipeline `__init__` (one-time per process, not per query)

## Related decisions

- [[2026-05-11_diagnostic-suite-fixes]] — Fix #5 (per-doc allocation) is the adjacent PageIndex routing fix; P1 here is the complementary doc-*selection* fix

## Related concepts

- [[Multi-Tree-Routing]] — the implementation this modifies
- [[PageIndex-Paradigm]]

## See also

- Finding: [[2026-05-18_pageindex-four-problems-classified]]
- Research: [[PageIndex-At-Scale-Research-2026-05-18]]
- Execution log: [upgrade.md](../../upgrade.md) §13 (2026-05-18 entry)
