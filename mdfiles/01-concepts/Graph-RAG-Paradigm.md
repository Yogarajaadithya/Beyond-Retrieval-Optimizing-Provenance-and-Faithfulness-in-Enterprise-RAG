# Graph RAG Paradigm

**Tags**: #paradigm #provenance #multi-doc

## Definition

Graph RAG is a retrieval paradigm that pre-extracts a structured knowledge graph from documents — typically entities and relationships — and at query time traverses that graph to find relevant context. Unlike [[Vector-RAG-Paradigm]] which retrieves by similarity, Graph RAG retrieves by *structural relationships* among entities.

Our implementation uses GPT-5.4 for LLM-based entity-relationship extraction and Neo4j for graph storage.

## How we use it

Full implementation in [`src/graph_rag/`](../../src/graph_rag/). See [[Graph-RAG-Pipeline]].

### Ingestion
1. For each page of each document, GPT-5.4 reads the page text and produces JSON:
   - Entities: `{name, type, text_span}` with type drawn from a soft taxonomy (Role, Department, Policy, Benefit, Process, Requirement, Committee, Duration, Organization, Regulation, License, Country, or any other appropriate)
   - Relationships: `{source, target, relation, text_span}` where source/target are entity names
2. Each entity and relationship carries provenance: `{doc_name, page_number, section, text_span}`
3. Stored in Neo4j with the schema `(:Entity {name, type, ...provenance})-[:RELATES_TO {relation, ...provenance}]->(:Entity)`
4. Constraint: `e.name IS UNIQUE` — entity name is the merge key (see [[Provenance-Collapse]])

### Retrieval
1. Extract keywords from query (remove stopwords)
2. For each keyword: Cypher search `WHERE toLower(e.name) CONTAINS $kw OR toLower(e.text_span) CONTAINS $kw`
3. For each matched entity, fetch 1–2 hop subgraph
4. **Chunk enrichment** ([[Chunk-Enrichment]]): for each entity, fetch chunks from `(page_number, doc_name)` from the Qdrant store, replacing the short `text_span` with full chunk text
5. Format as `[Source N]` blocks → GPT-5.4 answers with inline citations

## Why it matters

Graph RAG is the **structural alternative** to Vector RAG in the thesis comparison. It claims to excel where similarity-based retrieval fails — multi-source relational reasoning.

It also reveals **two paradigm-level limitations** that are central thesis findings:
- [[Provenance-Collapse]] — at multi-doc scale, entity uniqueness by name collapses shared entities' provenance
- [[Body-Text-Rule-Limitation]] — conditional clauses in body text don't naturally become graph relationships

## Strengths and weaknesses (thesis-relevant)

| Strength | Why |
|---|---|
| Relational queries ("Who approves X?") | Entity-relationship structure mirrors query structure |
| Entity-anchored questions | Direct entity lookup is fast and accurate |
| Cross-section reasoning when relationships exist | Graph traversal connects distant entities |

| Weakness | Why | Status (originally — preserved as historical record) |
|---|---|---|
| Keyword false positives | Cypher substring match has no semantic understanding | Paradigm limitation |
| Provenance collapse | Entity name uniqueness drops Doc N's mention if Doc 1 was first | Half engineering bug, half paradigm — see [[2026-05-13_lexical-graph-rework-option-b]] |
| Body-text rules invisible | Conditional clauses are not entity-relationship triples | Genuine paradigm limitation — see [[Body-Text-Rule-Limitation]] |
| Chunk enrichment provenance-driven | Fetches chunks from entity's recorded page only, not query-driven | Engineering limitation |
| Policy body text under-extracted | Entity extractor captures named things, not paragraph content | Paradigm limitation |

### Status updates — the journey (chronological, wikilinks to detail)

- **2026-05-14 — Provenance collapse → ✅ FIXED engineering-wise.**
  Lexical-graph rework deployed. Each cross-doc mention is now a distinct `:MENTIONED_IN` edge. See [[2026-05-13_lexical-graph-rework-option-b]] (decision) → [[2026-05-14_option-b-lexical-graph-rework-success]] (verification).
- **2026-05-20 — Keyword false positives → ⚖️ RECLASSIFIED to implementation bug.**
  The [[Test-Dataset-Pilot|14-question pilot]] surfaced systematic Graph-RAG failures. A Cypher diagnostic traced the cause to retrieval-rank degeneration under one-dominant-doc conditions (Faculty Handbook = 59.7 % of all entities; top-25 substring matches for `'committee'` and `'institutional'` were 100 % FH; the actually relevant entities from Docs 6 and 9 exist but are unreachable through current retrieval). Named: [[Graph-RAG-Keyword-Brittleness]]. Empirical write-up: [[2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed]]. Implementation fix deferred to [[Graph-RAG-Round-3-Research-2026-05-20]] for grounding on canonical production patterns.
- **2026-05-20 — Body-text rules invisible → status confirmed unchanged.**
  Still paradigm-level. Citation-backed via [[Body-Text-Rule-Extraction-Research-2026-05-13]] (Niklaus 2018, Horner 2025, Chung 2026). The pilot's Q-1.1 (24-hour incident-reporting rule) tests this and Graph RAG correctly abstained, as predicted.
- **2026-05-25 — Keyword false positives → ✅ RESOLVED via Pillar 1 (Lucene BM25).**
  Round-3 Deep Research returned with a clear verdict: the canonical fix is Neo4j's native Lucene full-text index + BM25 scoring; IDF auto-downweights common terms in dominant docs. Implemented same day in [`graph_store.py`](../../src/graph_rag/graph_store.py): added `entity_name_ft` + `chunk_text_ft` fulltext indexes and refactored `search_by_keywords` to a single `db.index.fulltext.queryNodes ORDER BY score` call. All three previously-failing pilot questions (Q-3.2, Q-5.1, Q-5.2) now produce correct, fully-cited answers; Q-1.1 still abstains as predicted (F3 is paradigm-level, orthogonal to keyword brittleness). Full write-up: [[2026-05-25_pillar-1-bm25-implemented-verified]]. Research transcript: [`docs/research_2026_05_25_graph_rag_round_3_neo4j.md`](../../docs/research_2026_05_25_graph_rag_round_3_neo4j.md).
- **2026-05-25 (same session) — Pillar 2 (score-mass per-doc cap) attempted, REGRESSED at 12-doc scale, REVERTED ⚖️.**
  After Pillar 1 verified, attempted the Round-3 spec's Pillar 2 (40 % per-doc score-mass cap with saving condition). The cap forced too much cross-doc diversity at our small-corpus scale: the dominant doc's first hit already saturated the 40 % share so subsequent on-topic candidates from that doc got rejected, and the algorithm pulled in low-scored off-topic candidates from other docs to fill top-K (Q-3.2 ended up with 2 wrong-topic Climate Action sources; Q-5.1 regressed back toward "ICOI oversight body not identified"). Matches the research's own caveat — *"likely overkill at 12-doc scale once IDF is doing the heavy lifting"*. Reverted to count-based 60 % cap; code (`_diversify_by_score_mass` + `score` field) preserved for re-enable at 100+ doc scale. **Empirical scale-specific finding worth recording**: the canonical production-pattern score-mass cap over-corrects at small-corpus scale. Full write-up: [[2026-05-25_pillar-1-bm25-implemented-verified#Pillar 2 attempt — tested 2026-05-25, REVERTED with thesis-valuable scale-specific finding]].
- **2026-05-25 (same session, evening) — Pillars 1.5 + 4 + 5 + 9 landed; four-pillar Graph-RAG stack live, fully vectorless ✅.**
  Same-day continuation closed two more orthogonal failure modes. **Pillar 1.5** (acronym-aware keyword extraction — uppercase 2–6-char detection, plural-s strip) flipped pilot abstentions 9/14 → 5/14 by fixing the `"ICOIs"` vs `icoi` Lucene tokenization mismatch. **Pillar 4** (Personalized PageRank seeded on BM25 top-5, fused with BM25 ranks via RRF k=60) closes the *relational-but-keyword-missing* failure mode — Q-3.2 ("Which committee makes ICOI recommendations?"), which had failed through every prior pillar, now correctly answers via a graph walk from BM25 seeds to `ICOI Committee` along `:RELATES_TO` edges. **Pillar 5.2 + 5.3** (regex-tagged chunks `has_deadline` / `has_modal` + question-class-aware chunk-direct retrieval) closes the F3-tagged subset of [[Body-Text-Rule-Limitation]]: Q-1.1 ("must be reported within 24 hours") now answers correctly. **Pillar 9** ([`trace_logger.py`](../../src/graph_rag/trace_logger.py)) ships per-query JSON traces under env var `GRAPH_RAG_TRACE=1`, addressing the professor's logging requirement. The pilot's abstention detector was also refined (two-condition: opens-with-refusal OR no-citation), giving clean reads: **11/14 answered, 2/2 unanswerable correctly refused, 0 unexpected abstentions**. Centrepiece: [[2026-05-25_pillar-1-bm25-implemented-verified]]. **Remaining paradigm-level limit**: F3-untagged (deep body prose without modal/temporal patterns) — see [[Body-Text-Rule-Limitation]].
- **2026-05-25 (same session) — Pillar 7 (Hybrid Retriever — Normal + Graph fusion) DEFERRED to end-of-project 📌.**
  User confirmed Graph RAG must remain fully vectorless. Pillar 7 — the only place a Normal+Graph dense+sparse fusion would have lived — is the explicit non-vectorless thesis comparison branch from the Round-3 spec. Decision: defer; revisit only if pilot scale-up reveals a question class neither paradigm answers alone. Implementation primitives (`_rrf_fuse`, already used for BM25+PPR) are in place — 1-method addition if un-deferred. Full reasoning + revisit criteria: [[2026-05-25_defer-pillar-7-hybrid-retriever]].

## Predicted winning archetypes

Per [[Query-Archetype-Taxonomy]], Graph RAG predicts as the winner for:
- **Relational queries** (entity-relationship-shaped questions)

## Citations

Canonical references:
- [[Edge-2024-GraphRAG]] — Microsoft GraphRAG, the most cited production system
- [[Guo-2025-LightRAG]] — alternative production framework
- [[Gutierrez-2024-HippoRAG]] — research prototype with synonymy edges
- [[Hogan-2021-Knowledge-Graphs-Survey]] — foundational survey

For our specific multi-doc findings:
- [[Niklaus-2018-OpenIE-Survey]] — OpenIE drops conditionals (paradigm limitation)
- [[Chung-2026-GraphCompliance]] — SOTA paper documenting the body-text rule problem and proposing only modest gains
- [[Horner-2025-Legal-Formalization]] — best published rule-extraction accuracy on real regulatory text (~74 F1)

## Related concepts

- [[Vector-RAG-Paradigm]] — similarity-based alternative
- [[PageIndex-Paradigm]] — structural reasoning alternative
- [[Provenance-Collapse]] — paradigm-level limitation we're documenting
- [[Body-Text-Rule-Limitation]] — paradigm-level limitation we're documenting
- [[Lexical-Graph-Schema]] — the canonical fix pattern (neo4j-graphrag-style)
- [[Hybrid-Graph-Vector-Retrieval]] — production workaround that combines both

## See also

- Implementation: [[Graph-RAG-Pipeline]], [[Entity-Extractor]], [[Graph-Store-Neo4j]]
- Findings: [[2026-05-13_2-3-vote-query-failure-trace]], [[2026-05-11_six-paradigm-failure-modes]]
- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]], [[Body-Text-Rule-Extraction-Research-2026-05-13]]
