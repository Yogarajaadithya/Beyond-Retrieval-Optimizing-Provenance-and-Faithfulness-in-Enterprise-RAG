---
name: 2026-06-01-graphrag-attribute-fact-fixes
description: Web research (5-angle parallel sweep) on how to fix Graph RAG's 48/100 failure on prose attribute-facts and rules not captured as entity triples. Converges on: it's an ingestion problem; the canonical hybrid fix breaks vectorless; three vectorless solutions exist, the cheapest reusing our existing Pillar 4 PPR.
metadata:
  type: reference
---

# Research: Fixing Graph RAG's Attribute-Fact / Body-Text Ceiling (vectorless)

**Date**: 2026-06-01
**Trigger**: Graph RAG scored 48/100 on the full benchmark ([[2026-06-01_full_100q_evaluation_report]]); diagnosis showed ~33 of 35 misses were *retrieval misses* — the answer is a prose attribute/rule (e.g. "committee has 9 members", "report within 24 hours") not anchored to any extracted entity, so the entity-graph retrieval can't reach it.
**Method**: 5 parallel web-search agents (Microsoft GraphRAG, LightRAG, HippoRAG, Neo4j GraphRAG, AutoSchemaKG, GraphCompliance, Dense-X, GraphReader, Adaptive-RAG, etc.), 85 searches/fetches. Raw: [`data/test_set/_graphrag_fix_research.json`](../../data/test_set/_graphrag_fix_research.json).

## The one-line diagnosis the literature confirms

**It is an ingestion problem, not a retrieval problem.** Our graph stores `(subject, relation, object)` triples, so attribute facts, conditional rules, deadlines, and procedural obligations that live in prose are *never materialized as graph-addressable units*. Every solution family traces back to this. The literature also independently confirms the failure: **pure GraphRAG underperforms vector RAG on simple factual/local lookups** (multiple 2024–2026 benchmarks) — exactly our result.

## The canonical industry fix — and why we can't use it

**Hybrid graph + vector retrieval** (Neo4j `HybridCypherRetriever` / `VectorCypherRetriever`, GraphRAG+vector fusion) is the mainstream answer and it works. **But every variant adds a dense-embedding index** — the literal thing the thesis forbids to keep the 3-paradigm comparison clean. This collapses into the project's already-deferred **[[2026-05-25_defer-pillar-7-hybrid-retriever|Pillar 7]]**. So: known to work, intentionally off-limits here. Worth one paragraph in the thesis as "the standard fix we deliberately did not take, and why."

## Three VECTORLESS solutions (ranked for our stack)

### 🥇 Tier 1 — HippoRAG-2-style "chunks reachable by PPR" (highest leverage, lowest cost)

**Independently flagged as the #1 move by TWO of the five research angles.** We already have everything: `Chunk←MENTIONED_IN←Entity` edges *and* BM25-seeded Personalized PageRank ([[Graph-RAG-Pillar-4-PPR|Pillar 4]]). The only change: **include Chunk nodes in the PPR-reachable projection** (and add a node→passage membership/specificity weighting), so a prose fact's chunk gets ranked by *structural proximity to the query's seed entities* even when the fact itself matches no entity name.

- **Mechanism**: PPR mass flows from BM25-seed entities → their `:RELATES_TO` neighbours → the chunks those entities are `MENTIONED_IN`. A chunk near several relevant entities scores high and surfaces, carrying its prose (attributes/rules) to the LLM.
- **Preserves vectorless**: YES — PPR + BM25 only, no embeddings (HippoRAG's own embedding bits are for query→node linking and synonym edges, which our Lucene BM25 + acronym extractor already replace).
- **Cost**: LOW — extend the existing GDS projection + `_rrf_fuse`; reuses Pillar 4 + Pillar 5 plumbing. ~half a day.
- **Source**: HippoRAG (NeurIPS 2024) / HippoRAG 2 (ICML 2025), Gutiérrez et al.

### 🥈 Tier 2 — Claim / Proposition / Compliance-unit extraction layer (bigger win, more work)

Add a **construction-time extraction pass** that turns prose facts into first-class graph nodes, indexed by our existing Lucene BM25:

- **Microsoft GraphRAG `extract_claims`** (production-proven, off by default): a second LLM pass pulls "covariates" — factual statements about entities with status + time-bounds + source span. A claim like *"X must report within 24 hours"* becomes a `:Claim` node anchored to its entity + chunk. **Vectorless. Medium cost.** Bonus: its source-span field feeds our exact-provenance contribution.
- **GraphCompliance ⟨Subject, Condition, Constraint, Context⟩ tuples** (arXiv 2510.26309, Oct 2025): *purpose-built for policy/regulatory corpora — our exact domain.* Formalizes each obligation into a 4-tuple (actor / triggering conditions / the "shall do Y within N" constraint / context). Materializes conditional rules + deadlines as queryable nodes. **Vectorless** (policy-graph construction is purely symbolic). Medium-high cost.
- **Dense-X / proposition nodes** (atomic self-contained statements as nodes) and **AutoSchemaKG event triples** (model "must take an oath" as an event, not an entity pair; reports >90% info-preservation vs ~70% entity-only) — same idea, different granularity. Extraction is vectorless; we'd index with BM25.

This is the *deepest* fix (it attacks the root cause), and **GraphCompliance is the most thesis-aligned** because it's literally designed for enterprise policy text. It would also be excellent thesis Future-Work / Contribution material.

### 🥉 Tier 3 — Query routing (cheap complement, not a standalone fix)

Extend our existing `_classify_question` (Pillar 5 already routes deadline/modal questions to chunk-direct) into a fuller **Adaptive-RAG-style router**: classify "attribute-lookup" questions and send them to the BM25-on-chunk-text path *first*, bypassing the entity graph. **Vectorless, cheap** (zero-shot GPT-5.4 classifier or a lexical TF-IDF classifier). Best used *with* Tier 1, not instead of it.

## Recommendation for the thesis

1. **Implement Tier 1 (chunk-in-PPR)** — small, vectorless, reuses Pillar 4, directly recovers the recoverable misses (the 30 questions Normal/PageIndex got that Graph missed). Highest leverage per hour.
2. **Frame Tier 2 (claim/compliance extraction) as the principled deeper fix + Future Work** — and optionally run a small GraphCompliance-style pilot to show it materializes the rule-facts (this would be a genuine contribution, not just a patch).
3. **Cite Tier 3 routing** as the cheap operational complement.
4. **Report the hybrid (Pillar 7) as the deliberately-not-taken canonical fix** — its existence + our refusal to use it is itself part of the vectorless-comparison story.

The clean thesis narrative: *"Graph RAG's prose-fact ceiling is an ingestion limitation, not a retrieval one. The industry fixes it by adding vectors (which we exclude by design); but it is also fixable vectorlessly — by making chunks PPR-reachable (cheap) and by extracting prose rules into the graph as claim/compliance nodes (principled). We demonstrate the former and propose the latter as future work."*

## Related

- [[2026-06-01_full_100q_evaluation_report]] — the 48/100 result this research responds to
- [[Body-Text-Rule-Limitation]] — the named limitation; this research is the "how to lift it" companion
- [[Graph-RAG-Pillar-4-PPR]] — the PPR machinery Tier 1 extends
- [[Graph-RAG-Pillar-5-Chunk-Direct]] — the chunk-direct + question-class routing Tier 3 extends
- [[2026-05-25_defer-pillar-7-hybrid-retriever]] — the hybrid fix, deliberately deferred
- [[Graph-RAG-Round-3-Research-2026-05-20]] — the prior Graph RAG research round

## Key sources

- HippoRAG (NeurIPS 2024) / HippoRAG 2 (ICML 2025) — PPR passage retrieval
- Microsoft GraphRAG (Edge et al. 2024, arXiv:2404.16130) — claims/covariates + global search
- GraphCompliance (arXiv:2510.26309, 2025) — policy obligation 4-tuples
- AutoSchemaKG (Bai et al. 2025, arXiv:2505.23628) — event triples + schema induction
- Dense X Retrieval — proposition indexing
- Adaptive-RAG (NAACL 2024) — query-complexity routing
- Neo4j GraphRAG retrieval patterns (vectorless = Text2Cypher + community-summary; vector = basic/parent-child/graph-enhanced)
