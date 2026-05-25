# Session Log: Multi-Doc Foundation Laid

**Tags**: #log #multi-doc

## Date

2026-05-11

## Context entering the session

Two major external inputs reshaped the work:

### Professor's corrections (2026-05-11)
Prof. Iftikhar Ahmed gave two direction-changing instructions during a thesis review:

1. **"Include more documents so that it becomes difficult and confusing for the system to decide — that's when you'll understand how strong the system is."**
2. **"Categorize the questions — figure out which kind of questions work better with which mode."**

See [[2026-05-11_professor-corrections-corpus-and-archetypes]].

Pre-correction state: 1 doc (Faculty Handbook), 5-bucket test plan with surface-feature labels. The corrections required:
- Expanding to 5–10 docs from same institution
- Restructuring test categories as paradigm-strength hypotheses

### Doc 2 acquired
The user provided Doc 2: **"Export Control Policy — U-M Export Control Program Manual"** (25 pages, same university as Faculty Handbook). Both JSON (LlamaParse) and PDF available.

## What was done in this session

### 1. Doc 2 ingestion into Normal RAG (~10 min)
- Found bug in [`src/ingestion/document_loader.py:82`](../../src/ingestion/document_loader.py): `pages_raw = raw ("pages", [])` — missing `.get`. Fixed.
- Added `--input` CLI flag to [`ingest.py`](../../ingest.py); changed hardcoded `DATA_PATH` to `DEFAULT_INPUT` pointing at Doc_1 subfolder
- Ingested Doc 2: 25 pages → 70 hierarchical chunks → embedded → pushed to Qdrant
- Qdrant collection: **585 → 655 points**

### 2. Decision to migrate to new Neo4j database
The original `thesis123` DB had 1,933 entities extracted with the old FH-specific prompt. To keep extraction quality consistent across multi-doc work, we created **`thesis-multidoc`** as a new DB and preserved `thesis123` as historical snapshot. See [[2026-05-11_thesis-multidoc-database]].

Neo4j Desktop UI doesn't allow underscores in DB names — used hyphen (`thesis-multidoc`). Documented in [memory.md](../../memory.md).

### 3. Level-2 prompt + token-cap fix for Graph RAG (multi-iteration)

Made the Graph RAG extraction prompt domain-aware:
- Removed "Faculty Handbook" hardcoding ([[2026-05-11_doc-aware-extraction-prompt]])
- Added 3 new entity types (Regulation, License, Country) + "other appropriate type" escape clause
- Added `doc_context` parameter to entity extractor and CLI

**First re-ingest attempt failed** at ~50% page rate with JSON parse errors. Diagnosed as **`max_completion_tokens=2000` truncating output mid-string**. User's explicit guidance after seeing this:

> "u can burn gpt calls doesn't matter focus on quality"

Bumped:
- `max_completion_tokens`: 2000 → **8000**
- Page text input cap: 3500 → **12000 chars**

See [[2026-05-11_bump-token-caps-for-quality]].

### 4. Doc 1 + Doc 2 re-ingestion into Graph RAG

Re-extracted Doc 1 with the Level-2 prompt + token caps:
- **Zero JSON parse errors**
- Raw extractions: **5,762 entities, 4,372 relationships** (vs old 1,933 / 1,260 — ~3× richer)
- After Neo4j MERGE: **4,174 unique entities + 4,337 relationships**
- See [[2026-05-11_graph-rag-doc-1-reingested]]

Then Doc 2:
- Raw: 969 entities, 750 relationships
- After MERGE: **709 net new entities (260 merged), 745 net new relationships**
- Final state: 4,883 entities, 5,082 relationships
- Type taxonomy: 27 distinct types (vs rigid 9 before)
- Domain-specific types: Regulation (88 → 145), License (8 → 35), Country (4 → 23)

### 5. PageIndex tree build for Doc 2

Built Doc 2's tree (25 pages, 36 top-level nodes, 73 KB JSON, 100% TOC verification accuracy).

### 6. PageIndex pipeline rewrite for multi-tree routing

Vanilla PageIndex supports one tree per pipeline. Implemented [[Multi-Tree-Routing]]:
- `_discover_all_trees()` at init scans `data/pageindex/*_tree.json`
- `_select_trees()` at query time: LLM picks 1–2 docs based on first-top-level-summary
- Per-doc allocation in tree-walk + clip to top_k overall
- Backward compatibility preserved (passing explicit `pdf_path` triggers single-tree mode)

### 7. Decision to skip Graph RAG schema rework

At this point, [[Provenance-Collapse]] was already known as a multi-doc consequence of `entity name UNIQUE` + `ON MATCH SET only updates type`. Decision made to **skip** the schema rework and document it as a paradigm-level finding instead. See [[2026-05-11_skip-graph-rag-schema-rework]] — **later reversed** by [[2026-05-13_lexical-graph-rework-option-b]].

### 8. The 4-query diagnostic suite

Created [`run_diagnostics.py`](../../run_diagnostics.py) with 4 queries covering 4 of 7 archetypes from [[Query-Archetype-Taxonomy]]:
- Q1: Doc-2-only fact ("What is BIS?")
- Q2: Shared entity ("ORSP role at the University")
- Q3: Cross-doc synthesis ("compliance for research integrity AND export controls")
- Q4: Conflict probe ("conditions for sharing research with international colleagues")

### 9. Run #1 of the diagnostic suite

Surfaced **6 distinct multi-doc failure modes**. See [[2026-05-11_six-paradigm-failure-modes]].

### 10. Fix #3 (Normal RAG per-doc cap) + Fix #5 (PageIndex per-doc allocation)

Two engineering bugs identified by Run #1 were fixed:
- **Fix #3**: Normal RAG reranker scores ALL candidates, then `_diversify_by_doc()` enforces 60% per-doc soft cap. See [[Per-Doc-Diversification]] and [[2026-05-11_diagnostic-suite-fixes]].
- **Fix #5**: PageIndex tree-walk allocates `ceil(top_k / N_selected)` per doc, then clips to `top_k`. See [[Multi-Tree-Routing]].

### 11. Run #2 of the diagnostic suite

Verified both fixes:
- Q2 Normal RAG: FH:4 ECP:1 → **FH:3 ECP:2** ✅
- Q3 Normal RAG: ECP:5 → **ECP:4 FH:1** ✅
- Q3 PageIndex: ECP:5 → **ECP:3 FH:2** ✅
- Q1 (single-doc dominant): unchanged correctly

Remaining failures left as documented paradigm-level findings.

### 12. Started [upgrade.md](../../upgrade.md)

Began the granular execution log for multi-doc work. The user explicitly distinguished this from CLAUDE.md (project context) and memory.md (quick reference) — upgrade.md is the rolling chronological log.

## End-of-session state

- Qdrant: 655 points (Doc 1: 585 + Doc 2: 70)
- Neo4j `thesis-multidoc`: 4,883 entities + 5,082 relationships
- PageIndex: 2 trees cached
- All 3 modes multi-doc-aware
- 6 failure modes characterized: 2 fixed, 4 documented for thesis

## Lessons / observations

- **Token caps matter**: the 2000 → 8000 bump revealed that **the original Faculty Handbook ingest was probably silently failing on ~30–40% of dense pages** — meaning the 1,933 entities reported originally undercounted by ~50%
- **DB migration was the right call**: keeping all 3 docs in a consistent extraction state preserves ablation fairness
- **Diagnostic Run #1 was high-value**: 6 failure modes surfaced in one ~15-min run, with most being either fixable engineering or thesis-relevant findings
- **Multi-tree routing turned out simple**: the per-doc allocation fix was small and high-impact

## What came next

The next major event was 2026-05-13 — Doc 3 ingest, real-user 2/3-vote failure, deep research, reframing. See [[2026-05-13_failure-discovery-and-research]].

## Related concepts

- [[Vector-RAG-Paradigm]], [[Graph-RAG-Paradigm]], [[PageIndex-Paradigm]]
- [[Provenance-Collapse]]
- [[Multi-Tree-Routing]]
- [[Per-Doc-Diversification]]

## See also

- Decisions: [[2026-05-11_thesis-multidoc-database]], [[2026-05-11_doc-aware-extraction-prompt]], [[2026-05-11_bump-token-caps-for-quality]], [[2026-05-11_skip-graph-rag-schema-rework]], [[2026-05-11_diagnostic-suite-fixes]]
- Findings: [[2026-05-11_graph-rag-doc-1-reingested]], [[2026-05-11_six-paradigm-failure-modes]]
- Previous log: [[2026-04-14_initial-system-build]]
- Next log: [[2026-05-13_failure-discovery-and-research]]
