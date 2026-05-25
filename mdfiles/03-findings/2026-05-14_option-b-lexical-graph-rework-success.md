# Finding: Lexical-Graph Rework (Option B) Implemented + Verified

**Tags**: #thesis-finding #multi-doc

## Date

2026-05-14

## Summary

The [[2026-05-13_lexical-graph-rework-option-b|lexical-graph rework]] decided on 2026-05-13 has been **implemented and verified**. Graph RAG now succeeds on the 2/3-vote real-user query that previously failed ([[2026-05-13_2-3-vote-query-failure-trace]]). The thesis comparison is now based on a **canonical neo4j-graphrag-python-style implementation** rather than an outlier overwrite-on-MERGE schema.

## Implementation summary

### Schema change
From entity-property-based provenance to **[[Lexical-Graph-Schema|layered lexical graph]]**:

```
(:Document) ← :PART_OF ← (:Chunk) ← :MENTIONED_IN ← (:Entity) ←─ :RELATES_TO ─→ (:Entity)
```

Entity nodes stripped of per-doc provenance properties. Per-mention info now lives on :MENTIONED_IN edges to :Chunk nodes.

### Code changes
- [`src/graph_rag/graph_store.py`](../../src/graph_rag/graph_store.py): full rewrite. New methods `upsert_document`, `upsert_chunk`, modified `upsert_entity(entity, chunk_ids)` creating MENTIONED_IN edges. `upsert_relationship` MERGE key extended with `doc_name` (cross-doc relationships now separate edges). `search_by_keywords` returns nested mentions[] + relationships[].
- [`ingest_graph.py`](../../ingest_graph.py): orchestrates Document → Chunk → Entity. Pulls chunks from Qdrant (Normal RAG ingest is now a prerequisite). Builds page → chunk_ids index for efficient entity-chunk linking.
- [`src/graph_rag/graph_retriever.py`](../../src/graph_rag/graph_retriever.py): no more Qdrant chunk-fetch round trips. Flattens entity records to (entity, chunk) candidates. **Per-doc diversification (60% per-doc soft cap)** added (mirroring Normal RAG's Fix #3).

### State migration
- New Neo4j DB `thesis-mdv2` created.
- Old `thesis-multidoc` preserved as "before lexical-graph rework" snapshot.
- `.env` updated: `NEO4J_DATABASE=thesis-mdv2`
- All 3 docs re-ingested. Total compute: ~30 min.

## Final state of `thesis-mdv2`

| Metric | Value |
|---|---|
| Documents | 3 |
| Chunks | 702 (FH 585 + ECP 70 + Proc 47, matches Qdrant exactly) |
| Mentions (:MENTIONED_IN) | **26,082** |
| Entities | 5,145 |
| Relationships | 5,385 |

**Per-doc chunk coverage** (chunks with at least one entity mention):
- Faculty Handbook: 529/585 (90%)
- Export Control Policy: 68/70 (97%)
- Procurement Policy: **47/47 (100%)**

## Critical verification — provenance collapse fixed

Cypher search for entities containing "board of regents" — pre-rework vs post-rework:

| Entity name | Doc | Chunks (post-rework) |
|---|---|---|
| Board of Regents | Faculty Handbook | 80 |
| Bylaws of the Board of Regents | Faculty Handbook | 11 |
| **Board of Regents Bylaws 3.07 (2)(d)** | **Procurement Policy** | **7** |
| **Board of Regents** | **Procurement Policy** | **6** |
| **Board of Regents** | **Export Control Policy** | **4** |
| member of the Board of Regents | Faculty Handbook | 5 |

Pre-rework: same Cypher returned 15 entities, **all from Faculty Handbook only** (canonical [[Provenance-Collapse]] symptom). Post-rework: each doc has its own per-doc mentions preserved.

## Critical verification — 2/3-vote query

Query: *"What vote of the Board of Regents is required to enter a contract with a supplier affiliated with a university employee?"*

| Aspect | Pre-rework | Post-rework |
|---|---|---|
| Graph RAG result | ❌ "I don't have enough information..." | ✅ Source #4 contains exact `"2/3 vote of the Board of Regents"` |
| Latency | 3.1–4.8 s | **1.8 s** (no Qdrant round-trips) |
| Sources retrieved | 5 FH-only (no answer) | 3 Procurement + 2 FH (per-doc diversification ✓) |
| Top matched entity | Board of Regents (FH only) | **"supplier affiliated with the university employee"** (exact phrase from question, Procurement entity) |

## All 3 paradigms now succeed on the 2/3-vote query

| Paradigm | Result | Latency | Source #1 |
|---|---|---|---|
| Vector RAG | ✅ Succeeds | 3.1 s | Proc p3 "A. CONFLICTS OF INTEREST" chunk |
| **Graph RAG (post-rework)** | **✅ Succeeds** | **1.8 s** | Found via entity "supplier affiliated with the university employee" |
| PageIndex | ✅ Succeeds | 4.9 s | Proc p4 "Michigan Public Act 317 of 1968" |

The three-paradigm comparison is now grounded in a **canonical Graph RAG implementation**, not an outlier overwrite-on-MERGE schema.

## Thesis-strengthening implications

### 1. Reviewer-defensibility
A reviewer who's read [[Edge-2024-GraphRAG]] or the neo4j-graphrag-python docs cannot now dismiss our Graph RAG limitations as "implementation bugs" — our schema matches the production-canonical pattern.

### 2. The remaining limitation is genuine paradigm
After Option B, Graph RAG can REACH the Doc 3 page 3 chunk via entity routing. But the **rule itself** ("requires 2/3 vote when supplier is employee-affiliated") is still **not represented as graph structure**. It's retrieved as raw chunk text — equivalent to what Vector RAG does.

This makes the [[Body-Text-Rule-Limitation]] claim sharp: Graph RAG, even with the canonical schema, cannot lift conditional rules into graph structure. The literature confirms this is unsolved at production quality.

### 3. Per-doc diversification cross-paradigm pattern
The same 60% per-doc soft cap is now applied in both [[Per-Doc-Diversification|Vector RAG]] and Graph RAG (and [[Multi-Tree-Routing|PageIndex]] uses an analogous per-doc allocation). This is a **cross-paradigm finding**: at multi-doc scale, each retrieval paradigm needs an explicit doc-diversification mechanism — none handle it well by default.

## Latency observations

Graph RAG is now **the fastest** of the 3 paradigms (1.8 s on this query). Reasons:
- No Qdrant round-trips (chunks fetched in single Cypher query)
- 60% per-doc cap eliminates wasted candidates
- Pre-aggregation via COLLECT in Cypher means one round-trip per keyword

This is a stronger position than the prior "Graph RAG is slow at multi-doc scale" expectation.

## Known limitation post-rework — entity-to-chunk linking miss rate

~11% of entities had no matching chunks for their extracted page:
- Doc 1: 640 of 5,713 entities (11.2%)
- Doc 2: small percentage
- Doc 3: 43 entities

**Cause**: hierarchical chunks are tagged with the section's start page (not the page where every chunk's text actually lives). Entity from page 47 may not match any chunk tagged page=47 if the section started on page 45.

**Mitigation candidates** (deferred):
1. Match chunks by section name instead of just page_number
2. Have chunker emit a multi-page array per chunk
3. Re-page entities to match the chunk's start page

This is a thesis-flaggable limitation but doesn't break the core findings.

## What this finding adds

This is the **completion proof** for the Option B decision. The thesis can now claim:

> "We implemented the canonical lexical-graph pattern (per neo4j-graphrag-python's `LexicalGraphBuilder`), reaching parity with production Graph RAG systems. Post-implementation, Graph RAG succeeds on the 2/3-vote real-user query — at latency 1.8 s, faster than Vector RAG (3.1 s) or PageIndex (4.9 s). The body-text-rule limitation remains as a paradigm-level finding, citation-supported by Chung 2026, Horner 2025, Niklaus 2018, and the Microsoft GraphRAG documentation."

## Related concepts

- [[Lexical-Graph-Schema]] — the schema design
- [[Provenance-Collapse]] — the bug now fixed
- [[Body-Text-Rule-Limitation]] — the limitation remaining
- [[Graph-RAG-Paradigm]]
- [[Multi-Doc-Entity-Disambiguation]]

## See also

- Decision: [[2026-05-13_lexical-graph-rework-option-b]] — the design + rationale
- Finding: [[2026-05-13_2-3-vote-query-failure-trace]] — the pre-rework failure
- Finding: [[2026-05-14_three-paradigm-2-3-vote-comparison]] — the Vector + PageIndex baselines
- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]] — the research that drove this decision
