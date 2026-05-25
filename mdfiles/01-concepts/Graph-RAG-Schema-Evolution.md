# Graph RAG Schema Evolution

**Tags**: #provenance #multi-doc #thesis-finding #history

> **Purpose of this note**: the change history of the Graph RAG schema, told as one linear story — *what was there → what problem we hit → what we tried → what we implemented → the result*. The detailed decisions/findings live in their own dated notes; this note is the connective narrative for the thesis Methodology/Implementation chapters. Detailed chronological log: [upgrade.md §13](../../upgrade.md).

---

## One-paragraph summary

Graph RAG began with an entity-property-based provenance schema that worked at single-doc scale but **silently collapsed cross-document provenance** at multi-doc scale (only the first-ingested doc's location survived per entity). This surfaced as a concrete failure: a real user query about a Board-of-Regents 2/3-vote rule returned "I don't have enough information" even though the answer was plainly in Doc 3. We first decided to *document the limitation as a paradigm-level finding*. Deep research then revealed the failure was **half a fixable engineering bug** (overwrite-on-MERGE — no production system does this) and **half a genuine paradigm limitation** (body-text conditional rules can't be lifted into graph structure). We reversed the skip decision, implemented the canonical neo4j-graphrag-python **lexical-graph schema**, and Graph RAG now succeeds on the same query — while the genuine paradigm-level limitation remains as the legitimate, citation-backed thesis finding.

---

## Timeline of the schema

### Phase 0 — Original single-doc schema (DB `thesis123`)

- **What was there**: `(:Entity {name, type, doc_name, page_number, section, text_span})` with `:RELATES_TO` edges. Entity uniqueness by `name`. Provenance stored as properties on the entity. Chunk text fetched at query time from Qdrant via `get_chunks_by_page`.
- **Corpus**: Faculty Handbook only (1 doc, 145 pages). Original FH-specific extraction prompt.
- **Status at the time**: worked fine. At single-doc scale, every entity name is unique to that one doc — the latent bug is invisible.
- Detail: [[Graph-Store-Neo4j]] (old-schema section), [[2026-04-14_use-llamaparse-for-provenance]]

### Phase 1 — Multi-doc, same schema (DB `thesis-multidoc`)

- **What changed**: professor's correction ([[2026-05-11_professor-corrections-corpus-and-archetypes]]) → expand to 5–10 docs. Doc 2 (Export Control Policy) + Doc 3 (Procurement Policy) ingested. New doc-aware Level-2 extraction prompt ([[2026-05-11_doc-aware-extraction-prompt]]).
- **The latent bug becomes active**: with the same `MERGE (e:Entity {name}) ON MATCH SET e.type` pattern, entities mentioned in multiple docs kept only the first-ingested doc's provenance. This is [[Provenance-Collapse]].
- **First evidence**: diagnostic suite Run #1 ([[2026-05-11_six-paradigm-failure-modes]]) — Q2 (shared entity) returned FH-only sources for an entity that also lived in ECP.

### Phase 2 — The concrete failure (the 2/3-vote query)

- **The problem, made undeniable**: a real user query — *"What vote of the Board of Regents is required to enter a contract with a supplier affiliated with a university employee?"* — returned "I don't have enough information" twice, even though Procurement Policy page 3 plainly states the answer (2/3 vote of the Board of Regents).
- **Why**: every Board-of-Regents entity carried Faculty Handbook provenance only; chunk enrichment fetched FH pages, never Doc 3 page 3.
- Detail: [[2026-05-13_2-3-vote-query-failure-trace]]

### Phase 3 — First decision: skip the schema rework

- **What we decided**: accept the limitation, document it as a *paradigm-level Graph RAG finding*. Rationale: schema rework looked expensive (1–2 days); the limitation seemed thesis-valuable as a finding; the professor wanted the system to "struggle."
- Detail: [[2026-05-11_skip-graph-rag-schema-rework]] (tagged `#superseded`)

### Phase 4 — Deep research reframes the failure

- **The intervention**: the user pushed back — "Graph RAG is famous, it can't fail for such a silly thing; check how people do this at 100-doc scale." Two Deep Research rounds were run.
- **Round 1** ([[Graph-RAG-At-Scale-Research-2026-05-13]]): the failure is **two things mashed together**:
  1. *Engineering bug* — overwrite-on-MERGE. **No production system does this** (Microsoft GraphRAG appends to `text_unit_ids[]`, LightRAG joins `source_id`, neo4j-graphrag uses `FROM_CHUNK` edges, HippoRAG never merges). Our schema was the outlier.
  2. *Paradigm limitation* — body-text conditional rules can't be lifted into (s,p,o) triples.
- **Round 2** ([[Body-Text-Rule-Extraction-Research-2026-05-13]]): the paradigm half is *genuinely unsolved* at production quality (best published ~74 F1; SOTA GraphCompliance 2026 only +4.1–7.2 pp; Microsoft's claim extraction "off by default").
- **Implication**: the Phase 3 framing was half-wrong. Attributing a fixable engineering bug to the paradigm would not survive reviewer scrutiny.

### Phase 5 — Reversal: adopt Option B (lexical-graph rework)

- **What we decided**: reverse Phase 3. Implement the canonical **neo4j-graphrag-python lexical-graph schema**. The user's instruction: *"no need of faster alternative we will do it as u proposed! let it take time! make sure u do it perfect."*
- Detail: [[2026-05-13_lexical-graph-rework-option-b]] (supersedes [[2026-05-11_skip-graph-rag-schema-rework]])

### Phase 6 — Implementation + verification (DB `thesis-mdv2`)

- **What was implemented**: new schema (below). `graph_store.py`, `ingest_graph.py`, `graph_retriever.py` rewritten. New DB `thesis-mdv2`; `thesis-multidoc` preserved as before-snapshot. All 3 docs re-ingested (~30 min).
- **Result**: Graph RAG now succeeds on the 2/3-vote query (Source #4 = exact answer chunk, 1.8 s — faster than Vector RAG and PageIndex). All 3 paradigms now answer the worked example correctly.
- Detail: [[2026-05-14_option-b-lexical-graph-rework-success]], [[2026-05-14_three-paradigm-2-3-vote-comparison]]

### Phase 7 — What remains (the legitimate thesis finding)

- After the rework, Graph RAG can *reach* the chunk containing the 2/3-vote rule, but the **rule itself is still not represented as graph structure** — it's retrieved as raw chunk text.
- This is the genuine, citation-backed paradigm limitation: [[Body-Text-Rule-Limitation]] (Chung 2026, Horner 2025, Niklaus 2018, Microsoft GraphRAG docs).
- Also still open: ~11% entity-to-chunk linking miss rate (hierarchical chunk page-tagging); deferred mitigation candidates documented in [[2026-05-14_option-b-lexical-graph-rework-success]].

---

## Schema diff (old → new)

**Old (Phases 0–4, DBs `thesis123` + `thesis-multidoc`):**

```
(:Entity {name, type, doc_name, page_number, section, text_span})
   ←─ [:RELATES_TO {relation, doc_name, page_number, section, text_span}] ─→ (:Entity)
```
Provenance is single-valued properties on the entity → overwritten on every re-mention.

**New (Phases 6+, DB `thesis-mdv2`):**

```
(:Document {doc_name})
       ↑ :PART_OF
(:Chunk {chunk_id, page_number, section, section_level, char_start, char_end, text, strategy})
       ↑ :MENTIONED_IN {text_span}
(:Entity {name, type})                                  ← canonical identity only
   ←─ [:RELATES_TO {relation, doc_name, page_number, section, text_span}] ─→ (:Entity)
```
Provenance is a set of edges to chunk nodes → accumulates, never overwritten.

Full schema rationale: [[Lexical-Graph-Schema]].

---

## The lesson (for the thesis Discussion chapter)

This evolution is itself a thesis-worthy narrative:

1. **A paradigm limitation and an implementation bug can look identical from the outside.** The same failed query had two causes. Distinguishing them required surveying production systems, not just introspecting our code.
2. **"Document it as a finding" is only defensible after you've separated engineering from paradigm.** Our Phase 3 decision was premature; the Phase 4 research corrected it.
3. **The corrected thesis claim is stronger than the original.** "Even with the canonical lexical-graph implementation, conditional body-text rules cannot be lifted into the graph" is sharper and citation-backed, vs. the original murkier "Graph RAG has multi-doc problems."

---

## Related notes

- Decisions in the chain: [[2026-05-11_skip-graph-rag-schema-rework]] → [[2026-05-13_lexical-graph-rework-option-b]]
- Concepts: [[Provenance-Collapse]], [[Body-Text-Rule-Limitation]], [[Lexical-Graph-Schema]], [[Multi-Doc-Entity-Disambiguation]], [[Graph-RAG-Paradigm]]
- Findings: [[2026-05-13_2-3-vote-query-failure-trace]], [[2026-05-14_option-b-lexical-graph-rework-success]], [[2026-05-14_three-paradigm-2-3-vote-comparison]], [[2026-05-11_six-paradigm-failure-modes]]
- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]], [[Body-Text-Rule-Extraction-Research-2026-05-13]]
- Implementation: [[Graph-Store-Neo4j]], [[Entity-Extractor]], [[Graph-RAG-Pipeline]]
- Granular chronological log: [upgrade.md §13](../../upgrade.md)
