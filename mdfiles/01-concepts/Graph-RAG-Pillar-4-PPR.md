---
name: graph-rag-pillar-4-ppr
description: Pillar 4 — Personalized PageRank seeded on BM25 top-K entities, fused with BM25 ranks via Reciprocal Rank Fusion; closes the "relational-but-keyword-missing" failure mode
metadata:
  type: concept
---

# Graph RAG Pillar 4 — Personalized PageRank (PPR)

**Tags**: #engineering-fix #multi-doc #vectorless #graph-rag-pillar #graph-algorithms

## Definition

**Pillar 4** of the Round-3 Graph-RAG architecture rework: run **Personalized PageRank** (Neo4j GDS `gds.pageRank.stream`) seeded on the top-5 entities surfaced by [[Graph-RAG-Pillar-1-Lucene-BM25|Pillar 1 BM25]], then **fuse BM25 ranks with PPR ranks via Reciprocal Rank Fusion (RRF, k=60)** into a single unified entity ordering. Closes a *third* orthogonal failure mode: **relational-but-keyword-missing entities** — entities that have zero query-token overlap but sit one or two `:RELATES_TO` hops from the BM25 seeds. Fully **vectorless** — PageRank is a graph-topological algorithm, no embeddings involved.

Implemented 2026-05-25 after the user installed Neo4j GDS Library 2.27.0. Centrepiece write-up: [[2026-05-25_pillar-1-bm25-implemented-verified]] §"Pillar 4 IMPLEMENTED".

## Mechanism

BM25 ranks entities by *query-textual* relevance only. PPR ranks entities by *graph-structural* relevance to the seed set. Seeding PPR on BM25's top-K means: "given the entities the user's keywords point at, walk the graph and find which other entities are most strongly connected to them." RRF then blends the two rank lists with the canonical `1 / (k + rank)` formula, summing across both retrievers per entity. Entities found by *both* BM25 and PPR get the highest fused scores; PPR-only entities still contribute into the lower fused ranks.

Three primitives added:

1. [`graph_store.py`](../../src/graph_rag/graph_store.py) `_ensure_ppr_projection()` — lazy GDS projection of the `:Entity`-`:RELATES_TO` subgraph (6381 nodes / 6729 edges in `thesis-mdv2`), **UNDIRECTED** orientation so a *"supersedes"* relation makes both endpoints relevant when either is seeded. Idempotent — `gds.graph.exists` check before projecting.
2. [`graph_store.py`](../../src/graph_rag/graph_store.py) `search_by_ppr(seed_names, top_k, damping=0.85, max_iter=20)` — runs `gds.pageRank.stream` with `sourceNodes: $seeds`, hydrates results with mentions + relationships (same return shape as `search_by_keywords`).
3. [`graph_retriever.py`](../../src/graph_rag/graph_retriever.py) `_rrf_fuse(bm25_results, ppr_results, k=60)` — canonical RRF; carries both `bm25_score` and `ppr_score` through to the merged record plus the unified `rrf_score` used for downstream ordering.

`retrieve()` modified: after BM25, take top-5 entities as PPR seeds, run PPR with `top_k * 4`, RRF-fuse. The flattened `GraphSource.score` field uses `rrf_score` (fallback `bm25_score` for safety).

## Empirical effect — Q-3.1 smoke test

Seeded on BM25 top-5 for *"Which institutional official is responsible for oversight of research, sponsored projects, and technology transfer agreements at U-M?"*:

| Source | Entities surfaced (sample) |
|---|---|
| BM25-only | `transfer agreements`, `University of Michigan COI Policy for Research, Sponsored Projects, and Technology Transfer` |
| **PPR-only** ← *the new signal* | `outside activities, relationships, and interests`, `Payments`, `COI offices/committees`, `committee determination process`, `Proposal Approval Form (PAF)` |
| Both (highest RRF score) | `technology transfer agreements`, `Sponsored research agreements`, `Technology Transfer Licensing Agreements` |

The **PPR-only column** is the value-add: those entities have *zero* query-token overlap and BM25 cannot find them. PPR surfaces them because they're one-to-two `RELATES_TO` hops from the BM25 seed entities.

## Empirical effect — 14-question pilot

| Pilot run | Pillar 1+1.5+5 | Pillar 1+1.5+5+**4** |
|---|---:|---:|
| Total abstentions | 5 / 14 | 5 / 14 |
| **Correct abstentions** (`should_abstain` + did) | **1** | **2** ✅ |
| Unexpected abstentions (predicted no-abstain but did) | 3 | **2** ✅ |

Two real wins:

- **Q-3.2** — the long-standing relational case (*"Which committee makes ICOI recommendations?"*). Failed through all prior pillars (1, 1.5, 5). Post-Pillar-4: **correctly answers** *"The Institutional Conflicts of Interest Committee (ICOI Committee) makes the determination and recommendation on ICOIs at U-M."* PPR walked from BM25 seeds (`Final determinations and recommendations`, `ICOI Committee Determination`) to the ICOI Committee entity itself via `:RELATES_TO` edges.
- **Q-7.2** — predicted `should_abstain` (salary increase percentage range not in corpus). Pre-Pillar-4: invented detail. Post-Pillar-4: **correctly refuses** — *"I don't have enough information in the provided sources..."* — the PPR walk found no graph path to a salary-range answer, which is the right negative-evidence signal.

## Why this matters for the thesis

PPR closes a failure mode neither [[Graph-RAG-Pillar-1-Lucene-BM25|Pillar 1 BM25]] nor [[Graph-RAG-Pillar-5-Chunk-Direct|Pillar 5 chunk-direct]] can address:

- BM25 only finds entities matching query tokens — useless when the answer entity has different wording
- Chunk-direct only fires for questions with detectable modal/temporal structural patterns
- **PPR uses the graph's own relational structure as the retrieval signal** — exactly the thing Graph RAG is supposed to do uniquely well

This is the pillar most aligned with the *paradigm-strength* framing the thesis advocates: when a question is fundamentally relational ("X is responsible for Y"), Graph RAG's graph topology should win. Pillar 4 operationalises that intuition concretely.

## Cost

PPR is the dominant per-query cost in the four-pillar stack. From Pillar 9 trace on Q-3.2: `bm25=8.5ms` + `ppr_plus_rrf=62.1ms` + `diversify=0.0ms` + `chunk_direct=0.0ms` = **71.3ms total retrieval**. PPR projection itself is one-time (`_ensure_ppr_projection`); the per-query cost is just `gds.pageRank.stream` over the in-memory projection plus the result hydration.

## Code

- [`src/graph_rag/graph_store.py`](../../src/graph_rag/graph_store.py) — `_ensure_ppr_projection`, `search_by_ppr`, `drop_ppr_projection`
- [`src/graph_rag/graph_retriever.py`](../../src/graph_rag/graph_retriever.py) — `_rrf_fuse`, integration in `retrieve()`
- Smoke test: [`_test_pillar4_smoke.py`](../../_test_pillar4_smoke.py) — BM25 vs PPR vs RRF side-by-side on Q-3.1

## Infrastructure prerequisite

Requires Neo4j Graph Data Science (GDS) plugin **installed manually**. Was blocked until 2026-05-25 evening when the user installed via Neo4j Desktop → Plugins → Graph Data Science Library → Install → restart. `CALL gds.version()` should return ≥ 2.x. The blocker history is preserved in [[2026-05-25_pillar-1-bm25-implemented-verified]] §"Pillar 4 (PPR) — BLOCKED on GDS plugin".

## Related concepts

- [[Graph-RAG-Pillar-1-Lucene-BM25]] — PPR's seed source; the two pillars are paired
- [[Graph-RAG-Paradigm]] — the paradigm this strengthens
- [[Graph-RAG-Keyword-Brittleness]] — the broader failure-mode taxonomy PPR helps close
- [[Lexical-Graph-Schema]] — the `:RELATES_TO` edge structure PPR walks
- [[Edge-2024-GraphRAG]] — Microsoft GraphRAG uses community detection; PPR is a lighter-weight alternative
- [[Gutierrez-2024-HippoRAG]] — HippoRAG also uses PPR over a synonym-augmented graph (different mechanism, same primitive)

## See also

- Centrepiece finding: [[2026-05-25_pillar-1-bm25-implemented-verified]]
- Round-3 research that prescribed this fix: [[Graph-RAG-Round-3-Research-2026-05-20]]
- Neo4j GDS PageRank docs: https://neo4j.com/docs/graph-data-science/current/algorithms/page-rank/
