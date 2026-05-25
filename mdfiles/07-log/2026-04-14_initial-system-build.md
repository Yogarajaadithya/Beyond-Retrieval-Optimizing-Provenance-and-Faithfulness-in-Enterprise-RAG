# Session Log: Initial System Build

**Tags**: #log

## Date

2026-04-14 (consolidating earlier work from project start)

## Context entering the session

This entry summarizes the **pre-multi-doc baseline** state of the project as of mid-April 2026. The work up to this point was the foundational system build — all 3 retrieval modes, citation validator, RAGAS, API, frontend — all on a single document (Faculty Handbook, 145 pages).

This wasn't a single "session" but rather captures the consolidated state at the time the project was first deemed "demo-ready."

## What was built

By 2026-04-14, the following was complete and working end-to-end:

### Infrastructure
- Qdrant Cloud free tier: collection `faculty_handbook`, **585 chunks** from Faculty Handbook
- Neo4j local Windows service: database `thesis123`, **1,933 entities + 1,260 relationships** from Faculty Handbook (original FH-specific prompt)
- PageIndex: one cached tree (`data/pageindex/Faculty Handbook_tree.json`)
- Python 3.12.3 .venv
- FastAPI backend on port 8000
- Vite + React frontend on port 5173

### Three retrieval modes
- **Normal RAG**: ~4 s per query — Qdrant + BM25 + RRF + cross-encoder reranker. See [[Normal-RAG-Pipeline]].
- **Graph RAG**: ~4 s per query — Neo4j keyword search + Qdrant chunk enrichment. See [[Graph-RAG-Pipeline]].
- **PageIndex**: ~6 s per query — single-tree mode, GPT tree-walk over Faculty Handbook. See [[PageIndex-Pipeline]].

### Evaluation
- Citation Validator with G/Y/R grading (see [[Citation-Validator-G-Y-R]])
- RAGAS faithfulness + answer relevancy (background task, 120 s hard timeout)
- Frontend "Faithfulness & Provenance" tab showing per-citation grades

### Foundational decisions made by this point

1. **LlamaParse as single provenance source** ([[2026-04-14_use-llamaparse-for-provenance]])
2. **Three-class faithfulness grading** ([[2026-04-14_three-class-faithfulness-grading]])
3. **Skip DeBERTa NLI validator** ([[2026-04-14_skip-deberta-nli-validator]])

### Bugs fixed during this period (per CLAUDE.md §Backend fixes)

- **RAGAS timeout guard** — wrapped `evaluate()` in a thread with 120 s timeout to prevent infinite hangs
- **Graph RAG Cypher keyword search** — added `text_span` matching alongside `name` matching
- **Graph RAG context formatting bug** — fixed source-block joining
- **Graph RAG chunk enrichment** — concatenates all matching chunks per page instead of picking one
- **Graph RAG token tracking** — `GraphRAGResult` now has `llm_calls`, `prompt_tokens`, `completion_tokens`
- **Frontend "Faithfulness & Provenance" tab** — accumulates ALL evaluations as scrollable history
- **Frontend `[Source N]` citations** — clickable, scroll to source, highlight for 2s
- **Frontend markdown rendering** — `*italic*`, headings, bullets render properly
- **Frontend source cards** — shown inline below answer, expandable
- **Compare button fix** — `onCompareAll` was in type but missing from props destructuring

## State at end of this period

System works. Demo runs. All 3 modes operational. Citation grading visible in frontend.

But: only 1 document. The professor's correction was about to change everything.

## What was missing / pending

- Test dataset (planned 100+ questions, none yet written)
- Human-annotated G/Y/R ground truth (planned 50–100 pairs)
- Ablation experiments (planned 12, none yet run)
- Trace logger (planned per-query JSON logs, not built)
- Continuous faithfulness score (planned alongside G/Y/R, not built)
- Agentic routing (bonus, not built)
- **Multi-doc support** (listed as "NICE TO HAVE" — about to become critical)

## What came next

The professor's 2026-05-11 corrections changed the priority order radically. See [[2026-05-11_multi-doc-foundation]].

## Related concepts

- [[Vector-RAG-Paradigm]], [[Graph-RAG-Paradigm]], [[PageIndex-Paradigm]] (all foundational by this point)
- [[Citation-Faithfulness-Grading]]

## See also

- Decision: [[2026-04-14_use-llamaparse-for-provenance]], [[2026-04-14_three-class-faithfulness-grading]], [[2026-04-14_skip-deberta-nli-validator]]
- Next log: [[2026-05-11_multi-doc-foundation]]
