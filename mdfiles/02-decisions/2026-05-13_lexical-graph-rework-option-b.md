# Decision: Adopt Lexical-Graph Rework (Option B)

**Tags**: #decision #multi-doc

## Status

✅ **Implemented 2026-05-14**. New Neo4j DB `thesis-mdv2` created and populated. 2/3-vote query through Graph RAG now succeeds (was failing pre-rework). Full implementation results: [[2026-05-14_option-b-lexical-graph-rework-success]].

## Date

2026-05-13

## Context

Two deep-research rounds (saved in [`docs/research_2026_05_13_graph_rag_at_scale.md`](../../docs/research_2026_05_13_graph_rag_at_scale.md) and [`docs/research_2026_05_13_body_text_rule_extraction.md`](../../docs/research_2026_05_13_body_text_rule_extraction.md)) reframed the [[2026-05-13_2-3-vote-query-failure-trace|2/3-vote query failure]] cleanly:

> "The failure is **two distinct things** mashed together: one fixable engineering mistake and one legitimate paradigm limitation."

**Engineering mistake** (fixable, not canonical): we **overwrite** provenance on `ON MATCH SET` rather than **append to an array**. No production system surveyed does this:

- Microsoft GraphRAG: appends to `text_unit_ids[]` array
- LightRAG: joins to GRAPH_FIELD_SEP-separated `source_id` list
- neo4j-graphrag: per-chunk Entity nodes + `FROM_CHUNK` edges to a Lexical Graph layer
- HippoRAG: never merges; uses synonymy edges
- **Our system**: overwrites — outlier

**Paradigm limitation** (genuinely unsolved): body-text conditional rules ("2/3 vote required when X") cannot reliably be lifted into (s, p, o) triples. Confirmed by [[Niklaus-2018-OpenIE-Survey]], [[Chung-2026-GraphCompliance]], [[Horner-2025-Legal-Formalization]], and the Microsoft GraphRAG docs.

The implication: [[2026-05-11_skip-graph-rag-schema-rework|the earlier decision to skip the schema rework]] was **half-wrong** — the engineering side of the failure IS fixable, and not fixing it leaves the thesis open to "you attributed a fixable bug to the paradigm" reviewer pushback.

## Decision

Reverse the earlier skip decision. Implement the **lexical-graph rework** (Option B from the deep research), following the **neo4j-graphrag-python pattern**.

### What gets rebuilt

Adopt the [[Lexical-Graph-Schema]]:

```
(:Document {doc_name, title, ...})
       ↑ :PART_OF
(:Chunk {chunk_id, page_number, section, char_start, char_end, text})
       ↑ :MENTIONED_IN {confidence, span_start, span_end}
(:Entity {name, type})
       ←─ [:RELATES_TO {relation, ...}] ─→ (:Entity)
```

Key changes from current:
- Entity has only `name` and `type` properties (no per-doc provenance)
- New `:Document` and `:Chunk` nodes carry all provenance
- Each entity-doc mention is a separate `:MENTIONED_IN` edge
- Retrieval traverses `Entity → MENTIONED_IN → Chunk → PART_OF → Document` instead of reading entity properties

### Implementation steps

| Step | File | Estimate |
|---|---|---|
| Modify `upsert_entity`, add `upsert_chunk`, `upsert_document` | `src/graph_rag/graph_store.py` | ~2 hr |
| Modify ingestion to orchestrate Document → Chunk → Entity | `ingest_graph.py` | ~1 hr |
| Modify chunk enrichment to traverse via `MENTIONED_IN` | `src/graph_rag/graph_retriever.py` | ~2 hr |
| Re-extract all 3 docs into new schema | runtime | ~30 min |
| Verify 2/3-vote query succeeds | runtime | ~30 min |
| Debug + buffer | — | ~2 hr |
| **Total** | | **~6–10 hr (1–2 days)** |

## Alternatives Considered

| Option | Verdict |
|---|---|
| **Option A — pure documentation** | Risky alone; doesn't address engineering side; reviewer could legitimately call out |
| **Option B — lexical-graph rework (chosen)** | Matches neo4j-graphrag-python's canonical pattern; ~1–2 days; sharpens thesis comparison |
| **Option C — hybrid Graph + Vector retrieval** | Blurs the paradigm boundary; would collapse Graph RAG arm into Vector RAG |
| **Option D — Microsoft GraphRAG community detection** | Disproportionate cost at 10-doc scale; communities meaningful only at 100+ docs |
| **Option E — full Microsoft / Mention-node implementation** | Combination of B + community; substantially more work; not warranted |
| **Minimum-viable list-append fix** | Cheaper (~3–4 hrs) but less clean than the canonical pattern; the user explicitly chose the full Option B |

The user's explicit guidance:

> "no need of faster alternative we will do it as u proposed! let it take time! make sure u do it perfect, in detail and make no mistakes"

## Consequences

### Positive
- Removes the engineering-bug confound from the thesis comparison
- Brings implementation to neo4j-graphrag-python parity (the closest published analog)
- 2/3-vote query becomes answerable by Graph RAG after the rework
- Stronger thesis claim: "canonical Graph RAG vs Vector RAG vs PageIndex" — not "buggy Graph RAG vs others"
- Future extensions (hybrid retrieval, entity resolution) become natural extensions of the lexical-graph layer

### Negative / Cost
- 1–2 days of focused engineering work
- Re-extraction of all 3 docs (~30–40 min compute, ~$3–4)
- Need to verify retrieval behavior doesn't regress on previously-working queries
- Brief downtime: Graph RAG won't be usable during the rework

### What this fix does NOT solve

Per the deep research, the **paradigm limitation** ([[Body-Text-Rule-Limitation]]) remains:

- The 2/3-vote *rule itself* — as a conditional clause — still doesn't become a graph relationship
- After the fix, the Doc 3 chunk containing the rule becomes reachable via the entity graph, but the rule's structure (IF supplier-affiliated → THEN 2/3 vote) is still implicit in text, not explicit in graph structure
- This is the *correct* limitation for the thesis to claim — backed by [[Chung-2026-GraphCompliance]] and convergent literature

## What changes in the thesis narrative

Before this decision (per [[2026-05-11_skip-graph-rag-schema-rework]]):

> "Vanilla Graph RAG exhibits provenance collapse at multi-doc scale due to its canonical schema."

After this decision:

> "Even with the canonical neo4j-graphrag-python implementation (separate Mention/Chunk nodes, per-mention provenance preserved), conditional rules in body text remain invisible to entity-extraction knowledge graphs. This is a paradigm-level limitation that no production system has fully solved, per Chung et al. 2026 (best SOTA: +4.1–7.2 pp micro-F1) and Horner et al. 2025/26 (best extraction accuracy: ~74 F1)."

Stronger, sharper, more defensible.

## Related decisions

- **Reverses**: [[2026-05-11_skip-graph-rag-schema-rework]]
- Related context: deep research findings from 2026-05-13

## Related concepts

- [[Lexical-Graph-Schema]]
- [[Provenance-Collapse]] (engineering half)
- [[Body-Text-Rule-Limitation]] (paradigm half)
- [[Multi-Doc-Entity-Disambiguation]]

## Citations supporting this decision

- [[Edge-2024-GraphRAG]] — Microsoft's append pattern
- [[Guo-2025-LightRAG]] — LightRAG's join pattern
- [[Gutierrez-2024-HippoRAG]] — never-merge pattern
- neo4j-graphrag-python — the pattern we're adopting (no academic citation; library + blog references)

## See also

- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]]
- Finding: [[2026-05-13_2-3-vote-query-failure-trace]]
