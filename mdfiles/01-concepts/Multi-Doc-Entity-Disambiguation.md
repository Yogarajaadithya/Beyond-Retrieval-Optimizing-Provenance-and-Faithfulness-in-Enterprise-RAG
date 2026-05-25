# Multi-Doc Entity Disambiguation

**Tags**: #multi-doc #paradigm-limitation #provenance

## Definition

**Multi-doc entity disambiguation** is the problem of correctly handling the same-named entity across multiple documents in a knowledge graph. It encompasses two distinct challenges:

1. **Same name, same entity** (the "collapse" case): "Board of Regents" in Faculty Handbook AND Procurement Policy refers to the *same* governing body. We want one canonical entity with multiple provenance pointers.
2. **Same name, different entities** (the "split" case): two different "Compliance Committee" entities might exist in different docs referring to genuinely distinct bodies. We want two separate entities.

Production systems converge on a clear pattern: **keep entities globally canonical (by name or `(name, type)`), but preserve per-mention provenance via a chunk/document layer.** Vector-similarity-based disambiguation of genuinely-ambiguous entities (the CESI line of work) is broadly absent from 2025 production stacks.

## How it manifests in our system

Our current `MERGE (e:Entity {name: $name})` makes both cases collapse:

| Case | Current behavior | Correct behavior |
|---|---|---|
| Same name, same entity | One entity; only first doc's provenance retained | One entity; all docs' provenance preserved (mention layer) |
| Same name, different entities | Erroneously merged into one entity | Either accept the collapse OR add embedding-similarity ER (rare) |

We hit the **collapse case** with high frequency:

- 96 entities merged across Doc 1, Doc 2, Doc 3 ingestions (per upgrade.md §13)
- Verified: searching "Board of Regents" returns 15 entities, **all with Faculty Handbook provenance** — Doc 3 (Procurement Policy) page-3 mention is lost
- See [[Provenance-Collapse]] for the specific engineering bug

The **split case** (genuinely ambiguous entities) doesn't appear in our 3-doc corpus at scale, but at 10+ docs it likely will. The literature's recommended workaround is embedding-based canonicalization (CESI-style) — a more involved engineering effort.

## How production systems handle this

Per [[Graph-RAG-At-Scale-Research-2026-05-13]]:

| System | Merge key | Per-mention provenance preserved? |
|---|---|---|
| **Microsoft GraphRAG** | `(title, type)` | Yes — `text_unit_ids[]` array on entity |
| **LightRAG** | normalized `name` | Yes — `source_id`/`file_path` joined list |
| **neo4j-graphrag-python** | `(label, name)` after `EntityResolver` | Yes — `FROM_CHUNK` edges to lexical-graph layer |
| **HippoRAG / v2** | surface phrase (never merges) | Yes — passage co-occurrence matrix; synonymy edges for cross-doc linking |
| **Our current** | `name` | **No — overwritten** (the bug) |

The recommended fix for our thesis: adopt the neo4j-graphrag-python pattern. See [[Lexical-Graph-Schema]] and [[2026-05-13_lexical-graph-rework-option-b]].

## Why it matters for the thesis

Multi-doc entity disambiguation is the **structural challenge** of scaling Graph RAG from 1 doc to N docs. At 1 doc, every entity name is unique to that doc — the problem doesn't exist. At 3+ docs, the same names start appearing in multiple docs, and the schema's handling becomes a paradigm-defining choice.

The thesis claim becomes: "Standard entity-uniqueness-by-name knowledge graphs cannot represent multi-doc mentions of the same entity without supplementary structure (mention nodes, append-arrays, or vector-based ER). Production systems all add such structure; our initial textbook implementation did not."

## How we're addressing it

The chosen path: [[2026-05-13_lexical-graph-rework-option-b]] — adopt the neo4j-graphrag-python pattern:
- Add `:Document` and `:Chunk` nodes
- Replace entity-property provenance with `(:Entity)-[:MENTIONED_IN]->(:Chunk)-[:PART_OF]->(:Document)` edges
- Entity stays globally canonical; provenance lives on the mention layer

Estimated effort: 1–2 days. See [[Lexical-Graph-Schema]] for full schema details.

### Status updates — the journey (chronological, wikilinks to detail)

- **2026-05-14 — ✅ Implemented and verified.** Lexical-graph rework deployed to `thesis-mdv2`. Each cross-doc mention is now preserved as a distinct `:MENTIONED_IN` edge; the collapse case described above is structurally closed. Full verification: [[2026-05-14_option-b-lexical-graph-rework-success]].
- **2026-05-20 — A *second* multi-doc problem emerged once the corpus reached 12 docs.** It is not disambiguation but **retrieval-rank under one-dominant-doc conditions**. Faculty Handbook = **3,807 of 6,381 entities = 59.7 %** of the graph (more than all 11 other docs combined). Keyword substring retrieval saturates with FH entities even when the question is clearly about a smaller doc. The disambiguation schema (above) is fine; the relevant entities exist; only the retrieval rank degenerates. Named failure mode: [[Graph-RAG-Keyword-Brittleness]]. Empirical write-up: [[2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed]]. Fix paths all vectorless; deferred to [[Graph-RAG-Round-3-Research-2026-05-20]] for canonical production-pattern grounding. The thesis narrative now has *two* multi-doc layers: the **schema** layer (this note's original concern, closed) and the **retrieval** layer (new, open).

## Limit cases not addressed by this fix

The lexical-graph rework solves the **collapse case** (cross-doc same-entity provenance). It does **not** solve:

- **Split case (genuinely ambiguous entities)**: needs embedding-similarity ER (CESI-style) — broadly absent from 2025 production stacks, deferred as #future-work
- **Entity coreference across surface forms**: "Board of Regents" vs "the Regents" vs "Regents of the University" — partially handled by our existing extractor's normalization but not robustly. HippoRAG's synonymy-edge approach (cos ≥ 0.8) is the literature standard.

## Citations

- [[Edge-2024-GraphRAG]] — Microsoft's `text_unit_ids[]` append pattern; entity-resolution flag removed
- [[Guo-2025-LightRAG]] — Issue #1323: "Donald J. Trump" and "Donald Trump" become two nodes (acknowledged limitation)
- [[Gutierrez-2024-HippoRAG]] — synonymy edges with cosine threshold 0.8
- [[Hogan-2021-Knowledge-Graphs-Survey]] — entity resolution as distinct post-extraction stage
- [[Zhong-2024-KG-Construction-Survey]] — explicitly identifies cross-source duplication

## Related concepts

- [[Provenance-Collapse]] — specific case of disambiguation failure in our system
- [[Lexical-Graph-Schema]] — the canonical fix pattern
- [[Body-Text-Rule-Limitation]] — orthogonal but compounding paradigm limit
- [[Graph-RAG-Paradigm]]

## See also

- Decision: [[2026-05-13_lexical-graph-rework-option-b]]
- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]]
- Finding: [[2026-05-13_2-3-vote-query-failure-trace]]
