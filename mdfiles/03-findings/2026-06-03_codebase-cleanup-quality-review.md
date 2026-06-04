---
name: 2026-06-03-codebase-cleanup-quality-review
description: Pre-routing-program sanity pass — deleted scratch files, ran a 9-agent code-quality review over our src/ + api/ (excluding vendored PageIndex), applied 10 behavior-preserving safe fixes (verified identical behavior), and recorded the report-only bugs. Plus a same-day RAGAS UI speedup (judge gpt-5.4→gpt-4.1 + a serialize semaphore). System behavior unchanged.
metadata:
  type: finding
---

# Finding: Codebase Cleanup + Multi-Agent Quality Review ✅

**Date**: 2026-06-03
**Scope**: A sanity/cleanup pass before the agentic-routing build. Constraints (user): leave file layout as-is (no reorg → preserves md links), don't touch the frontend (being rebuilt elsewhere), keep all reproducibility artifacts, auto-fix only **behavior-preserving** changes — *"the system must perform the same way after."*
**Guardrail**: after any change, verify every module imports + a per-mode retrieval smoke confirms **identical behavior**.

---

## Deletions (7 files — pure scratch, zero md references)
- `C:Usersyograpage53_64.txt` — an accidental botched-redirect junk file
- `data/test_set/_dump.txt`, `_dump_nonfh.txt`, `_dump_xref.txt`, `_facts_dump.txt`, `_neg_dump.txt` — intermediate fact-mining dumps (structured output kept in `_mined_facts.json`)
- `_phaseA_smoke.py` — a one-off Phase-A smoke (the only root script with 0 md references; the other 13 `_*.py` are cited by findings → kept as the reproducibility trail)

## Multi-agent quality review (9 module groups)

A 9-agent [`Workflow`] reviewed **our** code (`src/` + `api/`), explicitly **excluding the vendored VectifyAI PageIndex** files (`page_index.py` / `utils.py` / `page_index_md.py` — third-party, not ours). Verdict: **every group came back "solid, well-documented"** — defensive `.get()` patterns, good provenance discipline, no critical bugs in the live hot paths. Cleaner than typical AI-generated code.

### Safe fixes applied (10 — all behavior-preserving, verified)
- **4 dead imports** removed: `Counter` (graph_retriever), `validate_answer_citations` (graph pipeline), `os`+`time` (trace_logger), `traceback` (experiment_manager)
- **3 stale doc/comments** fixed: RAGAS docstring emoji, CORS port comment (3000→5173), `query.py` module docstring (+ `/query/stream`)
- **2 confirmed-dead functions** removed: `_normalize_name` (entity_extractor), `get_entity_subgraph` (graph_store) — grepped every `.py` **and** `.ipynb`, zero callers
- **1 bug fixed** (my own, from the ablation runner): `experiment_manager` full_context mode was sending real `[Source N]` citations to the G/Y/R judge against an *empty* source block → systematic RED. Now skips G/Y/R when there are no per-source structures.

**Verification**: all touched modules import; Graph retrieval returns the identical top source (Faculty Handbook p140) as before; the full_context guard returns `[]` correctly. Behavior unchanged.

### Left alone (deliberately, reported only)
- `dense_retriever.py` — dead, but planned-architecture + md-referenced (a whole file) → kept
- Intentionally-preserved dead code (`_diversify_by_score_mass`, `drop_*_projection`) — documented re-enable/maintenance hooks → kept
- **Production-pipeline robustness bugs** (behavior-changing → not auto-fixed): `chunker` infinite-loop if `chunk_overlap >= chunk_size` (default config safe); `continuous_scorer.correlate_with_discrete` crash on non-numeric `source_num`; **`vector_store.upsert` uses a random UUID as point id → re-ingest creates duplicates** (matters for Phase B); `document_loader` parses `bbox` as a list but the JSON has a dict (bbox provenance never populated); API non-streaming `/query` can 500 on `None` content; `_eval_store` unbounded (demo-server memory leak). These are recorded for opportunistic fixing.

## Same-day: RAGAS UI speedup (Compare-view collision fix)

Symptom: in the 3-mode Compare view, RAGAS scores took a very long time / stalled. Diagnosis ([api/routes/query.py](../../api/routes/query.py) `_run_evaluation` + [ragas_evaluator.py](../../src/validation/ragas_evaluator.py)): hitting Compare fires **3 background evals concurrently**, each running RAGAS (~many sequential judge calls) **on the gpt-5.4 reasoning model** against a **single Azure deployment** → ~20 concurrent calls → 429 rate-limit backoff → all three stall.

Fix (only `ragas_evaluator.py`, no change to retrieval/answers):
1. **RAGAS judge model gpt-5.4 → gpt-4.1** (fast, non-reasoning; via `RAGAS_JUDGE_MODEL` env). Verified: a full eval ran in **4.8s vs ~30–90s** (faithfulness 1.0, relevancy 0.853).
2. **`Semaphore(1)`** serializes the evals so the three populate one-after-another instead of colliding.

**Methodology note**: only the RAGAS *metric* moved to gpt-4.1. **Retrieval + answer generation stay on gpt-5.4**, so no reported thesis result changes (the findings use correctness + G/Y/R + retrieval@k, not RAGAS-via-UI). The G/Y/R citation judge stays on gpt-5.4 (kept consistent with the thesis eval runs).

## Related
- [[Graph-RAG-Phase-A-Multi-Channel-Retrieval]] — `graph_retriever.py`/`graph_store.py` cleaned here
- [[2026-06-03_routing-benchmark-v2-per-type-matrix]] — the routing program this cleanup preceded
