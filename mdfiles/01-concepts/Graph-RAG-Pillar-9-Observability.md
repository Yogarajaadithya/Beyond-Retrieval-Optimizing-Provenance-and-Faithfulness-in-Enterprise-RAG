---
name: graph-rag-pillar-9-observability
description: Pillar 9 — per-query JSON trace logger capturing every retrieval pillar's intermediate state plus answer-stage citation validation; toggle via GRAPH_RAG_TRACE=1, off by default
metadata:
  type: concept
---

# Graph RAG Pillar 9 — Observability + Answer-Stage Validation

**Tags**: #engineering-fix #evaluation #graph-rag-pillar #professor-requirement

## Definition

**Pillar 9** of the Round-3 Graph-RAG architecture rework: a per-query JSON **trace logger** that captures every retrieval pillar's intermediate state (BM25 top, PPR seeds, PPR top, RRF fused, final sources, per-phase timings) plus an **answer-stage citation validator** (parses `[Source N]` markers, computes coverage, flags hallucinated source indices). Writes to `logs/graph_rag/<timestamp>_<slug>.json` when env var `GRAPH_RAG_TRACE=1` is set. **Off by default** — production queries pay zero overhead.

Implemented 2026-05-25. Centrepiece write-up: [[2026-05-25_pillar-1-bm25-implemented-verified]] §"Pillar 9".

## Why this exists — the professor's specific request

From [[CLAUDE.md]] *Professor's Specific Requests* (Prof. Dr. Iftikhar Ahmed, 2026 supervision):

> *"Logging — what the model did, the steps, how it arrived at conclusion."*

The trace file IS the per-query step-by-step record. Every retrieval decision the four-pillar stack made for a given question is captured in the JSON so the thesis can show *how* the system reached its answer, not just the answer itself.

## What the trace captures

| Field | Contents | Source pillar |
|---|---|---|
| `keywords` | post-extraction tokens (acronym-first ordering visible) | Pillar 1 / 1.5 |
| `chunk_direct_tags` | which `has_deadline` / `has_modal` classes triggered | Pillar 5.3 |
| `chunk_direct_top` | top-10 chunk-direct BM25 hits with doc/page/section/tag flags | Pillar 5.2 / 5.3 |
| `bm25_top` | top-10 entity-mediated BM25 hits (name + type + score) | Pillar 1 |
| `ppr_seeds` | the 5 BM25 entity names that seeded PageRank | Pillar 4 |
| `ppr_top` | top-10 PPR entities with `ppr_score` | Pillar 4 |
| `rrf_top` | top-10 RRF-fused entities with both component scores | RRF helper |
| `final_sources` | post-diversification top-K with all provenance fields | — |
| `timings_ms` | per-phase wall-clock: `chunk_direct` / `bm25` / `ppr_plus_rrf` / `diversify` / `total` | — |
| `answer` | the full LLM response | — |
| `answer_validation` | citations parsed + coverage analysis (see below) | — |
| `tokens` | prompt + completion + llm_calls | — |

## Answer-stage citation validation

`validate_answer_citations(answer, sources)` in [`src/graph_rag/trace_logger.py`](../../src/graph_rag/trace_logger.py) parses `[Source N]` markers from the LLM answer and reports:

- `citations_count` — total `[Source N]` markers (with duplicates)
- `unique_sources_cited` — list of unique N values
- `all_citations_valid` — every N falls within 1..len(sources)
- `invalid_citations` — Ns that exceed the retrieved source list (hallucinated source indices)
- `uncited_sources` — retrieved sources never referenced in the answer
- `citation_coverage` — `n_unique_cited / max(1, len(sources))`, a soft signal of retrieval over-fetch

`citation_coverage` is a soft Green/Yellow/Red precursor: high coverage with `all_citations_valid=True` suggests genuine grounding; low coverage suggests either retrieval over-fetched or the LLM ignored evidence.

## Sample trace — Q-3.2

Running with `GRAPH_RAG_TRACE=1` on *"Which committee makes final ICOI recommendations at U-M?"* produced:

```
retrieval.timings_ms:
  chunk_direct:  0.0 ms
  bm25:          8.5 ms
  ppr_plus_rrf: 62.1 ms
  diversify:     0.0 ms
  total:        71.3 ms

bm25_top  (first 5):  Final determinations and recommendations  (5.98)
                      ICOI Committee                            (5.96)
                      ICOI Committee Determination              (5.28) ...

ppr_top   (first 5):  ICOI Committee                            (0.266)
                      Final determinations and recommendations  (0.244)
                      "Records of requests brought to the ICOI Committee
                       and recommendations made by the ICOI Committee"  (0.222)

answer_validation:
  citations_count:        6
  unique_sources_cited:   [1, 2]
  all_citations_valid:    True
  uncited_sources:        [3, 4, 5]
  citation_coverage:      0.4

tokens: {prompt: 1004, completion: 162, llm_calls: 1}
```

This trace shows PPR is the dominant cost (62 of 71 ms), the LLM grounded on only 2 of 5 retrieved sources (coverage 0.4 — retrieval over-fetched, but the answer is correct), and no source indices were hallucinated.

## Three concrete thesis uses

1. **Professor's logging requirement** — the trace file IS the step-by-step record.
2. **Per-pillar attribution in ablation analysis** — for each pilot question, read off whether the answer came from chunk-direct vs entity-mediated, whether PPR or BM25 surfaced the winning entity, and the relative time cost of each pillar. Lets the thesis report *which pillar earned which win*.
3. **Citation-coverage as a [[Citation-Faithfulness-Grading|Green/Yellow/Red]] precursor metric** — measurable across all paradigms (Normal, Graph, PageIndex) when each gets its own trace logger.

## Off-by-default design

Both module-level `TRACE_ENABLED` flags ([`graph_retriever.py`](../../src/graph_rag/graph_retriever.py), [`pipeline.py`](../../src/graph_rag/pipeline.py)) read `os.getenv("GRAPH_RAG_TRACE") == "1"` at import time. When unset:
- `retrieve()` skips every trace-capture block via `if TRACE_ENABLED:` guards
- `GraphRetrievalResult.trace` stays `{}` (empty dict)
- `pipeline.query()` skips the `write_trace(...)` call
- No log files written, zero overhead

Verified by running a query with `GRAPH_RAG_TRACE` unset → `r.retrieval.trace == {}`, log files unchanged.

## Failure-safe wrapping

The `write_trace(...)` call in [`pipeline.py`](../../src/graph_rag/pipeline.py) is wrapped in `try/except` — trace logging failure prints a warning but never breaks query serving. Observability is a side-effect, not part of the answer-path contract.

## Code

- [`src/graph_rag/trace_logger.py`](../../src/graph_rag/trace_logger.py) — NEW module: `validate_answer_citations()`, `write_trace()`, `_slug()`
- [`src/graph_rag/graph_retriever.py`](../../src/graph_rag/graph_retriever.py) — `TRACE_ENABLED` flag, `_now_ms()`, `GraphRetrievalResult.trace` field, instrumentation in `retrieve()`
- [`src/graph_rag/pipeline.py`](../../src/graph_rag/pipeline.py) — `TRACE_ENABLED` flag, `write_trace` call after generation

## Related concepts

- [[Citation-Faithfulness-Grading]] — `citation_coverage` is a Green/Yellow/Red precursor signal
- [[Graph-RAG-Pillar-1-Lucene-BM25]] / [[Graph-RAG-Pillar-4-PPR]] / [[Graph-RAG-Pillar-5-Chunk-Direct]] — the three retrieval pillars whose intermediates Pillar 9 captures
- [[Test-Dataset-Pilot]] — the test set the trace logger will produce per-question traces for once scale-up happens
- [[Query-Archetype-Taxonomy]] — each archetype's expected `chunk_direct_tags` pattern is a predictable trace shape

## See also

- Centrepiece finding: [[2026-05-25_pillar-1-bm25-implemented-verified]] §"Pillar 9"
- Round-3 research: [[Graph-RAG-Round-3-Research-2026-05-20]]
- Sample trace file: `logs/graph_rag/20260525_143534_which-committee-makes-final-icoi-recommendations-at-u-m.json` (created during smoke test)
