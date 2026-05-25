# Decision: Adopt Professor's Corrections — Multi-Doc Corpus + Hypothesis-Shaped Archetypes

**Tags**: #decision #multi-doc

## Status

✅ Accepted; in active implementation (currently at 3 of target 10 docs).

## Date

2026-05-11

## Context

Direct correction from Prof. Dr. Iftikhar Ahmed during a thesis review meeting. Two specific instructions:

### Correction 1 — "Include more documents"

> "Include more documents so that it becomes difficult and confusing for the system to decide — that's when you'll understand how strong the system is."

Pre-correction state: corpus was 1 document (Faculty Handbook, 145 pages). A single-doc corpus trivializes retrieval — no cross-doc disambiguation, no competing sources, no realistic distractor noise. [[Graph-RAG-Paradigm]]'s entity-resolution capability never gets tested at single-doc scale. Any reviewer would dismiss findings as corpus-specific.

### Correction 2 — "Categorize the questions"

> "Categorize the questions — figure out which kind of questions work better with which mode."

Pre-correction state: original test plan was a flat split (30 factual / 30 relational / 20 multi-hop / 10 unanswerable / 10 ambiguous). These were *surface-feature labels*, not *hypotheses*. Each category should be a *prediction* about which paradigm should excel, so the ablation surfaces a paradigm-selection framework, not just aggregate scores.

## Decision

### Corpus expansion
Expand to **5–10 documents** of similar institutional nature (same university — University of Michigan). Deliberately include:
- **Overlapping topics across docs** (e.g., conflicts of interest in Faculty Handbook AND Procurement Policy)
- **Distractor content** (docs that look keyword-relevant but answer-irrelevant)
- **Conflicting sources where natural** (real disagreements between docs)

Status: Doc 1 + Doc 2 + Doc 3 ingested. Targets 10.

### Query archetype redesign
Reframe categories around **paradigm-strength hypotheses**. See [[Query-Archetype-Taxonomy]] for the 7-archetype version:

| Archetype | Predicted winner |
|---|---|
| Local fact | Vector RAG |
| Definitional | Vector RAG |
| Relational | Graph RAG |
| Multi-hop synthesis | PageIndex |
| Cross-doc disambiguation | Graph or PageIndex |
| Negation / scope-sensitive | All struggle |
| Unanswerable | All abstain (good) or hallucinate (bad) |

Each archetype produces a testable hypothesis. Results table becomes a **paradigm-selection framework**.

## Alternatives Considered

| Alternative | Rejected because |
|---|---|
| **Stick with 1-doc corpus** | Examiner-vulnerability + can't show paradigm-distinguishing failure modes |
| **Different docs from different institutions** | Loses natural overlap/conflict; cross-doc cases feel artificial |
| **Keep flat 5-category test plan** | Doesn't produce paradigm-selection findings — just aggregate metrics |
| **Aim for 50+ docs immediately** | Out of scope for master's thesis; 10 is enough for paradigm-level findings |

## Consequences

### Positive
- Thesis claim moves from "we built 3 modes" → "we identified a paradigm-selection framework empirically"
- Cross-doc disambiguation becomes testable (revealed [[Provenance-Collapse]] etc.)
- Reviewer-defensibility: examiner can't dismiss findings as corpus-specific
- Each test query maps to a hypothesis — clearer narrative

### Negative / Cost
- Ingestion cost roughly linear in doc count: each new doc requires GPT entity extraction (~few min compute, ~$1–2)
- Pipeline must be multi-doc-aware (drove implementation of [[Lexical-Graph-Schema]], [[Multi-Tree-Routing]], [[Per-Doc-Diversification]])
- Test dataset authoring still pending (heavier lift — needs ground truth per question)
- Test dataset structure must be redesigned around archetypes

### Direction-changing implications

This decision triggered the entire multi-doc upgrade work logged in [upgrade.md](../../upgrade.md) §13:
- [[2026-05-11_thesis-multidoc-database]] — new Neo4j DB for clean state
- [[2026-05-11_doc-aware-extraction-prompt]] — Level-2 prompt for cross-domain extraction
- [[2026-05-11_bump-token-caps-for-quality]] — fixed JSON truncation that broke entity extraction
- [[2026-05-11_skip-graph-rag-schema-rework]] — initial decision (later reversed)
- [[2026-05-13_lexical-graph-rework-option-b]] — reversal after deep research

## Document corpus state (as of 2026-05-13)

| # | Doc | Pages | Status |
|---|---|---|---|
| 1 | Faculty Handbook | 145 | ✅ ingested across all 3 modes |
| 2 | Export Control Policy | 25 | ✅ ingested across all 3 modes |
| 3 | Procurement Policy | 13 | ✅ ingested across all 3 modes |
| 4 | Student Handbook | — | Not yet acquired |
| 5 | Sabbatical / Leave Policy | — | Not yet acquired |
| 6 | HR Policies / Benefits | — | Not yet acquired |
| 7 | Anti-Harassment / Title IX | — | Not yet acquired |
| 8–10 | TBD | — | Not yet acquired |

## Related decisions

- [[2026-05-11_thesis-multidoc-database]]
- [[2026-05-11_doc-aware-extraction-prompt]]
- [[2026-05-11_bump-token-caps-for-quality]]
- [[2026-05-11_skip-graph-rag-schema-rework]]
- [[2026-05-13_lexical-graph-rework-option-b]]

## Related concepts

- [[Query-Archetype-Taxonomy]]
- [[Multi-Doc-Entity-Disambiguation]]
- [[Cross-Doc-Conflict-Detection]]
