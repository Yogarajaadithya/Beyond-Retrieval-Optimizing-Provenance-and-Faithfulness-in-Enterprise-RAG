# Graph Store (Neo4j) — Implementation

**Tags**: #implementation #multi-doc

## Overview

Neo4j is our knowledge graph store for [[Graph-RAG-Paradigm]]. Local Windows service (not Docker). Active database: `thesis-multidoc` (5,222 entities, 5,438 relationships across 3 docs).

Main file: [`src/graph_rag/graph_store.py`](../../src/graph_rag/graph_store.py).

## Schema (current)

```
(:Entity {
    name,           ← unique
    type,
    doc_name,       ← OVERWRITTEN on subsequent doc merge (the bug)
    page_number,
    section,
    text_span
})
       ←─ [:RELATES_TO {relation, doc_name, page_number, section, text_span}] ─→
(:Entity)
```

### Schema constraints + indexes

```cypher
CREATE CONSTRAINT entity_name IF NOT EXISTS
  FOR (e:Entity) REQUIRE e.name IS UNIQUE

CREATE INDEX entity_type IF NOT EXISTS
  FOR (e:Entity) ON (e.type)
```

The `entity_name UNIQUE` constraint is what causes [[Provenance-Collapse]] — same-name entities across docs become one node.

## Key operations

### upsert_entity (current, with the bug)

```cypher
MERGE (e:Entity {name: $name})
ON CREATE SET
    e.type = $type,
    e.doc_name = $doc_name,
    e.page_number = $page_number,
    e.section = $section,
    e.text_span = $text_span
ON MATCH SET
    e.type = $type     -- only type is updated; provenance stays
```

**Bug**: when a 2nd doc mentions the same entity, `ON MATCH SET` runs and only updates `e.type`. The 2nd doc's `doc_name`, `page_number`, etc. are **silently discarded**.

Per production research ([[Graph-RAG-At-Scale-Research-2026-05-13]]):
- Microsoft GraphRAG appends to a `text_unit_ids[]` array on the entity
- LightRAG joins to a `source_id` joined-list
- neo4j-graphrag creates per-chunk Entity nodes + `FROM_CHUNK` edges

Our overwrite-on-merge is the outlier. See [[2026-05-13_lexical-graph-rework-option-b]] for the planned fix.

### upsert_relationship

```cypher
MERGE (a:Entity {name: $source})
MERGE (b:Entity {name: $target})
MERGE (a)-[r:RELATES_TO {relation: $relation}]->(b)
ON CREATE SET
    r.doc_name = $doc_name,
    r.page_number = $page_number,
    r.section = $section,
    r.text_span = $text_span
```

Note: the `MERGE` on the relationship also has `{relation: $relation}` as part of the match key — so different relations between the same entity pair don't collapse. Relationships are less affected by collapse than entities.

### search_by_keywords (retrieval)

```cypher
MATCH (e:Entity)
WHERE toLower(e.name) CONTAINS toLower($keyword)
   OR toLower(e.text_span) CONTAINS toLower($keyword)
OPTIONAL MATCH (e)-[r:RELATES_TO]-(other:Entity)
RETURN e, r, other
LIMIT $top_k
```

Searches by substring match in either entity `name` or `text_span`. Returns the entity + a 1-hop neighbor + their connecting relationship.

This is where Failure #1 ([[2026-05-11_six-paradigm-failure-modes|keyword false positives]]) lives — substring match has no semantic understanding. A query about "Bureau of Industry and Security" with keyword "industry" matches unrelated FH entities like "industry sector" or "industry experience."

### get_entity_subgraph (deeper traversal)

```cypher
MATCH path = (start:Entity {name: $name})-[*1..2]-(end:Entity)
RETURN path LIMIT 50
```

Used by graph_retriever to expand from a matched entity. Depth=2 is the max; deeper exploration didn't add value in our testing and explodes the result size.

### get_stats / clear

Standard utility methods:

```python
def get_stats(self):
    return {
        "entities": session.run("MATCH (e:Entity) RETURN count(e)").single()[0],
        "relationships": session.run("MATCH ()-[r:RELATES_TO]->() RETURN count(r)").single()[0],
    }

def clear(self):
    session.run("MATCH (n) DETACH DELETE n")
```

`clear()` is destructive; only used in test/dev contexts.

## Operational notes

### Local Windows service

Neo4j runs as a Windows service, **not** Docker. Per [memory.md](../../memory.md):

> "Running as a local Windows service, NOT Docker. Address: 127.0.0.1:7687. Must start via Windows Services panel if stopped (not `docker start`)."

If the service stops between sessions, queries fail with `ServiceUnavailable: Failed to establish connection`. We've hit this several times — the recovery is starting the service via Neo4j Desktop UI or Windows Services panel.

### Database naming

Two databases exist:
- **`thesis123`** — original single-doc DB (1,933 entities, Faculty Handbook only, original FH-specific prompt). Preserved as a baseline for prompt-engineering ablation.
- **`thesis-multidoc`** — current active DB (5,222 entities across 3 docs, Level-2 prompt). Used by all current code.

`.env` controls which is active:
```
NEO4J_DATABASE=thesis-multidoc
```

**Underscore gotcha**: Neo4j Desktop UI doesn't allow underscores in database names — we used a hyphen instead. The intended name `thesis_multidoc` was rejected. Documented in [memory.md](../../memory.md).

## Authentication

Standard Bolt protocol with username/password:

```
NEO4J_URI=neo4j://127.0.0.1:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=...
```

Sensitive. Replaced with placeholders for git push.

## Performance characteristics

For our ~5,200-entity graph:
- Keyword search latency: ~50–200 ms per keyword (Cypher substring scan is O(N) without text-search index)
- Subgraph traversal: ~30–100 ms per entity (depth=2)
- Stats query: <50 ms

At 100+ docs / 50K+ entities, the substring-scan retrieval would become slow. A full-text index on `name` and `text_span` would help — not implemented yet (deferred to scaling beyond thesis scope).

## Schema changes coming (Option B)

[[2026-05-13_lexical-graph-rework-option-b]] will:
- Add `(:Document {doc_name, ...})` nodes
- Add `(:Chunk {chunk_id, page_number, section, char_start, char_end, text})` nodes
- Replace entity provenance properties with `(:Entity)-[:MENTIONED_IN]->(:Chunk)-[:PART_OF]->(:Document)` edges
- Entity nodes simplify to just `{name, type}`

Implementation in progress.

## Related concepts

- [[Graph-RAG-Paradigm]]
- [[Provenance-Collapse]]
- [[Lexical-Graph-Schema]] (post-rework)
- [[Multi-Doc-Entity-Disambiguation]]

## See also

- Decision: [[2026-05-11_thesis-multidoc-database]]
- Decision: [[2026-05-13_lexical-graph-rework-option-b]]
- Implementation: [[Graph-RAG-Pipeline]], [[Entity-Extractor]]
