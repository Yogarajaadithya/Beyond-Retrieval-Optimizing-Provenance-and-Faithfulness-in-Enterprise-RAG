---
name: graph-rag-phase-a-multi-channel-retrieval
description: Phase A — lift Graph RAG's entity-mediation ceiling with three fused VECTORLESS retrieval channels (entity-mediated BM25+PPR, always-on chunk-direct BM25, chunk-in-PPR), query-routed RRF fusion, query-type-aware diversification, and a direct-channel floor. Recovers prose attribute-facts/rules the entity-only path could not reach.
metadata:
  type: concept
---

# Graph RAG Phase A — Multi-Channel Vectorless Retrieval

**Tags**: #engineering-fix #vectorless #graph-rag #multi-doc #thesis-finding

## Definition

**Phase A** is the first stage of the Graph-RAG quality-improvement program that responds to the [[2026-06-01_full_100q_evaluation_report|48/100 benchmark result]]. It re-architects Graph RAG retrieval from a single entity-mediated path into a **three-channel, retrieve-then-fuse** pipeline — while staying **fully vectorless** (BM25 + Personalized PageRank only, no embeddings). It directly attacks the **entity-mediation ceiling**: the dominant failure mode where an answer lives in policy prose (an attribute, a deadline, a rule) that was never extracted as an entity/relationship, so the entity-only retriever cannot reach it. The diagnosis and the menu of vectorless fixes come from [[2026-06-01-graphrag-attribute-fact-fixes|the attribute-fact research sweep]].

Implemented 2026-06-02. Centrepiece write-up: [[2026-06-02_phaseA-multichannel-retrieval-graphrag]].

## The problem it solves

[[Body-Text-Rule-Limitation]] and the factual-attribute weakness both reduce to one thing: **entity-mediated retrieval can only answer from what was materialised as graph nodes/edges.** Most policy facts ("submit lobbying reports four times per year", "report within 24 hours", "completed six years of service") live in prose, anchored to no entity name. The old retriever (BM25 on entity names → PPR → flatten to those entities' chunks) systematically missed them, producing abstentions. The research confirms this is an **ingestion-shaped limitation surfacing as a retrieval miss**, and that it is fixable vectorlessly without re-extraction — which is exactly Phase A's remit.

## Mechanism — three channels, fused at the chunk level

All channels run over the existing `thesis-mdv2` [[Lexical-Graph-Schema|lexical graph]]; none use vectors.

### Channel 1 — entity-mediated (the pre-Phase-A path)
BM25 on `Entity.name` ([[Graph-RAG-Pillar-1-Lucene-BM25|Pillar 1]]) → seed [[Graph-RAG-Pillar-4-PPR|Personalized PageRank]] on the top-5 BM25 entities → [[Reciprocal-Rank-Fusion|RRF]]-fuse → flatten each fused entity to the chunks it is `:MENTIONED_IN`. Strongest on relational queries. Unchanged from the four-pillar stack.

### Channel 2 — chunk-direct BM25 (always-on)
Lucene BM25 **directly on `Chunk.text`** (`chunk_text_ft` index), run for **every** query — generalising [[Graph-RAG-Pillar-5-Chunk-Direct|Pillar 5.3]] from a tag-gated path into an always-on channel. This is the single biggest recall fix: a prose fact whose chunk text lexically matches the query surfaces regardless of entity extraction. The deadline/modal **tagged** sub-channel (`has_deadline`/`has_modal`) is retained as a high-weight boost so the verified Pillar-5.3 cases (Q-1.1) still fire.

### Channel 3 — chunk-in-PPR (HippoRAG-2 Tier 1)
A new **heterogeneous** GDS projection of `:Entity` **and** `:Chunk` nodes over `:RELATES_TO` + `:MENTIONED_IN` (both UNDIRECTED). PPR seeded on the BM25 entities lets mass flow entity → neighbour-entity → the chunks those entities are mentioned in, so a prose chunk **structurally near** the query's entities surfaces even with **zero keyword overlap**. This is the complement to Channel 2: lexical recall (Ch2) + structural recall (Ch3). Kept on its own projection so Pillar 4's verified entity-only PPR behaviour is unchanged.

### Fusion + routing + diversification + floor
- **Chunk-level RRF** (`_rrf_fuse_chunks`, k=60): the three channels vote on the same unit — a `chunk_id`. A chunk surfaced by several channels accrues RRF mass.
- **Query router** (`_route_query`, zero-LLM, lexical): classifies the query `factual` / `relational` / `balanced` and sets **per-channel RRF weights**. Factual → the independent precision channel (direct) dominates; relational → the graph channels (entity + chunk-PPR) dominate. This is an Adaptive-RAG-style move and prevents the two *correlated* graph channels from out-voting the independent exact-match channel.
- **Query-type-aware diversification**: factual lookups (single-doc answer) take the top-k fused chunks directly; relational/multi-hop (cross-doc synthesis) keep the [[Per-Doc-Diversification|per-doc cap]].
- **Direct-channel floor**: a guaranteed top-K slot for the #1 chunk-direct BM25 hit when its score clears a confidence threshold (≥6.0) and it was displaced. Closes the residual relational/multi-hop regressions where the answer chunk ranked #1 by direct BM25 but lost the RRF vote to correlated graph consensus.

## Why it stays vectorless

Every channel is BM25 (Lucene sparse) or Personalized PageRank (graph-structural). No embedding model, no dense index, no cross-encoder. The chunk-in-PPR channel is HippoRAG-2's passage-ranking idea **minus its embedding-based query→node linker** — our Lucene BM25 + [[Graph-RAG-Pillar-1-Lucene-BM25|acronym extractor]] already do that linking lexically. So Phase A preserves the [[Graph-RAG-Paradigm|vectorless invariant]] that keeps the three-paradigm thesis comparison clean (and keeps [[2026-05-25_defer-pillar-7-hybrid-retriever|Pillar 7]] deferred).

## Empirical effect

On the 100-question verified benchmark, Phase A lifts Graph RAG correctness with the gain concentrated **exactly where predicted** (factual + relational prose facts) and citation faithfulness **improving** (GREEN up, RED down) despite answering far more questions — more recall produced *less* over-claim, because the model now cites the real answer chunk instead of inferring from `:RELATES_TO`. Full numbers, the 21-flip verification, and the regression analysis are in [[2026-06-02_phaseA-multichannel-retrieval-graphrag]].

The residual cost is on **unanswerable** questions (a recall-vs-abstention tradeoff): with abstentions down sharply, Graph RAG attempts more, and on genuinely-unanswerable questions it sometimes narrates a topically-adjacent fact before refusing. Verification showed most of these are **honest abstentions mislabeled by the abstention detector**, not confabulations — the genuine fix is a Phase C confidence/abstention gate, not anything in Phase A.

## Ablation hooks

`GraphRetriever.__init__` exposes `use_entity` / `use_ppr` / `use_chunk_direct` / `use_chunk_ppr` so the [ablation runner](../../config/experiments/) can isolate each channel's contribution — the per-channel lift is itself thesis material (which channel recovers which question class).

## Code

- [`src/graph_rag/graph_store.py`](../../src/graph_rag/graph_store.py) — `_ensure_chunk_ppr_projection`, `search_chunks_by_ppr` (hetero Entity+Chunk PPR)
- [`src/graph_rag/graph_retriever.py`](../../src/graph_rag/graph_retriever.py) — `_route_query`, `_rrf_fuse_chunks`, `_chunk_source_from_hit`, the multi-channel `retrieve()`, the `DIRECT_FLOOR_MIN_SCORE` floor
- Eval runner: [`_run_graph_eval_phaseA.py`](../../_run_graph_eval_phaseA.py) · flip verification dump: [`data/test_set/_phaseA_flips.json`](../../data/test_set/_phaseA_flips.json)

## Related concepts

- [[Graph-RAG-Pillar-1-Lucene-BM25]] — Channel 1 + Channel 2 reuse its Lucene indexes
- [[Graph-RAG-Pillar-4-PPR]] — Channel 1's entity PPR; Channel 3 extends the idea to chunks
- [[Graph-RAG-Pillar-5-Chunk-Direct]] — Channel 2 generalises this from tag-gated to always-on
- [[Reciprocal-Rank-Fusion]] — the fusion primitive, now applied at chunk granularity
- [[Per-Doc-Diversification]] — now query-type-aware
- [[Body-Text-Rule-Limitation]] — the prose-fact ceiling Phase A lifts (for the lexically/structurally reachable subset)
- [[Graph-RAG-Paradigm]] — the paradigm this strengthens
- [[2026-05-25_defer-pillar-7-hybrid-retriever]] — the vectorless invariant Phase A preserves

## See also

- Centrepiece finding: [[2026-06-02_phaseA-multichannel-retrieval-graphrag]]
- Research basis: [[2026-06-01-graphrag-attribute-fact-fixes]]
- The result it responds to: [[2026-06-01_full_100q_evaluation_report]]
- HippoRAG / Microsoft GraphRAG / Adaptive-RAG sources cited in the research note
