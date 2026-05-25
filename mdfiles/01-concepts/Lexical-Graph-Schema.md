# Lexical Graph Schema

**Tags**: #provenance #multi-doc #decision

> **Status (2026-05-14)**: **IMPLEMENTED** in DB `thesis-mdv2`. 3 Documents + 702 Chunks + 26,082 :MENTIONED_IN edges + 5,145 Entities + 5,385 :RELATES_TO edges live. See [[2026-05-14_option-b-lexical-graph-rework-success]].

## Definition

The **lexical graph schema** is a production-grade Graph RAG pattern that separates the **entity layer** (semantic concepts) from the **lexical layer** (where they appear in text). Instead of storing per-document provenance as properties on entity nodes, the lexical graph creates explicit `:Chunk` and `:Document` nodes connected to entities via `:MENTIONED_IN` and `:PART_OF` edges.

This is the pattern used by [neo4j-graphrag-python](https://github.com/neo4j/neo4j-graphrag-python) — neo4j's official production library — and is the recommended fix for our [[Provenance-Collapse]] bug.

## The schema

```
(:Document {doc_name, title, ...})
       ↑ :PART_OF
(:Chunk {chunk_id, page_number, section, char_start, char_end, text})
       ↑ :MENTIONED_IN {confidence, span_start, span_end}
(:Entity {name, type})
       ←─ [:RELATES_TO {relation, ...}] ─→ (:Entity)
```

Key differences from our current schema:

| Current | Lexical Graph |
|---|---|
| Entity has `doc_name`, `page_number`, `section`, `text_span` as properties | Entity has only `name` and `type` |
| Provenance lives on the entity (overwritten on merge) | Provenance lives on Chunk + Document nodes; each mention is a separate edge |
| One Entity per name (collapse) | One Entity per name BUT N `:MENTIONED_IN` edges (one per mention) |
| Chunk enrichment fetches by `(page, doc_name)` from Qdrant | Chunk enrichment traverses `Entity → MENTIONED_IN → Chunk` directly in Neo4j |

## How it solves Provenance Collapse

The bug ([[Provenance-Collapse]]) was: `MERGE (e:Entity {name: $name}) ON MATCH SET e.type = $type` — provenance properties never get updated for subsequent doc mentions.

With the lexical graph schema:

```cypher
// Document and chunk are first-class
MERGE (d:Document {doc_name: $doc_name})
MERGE (c:Chunk {chunk_id: $chunk_id})
ON CREATE SET c.page_number = $page, c.section = $section, c.text = $text
MERGE (c)-[:PART_OF]->(d)

// Entity stays globally canonical
MERGE (e:Entity {name: $name})
ON CREATE SET e.type = $type

// Each mention is a separate edge
MERGE (e)-[:MENTIONED_IN]->(c)
```

Now when "Board of Regents" appears in Faculty Handbook page 2 AND Procurement Policy page 3:
- One Entity node: `(:Entity {name: "Board of Regents", type: "Committee"})`
- Two Chunk nodes (one per doc/page)
- Two `:MENTIONED_IN` edges (one to each chunk)

Cross-doc reasoning preserved; per-mention provenance preserved.

## How it changes retrieval

Old (broken) chunk enrichment in [[Graph-Retriever]]:

```python
# Fetches chunks from Qdrant by (page, doc_name) — only sees ONE doc's chunks
chunks = vector_store.get_chunks_by_page(
    entity.page_number,
    doc_name=entity.doc_name
)
```

New (post-rework) chunk enrichment:

```cypher
// Traverse from entity to all its mentions
MATCH (e:Entity {name: $name})-[:MENTIONED_IN]->(c:Chunk)-[:PART_OF]->(d:Document)
RETURN c.text, c.page_number, c.section, d.doc_name
```

Now retrieval naturally surfaces **all** doc-specific chunks for a queried entity.

## What it does NOT solve

Per the deep research ([[Graph-RAG-At-Scale-Research-2026-05-13]]):

- **Body-text rule extraction** ([[Body-Text-Rule-Limitation]]) — the rule must still be extracted as a Relationship by the LLM extractor for graph traversal to find it. The lexical graph improves provenance but doesn't lift "2/3 vote required when X" into a triple.
- **Genuinely ambiguous entities** (two different "Boards" with the same name) — would still merge into one Entity. CESI-style embedding-based ER is the literature's answer, deferred as #future-work.
- **Keyword false positives** in retrieval — the substring-matching in our Cypher search would still match unrelated entities (e.g., "industry" matching FH entities for a BIS query).

## Why we're adopting it

Per [[2026-05-13_lexical-graph-rework-option-b]]:

- Matches neo4j-graphrag-python's canonical implementation
- Strengthens the thesis comparison by **removing the engineering-bug confound**
- After this fix, the thesis can claim "canonical neo4j-graphrag-style Graph RAG vs Vector RAG vs PageIndex" — a sharper comparison
- 1–2 days of work; achievable scope for the thesis

## Implementation outline

Effort estimate: ~6–10 hours.

| Step | File(s) | Time |
|---|---|---|
| Add `upsert_document`, `upsert_chunk` to `graph_store.py` | `src/graph_rag/graph_store.py` | ~2 hr |
| Modify `upsert_entity` to create `MENTIONED_IN` edges | `src/graph_rag/graph_store.py` | ~1 hr |
| Modify `ingest_graph.py` to orchestrate Document → Chunk → Entity ingestion | `ingest_graph.py` | ~1 hr |
| Modify `graph_retriever.py` to traverse `Entity → MENTIONED_IN → Chunk → PART_OF → Document` | `src/graph_rag/graph_retriever.py` | ~2 hr |
| Re-extract all 3 docs into new schema | runtime | ~30 min |
| Verify 2/3-vote query now succeeds | runtime | ~30 min |
| Debug + buffer | — | ~2 hr |
| **Total** | | **~6–10 hr** |

## Citations

- [[neo4j-graphrag-python]] — the canonical implementation pattern
- [[Edge-2024-GraphRAG]] — Microsoft's variant: append `text_unit_ids[]` array on Entity (same effect, simpler structure)
- [[Guo-2025-LightRAG]] — variant: joined-list of source_id on Entity

## Related concepts

- [[Provenance-Collapse]] — the bug this fixes
- [[Multi-Doc-Entity-Disambiguation]] — the broader problem
- [[Graph-RAG-Paradigm]] — the paradigm this strengthens
- [[Hybrid-Graph-Vector-Retrieval]] — orthogonal pattern (combinable later)

## See also

- Decision: [[2026-05-13_lexical-graph-rework-option-b]]
- Implementation: [[Graph-Store-Neo4j]] (will be updated post-rework)
- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]]
