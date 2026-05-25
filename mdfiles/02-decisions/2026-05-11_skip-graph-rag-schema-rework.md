# Decision: Skip Graph RAG Schema Rework (INITIAL — later reversed)

**Tags**: #decision #superseded

## Status

⚠️ **Superseded** by [[2026-05-13_lexical-graph-rework-option-b]] after deep research revealed the schema choice was not canonical. This entry preserves the original reasoning for the thesis-process record.

## Date

2026-05-11

## Context (at the time of the decision)

When designing the multi-doc upgrade plan ([upgrade.md](../../upgrade.md) §5), we knew the Graph RAG schema would have a known limitation at multi-doc scale: entity uniqueness by name causes [[Provenance-Collapse]] — shared entities (like "Board of Regents" appearing in multiple docs) keep only the first-ingested doc's location.

Two paths were considered:

**Option A — Schema rework (Mention nodes / lexical graph)**: Replace single-source entity provenance with separate `:Mention` or `:Chunk` nodes linked via `:MENTIONED_IN` edges. Each doc's mention is preserved as a separate edge.

**Option B — Accept and document as thesis finding**: Don't fix it. Frame the limitation as a paradigm-level finding citing the canonical Graph RAG design pattern.

## Decision (at the time)

Choose **Option B — accept and document**.

Rationale recorded in [upgrade.md](../../upgrade.md) §5:

1. **Effort vs value**: schema rework was estimated at 1–2 days; thesis budget was tight
2. **Thesis value of the limitation**: vanilla Graph RAG with single-source entities IS a real limitation. Surfacing it in ablation results is more publishable than hiding it with engineering.
3. **Ablation needs failures**: the professor explicitly wanted the system to struggle. Graph RAG's multi-doc weakness was one such struggle — preserve it.

The thesis claim was framed:

> "Vanilla Graph RAG with its standard single-source entity schema exhibits provenance collapse at multi-document scale: when the same entity is mentioned in multiple documents, only the first-ingested doc's location is retained. This limitation is paradigm-level, not implementation-specific — it follows from the canonical Graph RAG design pattern."

## Why this was later reversed

Two deep-research rounds in 2026-05-13 ([[Graph-RAG-At-Scale-Research-2026-05-13]]) showed that the original Decision A framing was **half-wrong**:

The MERGE-on-name pattern is canonical (Microsoft GraphRAG does effectively the same, just on `(title, type)`). But the choice to **overwrite** provenance on `ON MATCH SET` — rather than **append** to an array — is **not canonical**. Every major production system preserves per-mention provenance somehow:

- Microsoft GraphRAG: appends to `text_unit_ids[]` array
- LightRAG: joins to GRAPH_FIELD_SEP-separated `source_id` list
- neo4j-graphrag: per-chunk Entity nodes + FROM_CHUNK edges
- HippoRAG: never merges; synonymy edges

The overwrite-on-merge was a localized engineering choice we made, not paradigm-required behavior. A reviewer who's read Edge et al. 2024 or the neo4j-graphrag docs could legitimately flag it as a fixable engineering bug.

This decision was therefore reversed in [[2026-05-13_lexical-graph-rework-option-b]].

## What we kept from this decision

The thesis **still** has a paradigm-level Graph RAG limitation finding — just a different one. The deep research separately confirmed that **body-text conditional rules are genuinely unsolved in entity-extraction-based knowledge graphs**:

- Best published extraction accuracy on real regulatory text: ~74 F1 (Horner et al. 2025/26)
- SOTA paper specifically targeting this problem (Chung et al., GraphCompliance 2026): +4.1–7.2 pp micro-F1
- Microsoft GraphRAG's `extract_claims` is "off by default … requires prompt tuning"

So the thesis still claims a paradigm-level Graph RAG limitation — see [[Body-Text-Rule-Limitation]] — but it's a different limitation than the one this decision tried to claim.

## Consequences of the reversal

- 1–2 days of engineering work scheduled (see [[2026-05-13_lexical-graph-rework-option-b]])
- Thesis comparison sharpens: post-fix, we compare "canonical neo4j-graphrag-style Graph RAG" vs Vector vs PageIndex — stronger framing
- Two distinct limitations are now cleanly separated in the thesis: engineering (fixed) vs paradigm (documented + cited)

## Related decisions

- **Supersedes**: this decision
- **Superseded by**: [[2026-05-13_lexical-graph-rework-option-b]]
- Related context: [[2026-05-11_professor-corrections-corpus-and-archetypes]] (the upstream multi-doc push)

## Related concepts

- [[Provenance-Collapse]]
- [[Body-Text-Rule-Limitation]] — the limitation we *still* claim
- [[Lexical-Graph-Schema]] — the fix being adopted
