# Provenance Collapse

**Tags**: #engineering-bug #multi-doc #thesis-finding #provenance

> **Status (2026-05-14)**: The engineering side of this bug is **FIXED** in DB `thesis-mdv2` via the [[Lexical-Graph-Schema]] rework. See [[2026-05-14_option-b-lexical-graph-rework-success]]. The "paradigm-level" framing from earlier sessions was half-wrong — per the deep research ([[Graph-RAG-At-Scale-Research-2026-05-13]]), this was a localized engineering choice, not a paradigm-required limitation. The genuine paradigm-level limitation that *remains* after fixing this bug is [[Body-Text-Rule-Limitation]].

## Definition

**Provenance collapse** is the phenomenon where a knowledge graph using entity name as a uniqueness key loses per-document provenance when the same entity name appears in multiple documents. After ingesting Doc 1, Doc 2, … Doc N, the entity carries only the **first-ingested doc's location** — subsequent mentions are dropped silently.

In our system, this manifests as: an entity like "Board of Regents" mentioned in Faculty Handbook (page 2) AND Procurement Policy (page 3) ends up with `doc_name = 'Faculty Handbook'` only. Procurement Policy's mention is invisible to the graph.

## How it manifests in our code

The bug lives in [`src/graph_rag/graph_store.py`](../../src/graph_rag/graph_store.py) in the `upsert_entity` Cypher:

```cypher
MERGE (e:Entity {name: $name})
ON CREATE SET
    e.doc_name = $doc_name,
    e.page_number = $page_number,
    e.section = $section,
    e.text_span = $text_span
ON MATCH SET
    e.type = $type          -- Only type is updated; provenance is left as-is
```

When a second document mentions the same entity, `MERGE` finds the existing node and only `ON MATCH SET` runs — provenance is silently kept from the original insert.

## How it's both an engineering bug AND a paradigm framing question

Per the deep research summarized in [[Graph-RAG-At-Scale-Research-2026-05-13]]:

**Engineering bug part** (fixable): production systems append per-mention provenance to arrays/edges rather than overwriting properties. None of the major systems (Microsoft GraphRAG, LightRAG, HippoRAG, neo4j-graphrag) overwrites:
- Microsoft GraphRAG: appends to `text_unit_ids[]` array on the entity
- LightRAG: joins to GRAPH_FIELD_SEP-separated `source_id` list
- neo4j-graphrag: creates per-chunk Entity nodes with `FROM_CHUNK` edges (full [[Lexical-Graph-Schema]])
- HippoRAG: never merges; uses synonymy edges + Personalized PageRank
- Our system: **overwrites** — outlier

**Paradigm question** (genuine even after fix): even with append-on-merge or full lexical-graph rework, the harder question remains — *what should "Board of Regents" mean across docs?* If two docs use the same name but the rules differ, does the system represent one entity (collapse) or two (split)? Current literature: keep entity globally canonical but preserve per-mention provenance via a mention/chunk layer.

## Why it matters

Our thesis directly demonstrates this paradigm-level concern with concrete evidence:

> [[2026-05-13_2-3-vote-query-failure-trace]] — a real user query about "Board of Regents vote on supplier-employee contracts" cannot find the answer in Doc 3 page 3 because the Board-of-Regents entity has Faculty Handbook provenance only.

This single query, with full trace, is publishable thesis evidence of the limitation. After the [[2026-05-13_lexical-graph-rework-option-b]] fix, the engineering half of the failure goes away — the *paradigm* half remains as a thesis finding.

## Documented in our system

| Doc that mentions an entity | Entity in graph |
|---|---|
| Faculty Handbook page 56: "conflict of interest" | Entity exists with `doc_name='Faculty Handbook', page=56` |
| Procurement Policy page 3: "Conflicts of Interest" | **Merged with FH entity, Procurement provenance lost** |

Direct evidence from a Cypher query post-ingestion:

```
search 'conflict of interest' → 5 entities, ALL from Faculty Handbook, ZERO from Procurement
```

Even though Procurement Policy has an explicit "A. Conflicts of Interest" subsection on page 3.

## How the fix works

See [[Lexical-Graph-Schema]] for the canonical neo4j-graphrag pattern. Briefly:

- Replace entity-property provenance (`e.doc_name`, `e.page_number`) with per-mention edges: `(:Entity)-[:MENTIONED_IN]->(:Chunk)-[:PART_OF]->(:Document)`
- Entity stays globally canonical (one node per name) — preserves cross-doc reasoning
- Provenance lives on the mention layer — every doc's mention has its own edge
- Retrieval traverses entity → chunks → docs instead of reading entity properties

After this fix, the Board-of-Regents entity will have MENTIONED_IN edges to FH chunks AND Procurement chunks. Graph RAG retrieval can reach Doc 3 page 3.

## Predicted impact post-fix

| Diagnostic query | Pre-fix Graph RAG | Post-fix Graph RAG |
|---|---|---|
| Q1 BIS (Doc-2-only) | ⚠️ keyword false positives from FH | Same (false positives are a different paradigm issue) |
| Q2 ORSP (shared entity) | ❌ Only FH cited | ✅ Both FH and ECP cited |
| Q3 cross-doc synthesis | ⚠️ Only FH | ✅ Both retrieved |
| Q4 conflict probe | ⚠️ Mixed | ✅ Both perspectives retrieved (but conflict still not surfaced — that's [[Cross-Doc-Conflict-Detection]]) |
| **2/3-vote query (real user)** | ❌ Fails (chunks fetched from FH, not Doc 3) | ✅ Succeeds (chunks fetched from Doc 3 page 3) |

## Citations

- [[Edge-2024-GraphRAG]] — appends `text_unit_ids[]` (Microsoft's append-pattern)
- [[Guo-2025-LightRAG]] — joins `source_id` list (LightRAG's append-pattern)
- [[Hogan-2021-Knowledge-Graphs-Survey]] — discusses entity resolution as a distinct post-extraction stage
- [[Zhong-2024-KG-Construction-Survey]] — explicitly identifies cross-source duplication as the problem provenance collapse manifests

## Related concepts

- [[Graph-RAG-Paradigm]] — the paradigm where this matters
- [[Lexical-Graph-Schema]] — the canonical fix pattern
- [[Multi-Doc-Entity-Disambiguation]] — broader topic this is one facet of
- [[Body-Text-Rule-Limitation]] — the *other* half of the 2/3-vote failure

## See also

- Decision: [[2026-05-11_skip-graph-rag-schema-rework]] (initial decision to document as paradigm finding)
- Decision: [[2026-05-13_lexical-graph-rework-option-b]] (reversed: research showed it's also an engineering choice)
- Finding: [[2026-05-13_2-3-vote-query-failure-trace]] (real-world demonstration)
