# Diagnostic Suite — Implementation

**Tags**: #implementation #thesis-finding

## Overview

The diagnostic suite is our test harness for surfacing multi-doc retrieval failures across all 3 paradigms. It runs 4 carefully-designed queries against [[Vector-RAG-Paradigm]], [[Graph-RAG-Paradigm]], and [[PageIndex-Paradigm]] and reports the per-doc breakdown of retrieved sources.

Main file: [`run_diagnostics.py`](../../run_diagnostics.py) at project root.

## The 4 diagnostic queries

Per [[Query-Archetype-Taxonomy]], each query tests a specific failure mode:

| # | Type | Query | Tests |
|---|---|---|---|
| Q1 | Doc-2-only fact | "What is the Bureau of Industry and Security (BIS) and what does it regulate?" | Per-doc retrieval finds correct doc |
| Q2 | Shared entity | "What role does the Office of Research and Sponsored Projects play at the University?" | [[Provenance-Collapse]] visibility |
| Q3 | Cross-doc synthesis | "What compliance responsibilities do UM faculty have for both research integrity and export controls?" | All 3 modes pull from both docs |
| Q4 | Conflict probe | "What are the conditions for sharing research outputs with international colleagues?" | Surfacing tension / Decision B |

Each is annotated with `predicted_docs` (which docs the answer should come from) for comparison against actual retrieval.

## Script structure

```python
QUERIES = [
    {
        "id": "Q1",
        "type": "Doc-2-only fact",
        "query": "What is the Bureau of Industry and Security (BIS)?",
        "predicted_docs": ["Export Control Policy ..."],
        "rationale": "BIS is pure ECP territory; FH has no reason to mention it",
    },
    # ... Q2, Q3, Q4
]

def normal_run(pipe, query):
    t0 = time.time()
    r = pipe.retrieve(query, top_k=5)
    return {
        "mode": "Normal RAG",
        "latency_ms": round((time.time()-t0) * 1000),
        "doc_breakdown": doc_breakdown([s.doc_name for s in r.sources]),
        "sources": [(s.doc_name, s.page_number, s.section[:60]) for s in r.sources],
    }

def graph_run(retriever, query):
    # similar shape but extracts entity_name + entity_type
    ...

def pageindex_run(pipe, query):
    # similar shape but tracks selected_docs (for multi-tree routing)
    ...

def main():
    # Initialize all 3 pipelines once
    normal = NormalRAGPipeline(use_bm25=True, use_fusion=True, use_reranker=True, ...)
    graph = GraphRetriever(top_k=5)
    pageindex = PageIndexPipeline()  # multi-tree mode
    
    for q in QUERIES:
        print(f"\n{q['id']} — {q['type']}")
        for runner, pipeline_arg in [(normal_run, normal), (graph_run, graph), (pageindex_run, pageindex)]:
            result = runner(pipeline_arg, q["query"])
            print(f"--- {result['mode']} ({result['latency_ms']}ms) ---")
            print(f"doc breakdown: {result['doc_breakdown']}")
            for src in result["sources"]:
                print(f"  [{short_doc}] p{page} | {label}")
```

## Output format

For each query × mode (3 × 4 = 12 cells):
- **Mode latency** (ms)
- **Doc breakdown** — count of sources per doc (e.g., `FH:3, ECP:2`)
- **Sources** — list of `(doc_name, page, section/entity)` for inspection
- For PageIndex: **selected_docs** (which trees were chosen)
- For Graph RAG: **keywords** extracted

## Why this harness exists

The diagnostic suite captures **paradigm-level failure modes that don't manifest at single-doc scale**. Specifically:

- [[Provenance-Collapse]] (Failure #2) is invisible at 1 doc — needs ≥2 docs sharing an entity
- Per-doc dominance in Vector RAG (Failure #3) needs multi-doc top-K
- Multi-tree routing in PageIndex (Failure #5) needs ≥2 trees
- Doc-selection shallowness (Failure #4) needs ≥2 doc summaries to choose from

Without this harness, the multi-doc upgrade work would lack a systematic way to verify what's working and what's not.

## What it does NOT include

By design, the harness is **retrieval-only**:
- No citation validation ([[Citation-Validator-G-Y-R]])
- No RAGAS evaluation
- No answer generation comparison

This focus keeps it fast (~10–15 min per full run) and isolates the variable of interest (retrieval correctness).

## Reproducibility

```bash
python run_diagnostics.py
```

Single command. Output written to stdout (and the background task log file when invoked via the harness).

Output is mostly deterministic (temperature=0 throughout), with minor latency variation. The doc-breakdown numbers are repeatable across runs.

## Latency

A full diagnostic run takes ~10–15 minutes. Per-query breakdown:

| Query | Normal RAG | Graph RAG | PageIndex | Total |
|---|---|---|---|---|
| Q1 (BIS, → ECP only) | ~1.4 s | ~2 s | ~5 s | ~9 s |
| Q2 (ORSP, → FH only) | ~1.1 s | ~0.5 s | ~100 s | **~102 s** |
| Q3 (compliance, → both) | ~1.3 s | ~0.6 s | ~8 s | ~10 s |
| Q4 (international research) | ~1.0 s | ~0.7 s | ~4 s | ~6 s |
| **Total** | ~5 s | ~4 s | ~117 s | ~130 s |

PageIndex dominates the wall-clock time when it routes to Faculty Handbook (large tree). The single Q2 routing to FH is ~100 s alone.

## Validation: actual vs predicted

After each run, we manually compare each cell to the predicted result. Example from Run #1 vs Run #2 (after Fix #3 and Fix #5):

| Query | Mode | Predicted | Run #1 (broken) | Run #2 (fixed) |
|---|---|---|---|---|
| Q3 | Normal RAG | FH+ECP | ECP:5 ❌ | ECP:4 FH:1 ✅ |
| Q3 | PageIndex | FH+ECP | ECP:5 ❌ | ECP:3 FH:2 ✅ |
| Q1 | Normal RAG | ECP | ECP:5 ✅ | ECP:5 ✅ (unchanged correctly) |

This level of diagnostic granularity is essential for the thesis to credibly claim per-paradigm characteristic behavior.

## Future extensions

- Add Q5–Q7 covering definitional / relational / negation archetypes (currently not represented)
- Add a 2/3-vote-style real-user query as Q5 (per [[2026-05-13_2-3-vote-query-failure-trace]])
- Optionally extend to measure faithfulness (currently retrieval-only)
- Optionally save per-run results to `results/` for cross-run comparison

## Related concepts

- [[Query-Archetype-Taxonomy]]
- [[Vector-RAG-Paradigm]], [[Graph-RAG-Paradigm]], [[PageIndex-Paradigm]]

## See also

- Finding: [[2026-05-11_six-paradigm-failure-modes]]
- Decision: [[2026-05-11_diagnostic-suite-fixes]]
