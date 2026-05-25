# Query Archetype Taxonomy

**Tags**: #thesis-finding #decision

## Definition

A **query archetype taxonomy** is a categorization of user queries where each category encodes a hypothesis about which retrieval paradigm should excel. The professor's 2026-05-11 correction reframed the thesis test dataset around this idea: don't just label questions by surface features ("factual" / "multi-hop") — categorize them by what paradigm-property they test.

Each archetype predicts a *winner* among [[Vector-RAG-Paradigm]], [[Graph-RAG-Paradigm]], [[PageIndex-Paradigm]], and the ablation surfaces whether the predictions hold.

## Why this matters

The professor's exact framing (paraphrased): *"Categorize the questions — figure out which kind of question works better with which mode."*

The thesis output should be a **paradigm-selection framework**, not a system report. Each category should generate findings like:

> "Local-fact queries → Vector RAG wins because [reason X]. Relational queries → Graph RAG wins because [reason Y]. Multi-hop synthesis → PageIndex wins because [reason Z]."

This is closer to a publishable contribution than "we built three modes and compared aggregate scores."

## The 7-archetype taxonomy

Refined from an initial 10-archetype draft to 7 cleaner buckets (each with ~10–15 test questions in the planned dataset of 70–100 total):

| # | Archetype | Predicted winner | Hypothesis |
|---|---|---|---|
| 1 | **Local fact** | [[Vector-RAG-Paradigm]] | Dense embedding rewards proximity to the source paragraph |
| 2 | **Definitional** | [[Vector-RAG-Paradigm]] | Tight semantic match to definition language |
| 3 | **Relational** | [[Graph-RAG-Paradigm]] | Entity-relationship structure mirrors query structure |
| 4 | **Multi-hop synthesis** | [[PageIndex-Paradigm]] | Tree-walk navigates document structure for multi-section answers |
| 5 | **Cross-doc disambiguation** | Graph or PageIndex | Tests handling of same-entity-in-multiple-docs |
| 6 | **Negation / scope-sensitive** | All struggle | "Which faculty are NOT eligible for X" — every paradigm has weaknesses |
| 7 | **Unanswerable** | All abstain (good) or hallucinate (bad) | Abstention rate is the metric |

**Conflicting sources** (8th candidate) deferred: requires docs with actual contradictions; rare with current 3 docs (FH + ECP + Procurement). Add when corpus reaches 5+ docs in overlapping domains.

## How this maps to existing diagnostic queries

The 4 queries in [`run_diagnostics.py`](../../run_diagnostics.py) (run repeatedly during multi-doc work) cover 4 of these 7 archetypes:

| Diagnostic | Archetype |
|---|---|
| Q1 (BIS) | Doc-2-only fact (sub-archetype of local fact) |
| Q2 (ORSP) | Cross-doc disambiguation |
| Q3 (compliance synthesis) | Multi-hop synthesis |
| Q4 (research sharing) | Conflict probe (related to negation / scope) |

Remaining archetypes to cover when the full test dataset is built: definitional, relational, negation, unanswerable.

## How it shapes the test dataset

The test dataset (`data/test_set/test_questions.json`, planned) will be structured around these archetypes. Each test question is annotated with:

- `archetype`: one of the 7
- `question`: natural-language query
- `expected_answer`: ground truth (for RAGAS faithfulness comparison)
- `source`: `{doc_name, page, section}` — verifiable
- `difficulty`: easy / medium / hard
- `paradigm_predictions`: per mode, predicted `correct` / `partial` / `likely_fail`
- `rationale`: 1–2 sentences on why this question tests the archetype's hypothesis

The plan was issued as a research prompt for an external Claude instance to author from the actual docs.

## How this differs from the original 5-bucket plan

CLAUDE.md originally listed:
- 30 factual
- 30 relational
- 20 multi-hop
- 10 unanswerable
- 10 ambiguous

Two changes:
1. **Surface-feature labels became hypothesis-shaped archetypes** (each category encodes a prediction)
2. **"Ambiguous" got split out** — replaced with negation/scope (a specific failure mode) and conflict probing (a specific multi-doc case)

## Validation strategy

For each test question, after running all 3 modes, compare:
- **Predicted winner** vs **actual best performer** (by faithfulness + relevance)
- **Per-archetype aggregate**: does the predicted-winner-rate match the per-archetype hypothesis?

If predictions hold consistently → strong paradigm-selection framework. If predictions fail → either the hypotheses need revision OR specific paradigm implementations have unexpected behaviors (also a finding).

## Citations

- The taxonomy itself is the thesis's contribution; no direct citation
- Related work on RAG ablation by query type: [[MultiHop-RAG-Benchmark]] (Tang & Yang 2024, planned citation)
- Related work on archetype-based eval design: [[CRAG-Benchmark]] (Meta/AAAI 2024, planned citation)

## Related concepts

- [[Vector-RAG-Paradigm]], [[Graph-RAG-Paradigm]], [[PageIndex-Paradigm]] — the three modes being differentiated
- [[Cross-Doc-Conflict-Detection]] — the 8th archetype deferred
- [[Diagnostic-Suite]] — concrete instance running 4 of 7 archetypes

## See also

- Decision: [[2026-05-11_professor-corrections]] — the trigger for this taxonomy
- Implementation: [[Diagnostic-Suite]]
- Finding: [[2026-05-11_six-paradigm-failure-modes]] (uses subset of archetypes)
