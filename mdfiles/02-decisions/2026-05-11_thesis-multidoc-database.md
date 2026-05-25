# Decision: New Neo4j DB `thesis-multidoc` for Multi-Doc Work

**Tags**: #decision #multi-doc

## Status

✅ Accepted; active database. Old `thesis123` DB preserved as historical snapshot.

## Date

2026-05-11

## Context

Before the multi-doc upgrade, all Graph RAG data lived in a Neo4j database named `thesis123`. It held 1,933 entities + 1,260 relationships extracted from Faculty Handbook (Doc 1 only), using the original Faculty-Handbook-specific extraction prompt.

When the multi-doc upgrade introduced the [[2026-05-11_doc-aware-extraction-prompt]] (Level-2 prompt, doc-domain-aware), the old entities had been extracted with an incompatible approach:
- **Old prompt**: hardcoded for Faculty Handbook, rigid 9-type taxonomy
- **New prompt**: doc-aware (`doc_context` parameter), loosened taxonomy with 12 baseline types + "other appropriate type"

If we kept appending to `thesis123`, the resulting graph would have **inconsistent extraction quality** — Doc 1's entities from the old prompt, Doc 2's from the new prompt. This would confound any ablation comparison ("is the difference due to the docs or the prompts?").

## Decision

Create a **new Neo4j database** `thesis-multidoc` for the multi-doc work. Re-ingest Doc 1 with the new prompt into the new DB, then ingest Doc 2+ with the same prompt.

Preserve `thesis123` as a **historical snapshot** ("Faculty-Handbook-only with original prompt") — useful for the thesis Limitations / Discussion chapter if we ever want to compare prompt-engineering impact on Graph RAG quality.

`.env` updated: `NEO4J_DATABASE=thesis-multidoc`.

## Database naming gotcha

Neo4j Desktop **does not allow underscores in database names**. The proposed name `thesis_multidoc` was rejected by the UI; we used hyphen instead: `thesis-multidoc`. This is documented in [memory.md](../../memory.md) so future-us doesn't get confused.

## Alternatives Considered

| Alternative | Rejected because |
|---|---|
| **Clear `thesis123` and re-ingest** | Loses the historical snapshot — can't later compare prompt-engineering impact |
| **Append Doc 2+ to `thesis123`** | Inconsistent extraction quality (Doc 1 = old prompt, Doc 2 = new prompt) — confounds ablation |
| **Multiple DBs per experiment** | Too granular; complicates session management |

## Consequences

### Positive
- Clean state for all multi-doc work
- Old DB preserved as a baseline for potential prompt-engineering ablation
- Consistent extraction pipeline across all docs

### Negative / Cost
- One-time re-ingestion of Doc 1 (~25–30 min, ~$1) — the slowest single operation of the multi-doc upgrade
- Two DBs to remember; risk of pointing `.env` to wrong one

### Outcome after re-ingestion
- Doc 1 in `thesis-multidoc`: **4,174 unique entities + 4,337 relationships** (vs old 1,933 + 1,260 in `thesis123`)
- ~3× richer extraction due to combination of doc-aware prompt + Level-2 token caps + relaxed taxonomy

This delta is itself a finding — see [[2026-05-11_graph-rag-doc-1-reingested]].

## Related decisions

- [[2026-05-11_doc-aware-extraction-prompt]] — the prompt change that forced this
- [[2026-05-11_bump-token-caps-for-quality]] — token cap change applied at the same time
- [[2026-05-11_professor-corrections-corpus-and-archetypes]] — root cause: multi-doc plan

## Related concepts

- [[Graph-RAG-Paradigm]]
- [[Graph-Store-Neo4j]]
