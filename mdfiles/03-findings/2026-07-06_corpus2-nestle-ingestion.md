---
name: 2026-07-06-corpus2-nestle-ingestion
description: Professor Rec 1 (second corpus) — corpus 2 (Nestlé, 11 corporate governance/compliance PDFs) ingested end-to-end into all three retrieval modes, fully isolated from corpus 1. Normal RAG → nestle_corpus2 Qdrant collection (376 pts), Graph RAG → corpus2 Neo4j DB (2461 entities / 2631 rels), PageIndex → 11 trees in data/pageindex_corpus2. Smoke test across 5 questions × 3 modes passed with paradigm differences already emerging. Test set + evaluation (Phases 3–5) remain.
metadata:
  type: finding
---

# Finding: Corpus 2 (Nestlé) Ingestion Across All Three Modes

**Date**: 2026-07-06
**Context**: Professor Recommendation 1 — *"Add at least one more corpus… another enterprise-style corpus. Without this, the work will be seen as a case study."* This finding covers the ingestion + smoke test (Phases 0–2 of the corpus-2 plan). The verified test set (Phase 3) and evaluation/generalization analysis (Phases 4–5) remain for future sessions.
**Orchestrator**: [`_ingest_corpus2.py`](../../_ingest_corpus2.py) · **Smoke test**: [`_smoke_corpus2.py`](../../_smoke_corpus2.py)

---

## The corpus

**Nestlé — 11 public corporate governance/compliance policy documents** (each PDF + LlamaParse JSON), in `data/document2/Doc__1..11/`:

1. Code of Business Conduct (EN, 2025) — 36 pp
2. Corporate Business Principles
3. Human Rights Policy (June 2023)
4. Responsible Sourcing Core Requirements — 21 pp
5. Employee Relations Policy (Sept 2010)
6. The Nestlé Human Resources Policy (Sept 2012)
7. Policy on Safety and Health at Work (Aug 2010)
8. Policy on Environmental Sustainability
9. Guidance on Nestlé's Commitment against Bribery and Corruption (Feb 2015)
10. Quality Policy (March 2017)
11. Appendix to the Supplier Code (Responsible Use of Agricultural Materials)

**114 pages total** (vs corpus 1's 145 / 12 docs — comparable scale). Genre = corporate policy/governance/compliance, deliberately chosen to be a **different organization but the same genre** as corpus 1 (University of Michigan), so the [[Query-Archetype-Taxonomy]] and Graph-RAG tuning transfer while still countering the "case study" critique. See [[Vector-RAG-Paradigm]] / [[Graph-RAG-Paradigm]] / [[PageIndex-Paradigm]] for the three modes.

---

## Design principle — total isolation from corpus 1

Corpus 2 is evaluated *independently* (a generalization test, not a merged corpus — merging would create cross-corpus false `:RELATES_TO` links on generic entities like "Board"/"Committee" and muddy per-corpus comparison). Each store is separate:

| Store | Corpus 1 | Corpus 2 |
|---|---|---|
| Normal RAG (Qdrant collection) | `faculty_handbook` | **`nestle_corpus2`** |
| Graph RAG (Neo4j database) | `thesis-mdv2` | **`corpus2`** |
| PageIndex (tree dir) | `data/pageindex/` | **`data/pageindex_corpus2/`** |

`thesis-mdv2` and `faculty_handbook` were **never touched**.

---

## How corpus-awareness was added (Phase 0)

Key realization: **Normal + Graph need zero code changes.** `VectorStore()` reads `QDRANT_COLLECTION` and `GraphStore()` reads `NEO4J_DATABASE` from env, and `load_dotenv(override=False)` means a value set in the environment wins over `.env`. So the orchestrator sets those env vars and runs the existing `ingest.py` / `ingest_graph.py` unchanged as subprocesses — no risk to corpus-1 code paths. Only PageIndex (hardcoded paths) needed parametrizing.

**Code changes (all backward-compatible, corpus 1 unaffected):**
- [`src/storage/vector_store.py`](../../src/storage/vector_store.py) — **upsert dedup fix**: point id is now a deterministic `uuid5(doc_name|chunk_index|char_start|char_end)` instead of a fresh random `uuid4`, so re-ingestion overwrites instead of duplicating (the [[2026-06-03_codebase-cleanup-quality-review|cleanup review]] flagged this). Also added `ensure_payload_indexes()` — `create_collection` now auto-creates the `doc_name` (keyword) + `page_number` (integer) payload indexes that Graph-RAG's chunk-pull scroll-filter requires (corpus 1 had them created ad-hoc; a fresh collection had none → 400 error until fixed).
- [`src/pageindex_rag/tree_builder.py`](../../src/pageindex_rag/tree_builder.py) — `TreeBuilder(output_dir=…)` so corpus-2 trees isolate.
- [`src/pageindex_rag/pipeline.py`](../../src/pageindex_rag/pipeline.py) — `PageIndexPipeline(tree_dir=…, docs_root=…)`; threaded into `_discover_all_trees` + `_find_pdf`. (Also removes the previously-hardcoded `data/documents` PDF root — a latent bug since that folder was renamed to `data/document1`.)
- [`src/pageindex_rag/page_index.py`](../../src/pageindex_rag/page_index.py) (vendored) — **`offset=None` crash fix** in `add_page_offset_to_toc_json`: when PageIndex's TOC page-offset detection finds no consistent mapping it returns `None`, and `int + None` crashed the whole build. Now defaults `offset=0`. This bug hit doc 8 (Environmental Sustainability) and would have bitten corpus 1 too on the right document.

**Data prep:** 3 docs had LlamaParse output named `output.json` (not the doc title) → all 3 would collapse to `doc_name="output"`. Renamed each to match its PDF stem so `doc_name` is unique + consistent across all three stores (Normal + Graph both key on the JSON stem; PageIndex on the PDF stem — now identical).

---

## Ingestion results (Phase 1) — verified in every store

| Mode | Store | Result |
|---|---|---|
| Normal RAG | Qdrant `nestle_corpus2` | **11 docs, 376 points**, status green |
| Graph RAG | Neo4j `corpus2` | **11 Documents, 376 Chunks, 2,461 Entities, 2,631 Relationships, 15,464 Mentions** |
| PageIndex | `data/pageindex_corpus2/` | **11 trees** |

Chunk count (376) matches exactly across Qdrant points and Neo4j Chunk nodes — confirms Graph RAG pulled every chunk correctly. All 11 docs present in all three (verified by direct query, not just logs).

**Validation (Phase 0.1)**: all 11 PDFs are text-based (zero scanned), and **PDF page count == JSON page count for every doc** — so PageIndex's PyMuPDF numbering aligns with LlamaParse's, and provenance won't drift across paradigms. 3 docs each had 1 empty-text page (cover/divider), non-blocking.

---

## Smoke test (Phase 2) — PASS

5 questions × 3 modes end-to-end (retrieve + generate + cite). All modes work; provenance (doc + page) is correct; abstention works. Per-paradigm differences already emerge with **no tuning** — the core thesis signal, reproducing on a fresh corpus:

| Question | Normal | Graph | PageIndex |
|---|---|---|---|
| Conflicts of interest | ✅ (p21) | ✅ | ✅ |
| Child labour (ILO 138/182) | ✅ | ✅ | ✅ |
| Human Rights Policy scope | ⚠️ abstained (retrieved wrong docs) | ✅ | ✅ |
| Facilitation payments | ⚠️ abstained | ⚠️ abstained | ✅ |
| Share price (unanswerable) | ✅ abstained | ✅ abstained | ✅ abstained |

PageIndex answered facilitation-payments where the others abstained; Graph+PageIndex answered Human-Rights-scope where Normal missed it; the unanswerable was correctly refused by all three. Consistent with corpus 1's per-type patterns ([[2026-06-03_routing-benchmark-v2-per-type-matrix]]).

---

## What remains (Phases 3–5)

1. **Phase 3 — verified Nestlé test set** (~50 Q across the 9 [[Query-Archetype-Taxonomy]] types): mine facts → author questions → verify every answerable quote is an exact in-doc substring + every unanswerable absent. The dominant remaining effort.
2. **Phase 4 — evaluate corpus 2** (3 modes, fair hardened prompt; correctness + G/Y/R + latency + cost + retrieval@k) + significance + per-type breakdown.
3. **Phase 5 — generalization analysis**: do the corpus-1 per-type patterns hold on corpus 2 (does PageIndex still win synthesis? does *retrieval ≠ synthesis* reproduce)? Framed as generalization, not raw score parity.

**Retrieval-side eval note**: `experiment_manager.py`'s PageIndex branch still constructs `PageIndexPipeline()` without `tree_dir`/`docs_root`, so it must be made corpus-aware (or a corpus-2 eval harness written) before Phase 4. Normal + Graph there already respect the env vars.

---

## Related
- [[2026-07-06_full-ablation-run-and-significance-tests]] — the corpus-1 evaluation this will be compared against
- [[2026-07-06_human-annotation-judge-validation]] — the judge validation that certifies the grading applied to both corpora
- [[2026-06-03_routing-benchmark-v2-per-type-matrix]] — the corpus-1 per-type patterns to test for generalization
- [[2026-06-03_codebase-cleanup-quality-review]] — where the `vector_store.upsert` dup bug was first flagged (now fixed here)
