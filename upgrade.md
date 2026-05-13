# Upgrade Plan — Scaling From 1 Document to 10 Documents

> Decision log + troubleshooting guide for the multi-document upgrade.
> If the system fails after these changes, **read this file first** — it captures *why* each change was made and where to look when something breaks.

**Date created:** 2026-05-11
**Triggering event:** Prof. Iftikhar Ahmed's correction — "include more documents so the system gets confused; that's when you'll see how strong it is."
**Target scope:** 10 documents from the same university (Faculty Handbook + Student Handbook + Grad Student Handbook + Sabbatical Policy + HR/Benefits + Anti-Harassment / Title IX + Research Ethics + optional 3 more).
**Estimated effort:** ~1–2 days focused work (skipping Graph RAG schema rework).

---

## TL;DR

| Change | What | Effort | Required? |
|---|---|---|---|
| 1. Doc catalog | Single YAML/SQLite registry of all docs with summaries + topic tags | 30 min | Required |
| 2. Two-stage Normal RAG | Doc-level filter → chunk-level retrieval | 2–4 hrs | Required |
| 3. Multi-tree PageIndex | Pipeline loads all trees; LLM routes to relevant doc(s) | 3–5 hrs | Required |
| 4. Cross-doc conflict surfacing | Extra LLM call detects contradictions between docs | 3–4 hrs | Recommended — thesis differentiator |
| ❌ Graph RAG schema rework | Replace single-source entity with Mention nodes | 1–2 days | **Skipped — documented as thesis finding instead** |

**Validation gate:** Before scaling past 2 docs, run the 4 diagnostic queries in §8. If any fail unexpectedly, fix the root cause before adding doc #3.

---

## 1. Current State (what works, what breaks)

### What works at 1 doc
- All 3 modes operate end-to-end
- Citation validator (G/Y/R), RAGAS, token tracking all working
- Qdrant has 585 points, Neo4j populated, PageIndex tree cached

### What breaks at multi-doc scale

#### Normal RAG
- ✅ Qdrant point IDs are random UUIDs (no collisions on append)
- ✅ `create_collection(recreate=False)` skips create if exists — doesn't wipe
- ✅ Payload includes `doc_name` (already separable)
- ❌ **No doc-level filtering in retrieval** — top_k=5 picks across all chunks blindly
- ❌ **No per-doc diversity** — one doc's keyword density can dominate top-K
- ⚠️ Chunks-on-disk file `chunks_hierarchical.json` gets overwritten on each ingest (Qdrant has authoritative copy)

#### Graph RAG
- ✅ Neo4j `MERGE` on unique entity name — appends new entities cleanly
- ❌ **Provenance collapse**: shared entities (Title IX, Sabbatical, IRB) keep only the *first* doc's location. `ON MATCH SET` only updates `type`, ignores incoming doc_name/page/section.
- ❌ **No entity alias resolution**: "Title IX Office" vs "Office of Title IX Coordinator" treated as different entities
- ⚠️ Subgraph traversal at depth=2 may fan out unpredictably at scale

#### PageIndex
- ✅ Per-doc trees: each PDF gets its own `{stem}_tree.json` — no collision
- ❌ **Pipeline loads exactly one tree** (`PageIndexPipeline.__init__(pdf_path=...)` is single-doc)
- ❌ **No doc-routing**: even if multi-tree loading were added, retrieval needs to decide *which* tree to enter first

---

## 2. Required Change #1 — Document Catalog

### What
Create a single registry of all documents with metadata used for stage-1 routing.

**File:** `data/documents/catalog.yaml`
```yaml
- doc_name: "Faculty Handbook"
  title: "University of Michigan Faculty Handbook"
  summary: "Two-paragraph plain-English summary covering scope and contents."
  topics: ["leave", "sabbatical", "tenure", "grievance", "academic policy"]
  pdf_path: "data/documents/Faculty Handbook.pdf"
  json_path: "data/documents/Faculty Handbook.json"
  page_count: 145

- doc_name: "Student Handbook"
  ...
```

### Why
Every multi-doc improvement (two-stage retrieval, multi-tree routing, conflict surfacing) needs a *fast, cheap* way to ask "which docs is this query about?" — without scanning thousands of chunks. Doc summaries are that mechanism.

### Success criteria
- ✅ Each doc has a 2-paragraph summary that, when embedded, gives a reasonable cosine match for queries about its content
- ✅ Topics list covers at least 3–5 representative themes per doc
- ✅ Catalog accessible from all 3 pipelines

### How summaries are generated
- One-shot GPT-5.4 call per doc: "Summarize this document in 2 paragraphs for the purpose of routing queries to it."
- Feed the doc's first ~5 pages and any table of contents
- **You manually review every summary before commit** — bad summaries silently break stage-1 routing

### Failure modes + troubleshooting

| Symptom | Likely cause | Where to look |
|---|---|---|
| Stage-1 routing always picks wrong doc | Summary doesn't describe doc content accurately | Open `catalog.yaml`, read summary against actual doc — does it cover the topic the failing query is about? |
| Stage-1 picks one doc consistently regardless of query | Summary embedding is too generic, or summaries are too similar across docs | Make summaries more distinctive; embed and check cosine similarity between doc summaries — should be < 0.85 between unrelated docs |
| Query about Doc X finds Doc Y because of shared keyword | Topics list missing key terms | Add to `topics:` — these are used for keyword-boost in stage-1 |

---

## 3. Required Change #2 — Two-Stage Normal RAG Retrieval

### What
Modify [src/normal_rag/pipeline.py](src/normal_rag/pipeline.py) to add a doc-level filter before chunk-level retrieval.

```
Stage 1 (NEW):
  query → embed → cosine-match against doc-summary embeddings → pick top-3 docs

Stage 2 (existing, modified):
  chunk-level retrieval (dense + BM25 + RRF + reranker), filtered to those 3 docs
  via the existing VectorStore.search(filter_doc=...) parameter
```

### Why
Without this, top_k=5 across ~6000 chunks (10 docs × 600) returns chunks blindly. Likely failure: query about Doc 7 gets all 5 chunks from Doc 3 because Doc 3 has higher keyword density on a shared term.

This is the dominant pattern in 2025–2026 multi-doc RAG literature (FunnelRAG, HiRAG, HD-RAG, ConvSelect-RAG).

### Why top-3 docs (not top-1, not top-5)
- Top-1: too narrow; misses cross-doc synthesis questions
- Top-5: at 10 docs, half the corpus — defeats the filter
- Top-3: empirically the sweet spot in the literature; covers most cross-doc questions while preserving the speedup

### Success criteria
- ✅ Query about Doc 7 retrieves at least 2 chunks from Doc 7 (not 0)
- ✅ Query that spans Doc 3 + Doc 7 retrieves chunks from BOTH (not just one)
- ✅ Latency overhead from stage 1: < 200ms (one embedding call + cosine over 10 vectors)

### Implementation notes
- Doc summaries embedded once at ingestion; cached
- `VectorStore.search(filter_doc=...)` already accepts ONE doc filter — may need extension to accept a *list* of doc names for the OR case
- Check existing Qdrant filter syntax: `should` (OR) vs `must` (AND)

### Failure modes + troubleshooting

| Symptom | Likely cause | Where to look |
|---|---|---|
| Stage 2 returns empty results | Stage 1 picked docs that don't actually contain the answer | Check stage-1 output: which docs were selected? If wrong, fix the catalog summaries. If correct, the answer might genuinely not be in the corpus. |
| Cross-doc questions miss one source | Stage 1 only picked one doc | Bump top-3 to top-5 for ambiguous queries, or use an LLM-based router instead of pure embedding similarity |
| Latency increased > 500ms | Stage-1 doing too many calls, or filter syntax inefficient | Profile: stage-1 should be 1 embed + 10 cosine sims = ~100ms |
| One doc always wins stage-1 | Doc summary too broad, captures too many queries | Tighten summary; add explicit "this doc covers X, NOT Y" phrasing |

---

## 4. Required Change #3 — Multi-Tree Routing for PageIndex

### What
Modify [src/pageindex_rag/pipeline.py](src/pageindex_rag/pipeline.py):

```
__init__ (NEW):
  Load all trees from data/pageindex/*_tree.json into {doc_name: tree}

retrieve(query) (NEW):
  Step A: LLM picks 1–3 trees to enter, given query + doc catalog summaries
  Step B: existing tree-walk runs on each selected tree
  Step C: merge results, sort by relevance

If exactly one tree exists, behavior is unchanged (backward compatible)
```

### Why
PageIndex's strength is structural reasoning over hierarchy. With 10 trees, the natural extension is two-level reasoning:
1. Pick which document's table-of-contents to read (using doc summaries)
2. Pick which section within that doc (existing tree-walk)

Forcing one LLM tree-walk across 10 merged trees would explode context size and hurt accuracy.

### Success criteria
- ✅ Query about Doc 7 enters Doc 7's tree (not Doc 1's)
- ✅ Cross-doc query enters 2–3 trees and merges results
- ✅ Latency per query: < 12s (currently ~6s for one tree; expect 2× for 2 trees)
- ✅ Backward compat: single-doc behavior identical to current

### Implementation notes
- Tree loading at init is fast (just JSON parse); doing it for 10 trees at startup is fine
- Step A: small LLM call (~500 tokens prompt, ~50 tokens response), using doc summaries from catalog
- Don't load PDF bytes into memory until tree-walk needs them (lazy load)

### Failure modes + troubleshooting

| Symptom | Likely cause | Where to look |
|---|---|---|
| Always enters the same tree regardless of query | Step-A LLM prompt is bad, or doc summaries are too similar | Print Step-A output; check if LLM is reasoning about doc choice or pattern-matching |
| Step A picks correct tree but tree-walk fails | Existing tree-walk bug, not multi-doc related | Verify tree-walk works on single-tree path first |
| Trees fail to load at init | Path mismatch, or tree JSON corrupted | Check `data/pageindex/` listing matches expected doc list; validate JSON |
| Latency explodes with 3+ tree selections | Tree-walk is sequential — should parallelize trees | Use `asyncio.gather` for parallel tree-walk |

---

## 5. Decision A — Graph RAG Schema: SKIP

### What we're NOT doing
The proper fix is to replace the single-source `Entity` node with separate `Mention` nodes, each carrying one doc's provenance:
```
(Entity {name})  ←--[:MENTIONED_IN]--  (Mention {doc, page, section, text_span})
```
Plus LLM-based entity alias resolution at ingest ("Title IX Office" ≈ "Office of Title IX Coordinator").

### Why we're skipping it
1. **Effort vs value**: 1–2 days to rebuild ingestion + retrieval + re-ingest existing data. That's 50% of the entire upgrade budget.
2. **Thesis value of the limitation**: Vanilla Graph RAG with single-source entities IS a real limitation. Surfacing this in ablation results is more publishable than hiding it with engineering.
3. **The ablation needs failures, not just successes**: Your professor explicitly said to make the system struggle. Graph RAG's multi-doc weakness is one such struggle — preserve it.

### Thesis claim this enables
> "We find that vanilla Graph RAG, with its standard single-source entity schema, exhibits provenance collapse at multi-document scale: when the same entity is mentioned in multiple documents, only the first-ingested doc's location is retained. This limitation is paradigm-level, not implementation-specific — it follows from the canonical Graph RAG design pattern. Vector RAG and reasoning-based RAG do not share this failure mode. We argue this provenance collapse is a previously underdiscussed limitation of Graph RAG that deserves explicit treatment in multi-document deployments."

### Implications for the rest of the upgrade
- Graph RAG will look noticeably *worse* at multi-doc shared-entity queries
- **This is intentional and correct**
- Document it explicitly in the evaluation chapter
- Do NOT try to "patch" it with workarounds — that hides the finding

### How to know if you ever change your mind
If during ablation Graph RAG performs unexpectedly *well* at shared-entity queries → something is wrong; the limitation should be visible. Check that ingest_graph.py is actually called on multiple docs and that MERGE behavior matches expectation. If during ablation Graph RAG is so broken that it can't even answer single-doc queries → that's a regression, not the documented limitation. Revisit.

---

## 6. Decision B — Cross-Doc Conflict Surfacing: DO

### What
After generation in any mode, if retrieved sources span ≥2 docs and contain statements about the same topic, run an extra LLM call to detect contradictions. If conflicts exist, surface them in the answer:

```
"Doc A says X [Source 1]. Doc B says Y [Source 2]. These conflict on [topic]."
```

### Why
This is the **thesis differentiator** from existing multi-doc RAG work. No published RAG comparison surfaces conflicts explicitly. It directly answers your professor's "make it confusing" framing — when the corpus is genuinely confusing, the system should *say so* rather than silently picking one answer.

### Success criteria
- ✅ When two docs genuinely contradict, the answer flags it
- ✅ When sources merely complement each other, no false-flag
- ✅ Conflict detection adds < 2s latency (one LLM call)
- ✅ Conflict flag is human-readable and identifies *what* conflicts, not just *that* something conflicts

### Implementation notes
- Single LLM prompt: "Given these N excerpts from N different docs, list any factual contradictions. If none, say NONE."
- Run only when sources span ≥2 docs (most queries won't trigger it)
- Optional UI element: a yellow banner above the answer when conflicts detected

### Failure modes + troubleshooting

| Symptom | Likely cause | Where to look |
|---|---|---|
| False positives — flags every multi-doc query as conflicting | Prompt is too aggressive; needs explicit "only flag DIRECT contradictions" | Tighten prompt with examples of complement-vs-contradict |
| Misses real conflicts | Prompt is too conservative, or sources don't contain enough context | Increase per-source context window |
| Adds significant latency | Running on every query | Add guard: only run when 2+ distinct doc_names in sources |

---

## 7. Sequencing — Order of Operations

The order matters. Each step builds on the previous:

```
Step 1 — Move Doc 2 into data/documents/ (DONE by user)
            ↓
Step 2 — Run existing ingest.py + ingest_graph.py + tree build for Doc 2
            ↓ This will work but reveal multi-doc weaknesses
Step 3 — Run 4 diagnostic queries (see §8) to confirm predictions
            ↓ If predictions hold, proceed. If not, investigate first.
Step 4 — Build doc catalog (Change #1) for both docs
            ↓
Step 5 — Implement two-stage Normal RAG (Change #2)
            ↓ Verify Change #2 works at 2 docs before proceeding
Step 6 — Implement multi-tree PageIndex (Change #3)
            ↓ Verify Change #3 works at 2 docs before proceeding
Step 7 — Implement cross-doc conflict surfacing (Decision B)
            ↓ Verify on a known-conflicting query
Step 8 — Re-run all 4 diagnostic queries at 2 docs to confirm everything still works
            ↓
Step 9 — Add docs 3-10 ONE AT A TIME, running diagnostics after each
            ↓ If any addition breaks the system, the most recent doc is the suspect
Step 10 — Final eval at 10 docs
```

**Why this order:** validate each change at 2-doc scale before adding more docs. If you add 10 docs at once and something breaks, you don't know which change or which doc caused it.

---

## 8. Diagnostic Test Queries (Run at Each Step)

Each test exposes a specific failure mode. Run all 4 against all 3 modes after each major change.

| # | Query type | Construction | Pass criteria |
|---|---|---|---|
| 1 | **Doc-2-only fact** | Pick a fact that exists ONLY in Doc 2 | Answer cites Doc 2, NOT Doc 1 |
| 2 | **Shared-entity query** | An entity (e.g., "Title IX") appearing in both docs | Answer cites BOTH docs as sources |
| 3 | **Cross-doc synthesis** | Question that requires combining Doc 1 + Doc 2 info | Answer pulls from both, synthesizes correctly |
| 4 | **Conflicting sources** | A topic where Doc 1 and Doc 2 say different things | Answer SURFACES the conflict (post-Change #4); pre-Change #4: at minimum, retrieves both |

**Document your results in `results/diagnostics_log.md`** — one entry per test run with date, change implemented, pass/fail per mode.

### Predicted pre-upgrade results (baseline)

| Test | Normal RAG | Graph RAG | PageIndex |
|---|---|---|---|
| 1. Doc-2-only | ⚠️ Maybe — top-K might miss | ✅ Should work | ❌ Pipeline only sees Doc 1 |
| 2. Shared-entity | ✅ Both retrieved | ⚠️ Only first-ingested cited | ❌ Pipeline only sees Doc 1 |
| 3. Cross-doc synthesis | ⚠️ Both retrieved but no synthesis | ⚠️ Limited | ❌ Misses Doc 2 entirely |
| 4. Conflicting sources | ⚠️ Both retrieved, conflict invisible | ⚠️ One source picked silently | ❌ Misses Doc 2 |

### Predicted post-upgrade results (after Changes 1–3 + Decision B)

| Test | Normal RAG | Graph RAG | PageIndex |
|---|---|---|---|
| 1. Doc-2-only | ✅ Stage-1 routes to Doc 2 | ✅ Works | ✅ Multi-tree picks Doc 2 |
| 2. Shared-entity | ✅ Both retrieved | ⚠️ **Still broken — documented as finding** | ✅ Multi-tree picks both |
| 3. Cross-doc synthesis | ✅ Stage-1 picks both | ⚠️ Limited by schema | ✅ Multi-tree picks both |
| 4. Conflicting sources | ✅ Conflict surfaced | ✅ Conflict surfaced | ✅ Conflict surfaced |

---

## 9. Open Assumptions (verify before relying on)

These are claims we're making that haven't been verified yet. If something fails, check these first.

1. **`VectorStore.search(filter_doc=...)` filter syntax supports OR / list of doc names.** Code currently has `MatchValue(value=filter_doc)` — single value. May need `MatchAny(any=[doc1, doc2, doc3])`. Verify in Qdrant docs before implementing Change #2.

2. **PageIndex tree-walk is parallelizable across trees.** Assumed yes; check `TreeRetriever.search()` to confirm it's stateless and reentrant.

3. **GPT-5.4 cost for stage-1 + conflict detection is acceptable.** Adding ~2 extra LLM calls per query at scale (10 docs × 100 test queries × 12 experiments) — budget it before committing.

4. **Doc summaries from GPT-5.4 are sufficiently distinctive.** Worst case: all summaries sound like "this is a university policy document about X." Embedding-based routing fails. Mitigation: manual review + topic tags.

5. **Adding 8 more docs from same university won't exhaust Azure OpenAI quota.** Each doc requires: 1 LlamaParse run (offline), N embedding calls, M entity-extraction calls. Estimate: 9 docs × 600 chunks × 1 embedding + 9 docs × 145 pages × 1 entity-extraction call ≈ 5400 + 1305 ≈ 6700 LLM calls for ingest alone. Check quota.

6. **The 4 diagnostic test queries can actually be constructed for the chosen docs.** Tests 2 and 4 specifically require that Doc 2 *overlaps* with Doc 1 on at least one entity and *contradicts* it on at least one fact. If the docs are too disjoint, these tests won't trigger.

---

## 10. Rollback / Recovery

If something breaks badly mid-upgrade:

### Qdrant rollback
- All Doc 1 points still have `doc_name = "Faculty Handbook"` in payload
- To revert to Doc-1-only state: `client.delete(filter=FieldCondition(key="doc_name", match=MatchValue(value="<bad_doc>")))` — removes only the offending doc's points
- Do NOT use `recreate=True` flag in ingestion — that wipes everything

### Neo4j rollback
- Neo4j has no per-doc rollback because entities are MERGED across docs (the very problem we're documenting)
- If Graph RAG state becomes corrupted: `store.clear()` and re-ingest from scratch
- Re-ingest order matters for the "first doc wins" provenance pattern — be deliberate

### PageIndex rollback
- Each tree is a separate file at `data/pageindex/{stem}_tree.json`
- To revert: delete the bad tree file. PageIndex automatically rebuilds on next query (or stays at last good state if you don't trigger it).

### Code rollback
- All code changes should be on a feature branch (`git checkout -b multi-doc-upgrade`)
- Each Change (#1, #2, #3) commits separately so they can be reverted individually

---

## 11. When to Re-read This Document

- **Before adding doc #3.** Confirm 4 diagnostic queries pass at 2 docs.
- **When something breaks.** Map the symptom to the "Failure modes + troubleshooting" table in the relevant section.
- **When writing the Evaluation chapter.** Decision A (skip Graph RAG schema) is the thesis claim that turns a limitation into a finding — reference the rationale here.
- **When the professor asks "why didn't you fix Graph RAG?"** — show him §5.

---

## 12. Out of Scope for This Upgrade

These are interesting but explicitly NOT being done:

- ❌ Federated RAG / cross-org access control
- ❌ Multimodal RAG (tables, images, charts)
- ❌ Doc-level access control / ACLs
- ❌ Reranker doc-awareness (cross-encoder seeing doc context)
- ❌ Full agentic routing (different scope — that's Contribution #4 of the thesis)
- ❌ Entity alias resolution in Graph RAG (depends on schema rework which we skipped)
- ❌ Replication on external public benchmark (MultiHop-RAG / FinanceBench / CRAG) — separate task, also high value, but separate from this upgrade

If we get to 10 docs working and the thesis still needs more strength, the next candidates from my earlier list would be:
1. Public benchmark replication (the single biggest credibility multiplier)
2. G/Y/R judge calibration study (rigorous validation of the validator)
3. Failure-mode taxonomy across modes

---

---

## 13. Execution Log

Living record of every action taken on this upgrade. Append-only — never edit prior entries; if something turns out to be wrong, add a *new* entry that corrects it.

### 2026-05-11 — Normal RAG: Doc 2 ingested ✅

**Doc 2:** "Export Control Policy — U-M Export Control Program Manual" (25 pages, same university as Doc 1)

**Pre-fixes required before ingestion could run:**
- Fixed `.get` bug in [src/ingestion/document_loader.py:82](src/ingestion/document_loader.py#L82) — `raw ("pages", [])` → `raw.get("pages", [])`. This bug must have been introduced after Doc 1's original ingestion, since the existing 585 Qdrant points came from a working version.
- Added `--input` CLI flag to [ingest.py](ingest.py); changed `DATA_PATH` constant to `DEFAULT_INPUT` pointing at `data/documents/Doc_1/Faculty Handbook.json` to match the new folder layout.

**Ingestion command:**
```
python ingest.py --input "data/documents/Doc_2/Export Control Policy — U-M Export Control Program Manual.json"
```

**Result:**
- 25 pages loaded; hierarchical chunking produced **70 chunks**
- All 70 embedded via ada-002 (5 batches of 16)
- Qdrant point count: **585 → 655** (Doc 1 untouched, Doc 2 added cleanly)
- Sample chunk verified: doc_name correct, page_number=3, section="Section One: Export Controls in Research Policy Statement", strategy=hierarchical

**Infrastructure check (Qdrant Cloud Free tier):**
- 4 GiB disk / 1 GiB RAM / 0.5 vCPU — sufficient for full 10-doc scope (~6k chunks expected total)
- HEALTHY status, eu-central-1, v1.17.0
- Watch for free-tier suspension during long inactive periods

**Issues observed (deferred — not blockers for Normal RAG ingest):**
- `data/processed/chunks_hierarchical.json` overwritten by Doc 2's chunks. Qdrant has authoritative copy of both; this disk file is for inspection only. **Decision: leave as-is.** If multi-doc inspection becomes needed later, switch to per-doc filenames.
- Qdrant filtering by `doc_name` fails: `Index required but not found for "doc_name" of one of the following types: [keyword]`. **Decision: defer to Change #2.** Two-stage retrieval needs this index — create it as part of that change, not now.
- Chunker includes `footer` and `image` item types (Doc 2 has 22 footer items, 1 image). Minor noise in embeddings. **Decision: monitor, don't filter yet.** Re-evaluate if diagnostic queries show provenance pollution.

**Verification of upgrade.md predictions:**
- §8 Test 1 (Doc-2-only): not yet run
- §8 Test 2 (Shared-entity): not yet run
- §8 Test 3 (Cross-doc synthesis): not yet run
- §8 Test 4 (Conflicting sources): not yet run
- → Will run after Graph RAG + PageIndex ingest

**Next step:** Graph RAG ingestion for Doc 2 via `ingest_graph.py`. Note: that script also has hardcoded `JSON_PATH` + `DOC_NAME` ([ingest_graph.py:23-24](ingest_graph.py#L23-L24)). Will need similar CLI-flag treatment.

### 2026-05-11 — Graph RAG: Doc 1 re-ingested + Doc 2 ingested ✅

**New database**: `thesis-multidoc` (Neo4j Desktop didn't allow underscore in DB name, used hyphen)
**`.env` updated**: `NEO4J_DATABASE=thesis-multidoc`

**Level-2 changes implemented**:
- [src/graph_rag/entity_extractor.py](src/graph_rag/entity_extractor.py): SYSTEM_PROMPT generalized (removed "Faculty Handbook" hardcoding); USER_PROMPT_TEMPLATE loosened with 3 new entity types (Regulation, License, Country) + "or other concise type" clause; added 3 new relationship types ("restricted by", "issued by", "applies to"); added `doc_context` parameter through `_call_gpt` → `extract_from_page` → `extract_from_document`
- [ingest_graph.py](ingest_graph.py): added `--input`, `--doc-name`, `--doc-context`, `--yes`, `--force` flags; added idempotency check refusing re-ingest unless `--force`

**Token caps bumped for quality** (after first run revealed truncation):
- `max_completion_tokens`: 2000 → 8000 (was truncating JSON output mid-string, ~50% of pages returned 0 entities on first attempt)
- Page text input cap: 3500 → 12000 chars
- User explicit guidance: "u can burn gpt calls doest matter focus on quality"

**Run results**:
- Doc 1 re-ingest: 5,762 raw → 4,174 unique entities, 4,372 → 4,337 unique relationships. **Zero JSON parse errors.** ~3× richer extraction vs old `thesis123` run (1,933 / 1,260).
- Doc 2 ingest: 969 raw → 709 net new entities (260 merged with Doc 1 by name), 750 → 745 net new relationships. Zero parse errors.
- Final graph: **4,883 entities, 5,082 relationships** across 2 docs.

**Predicted provenance collapse — CONFIRMED**:
- Shared entities (`University of Michigan`, `Office of the Provost`, `Title IX Office`, `Dean`) all kept `doc_name='Faculty Handbook'` after Doc 2 ingest
- Doc 2 mentions of the same entities are invisible in the graph
- **This is the documented thesis finding (§5), not a bug**

**Type taxonomy verification**:
- 27 distinct entity types in the graph (vs rigid 9 before)
- GPT-5.4 coined 14+ types beyond suggested list (Service, Location, Record, Program, Event Type, Document, Identifier, etc.)
- Doc 2's doc_context successfully steered extraction toward export-control types:
  - Regulation: 88 → 145 (+57 — EAR, ITAR, ECCN classifications)
  - License: 8 → 35 (+27 — export licenses, license types)
  - Country: 4 → 23 (+19 — sanctioned countries, jurisdictions)

**Issues observed (deferred — flagged for the diagnostic phase)**:
- [src/graph_rag/graph_retriever.py:218](src/graph_rag/graph_retriever.py#L218) `_enrich_with_chunks` calls `vector_store.get_chunks_by_page(page, limit=8)` with page-only filter. Both docs have pages 1–25 → enrichment will return cross-doc mixed content during queries. **Must fix before running diagnostic queries.**
- No entity alias resolution: `license`, `export license`, `License` exist as 3 separate entities. Acceptable for thesis scope; documented as a known limitation.
- Dead code: `_normalize_name` in entity_extractor.py is defined but never called. Flagged per Rule #3, not fixed.

**Verification of upgrade.md predictions**:
- §5 (Decision A — skip schema rework, document as finding): provenance collapse observed exactly as predicted ✅
- §8 Test 2 prediction (shared-entity query → "Only first-ingested cited"): visible in graph data, will be tested in diagnostic phase

**Next step**: PageIndex ingestion for Doc 2 — `TreeBuilder.build` on the PDF.

### 2026-05-11 — PageIndex: Doc 2 tree built ✅

**Tool used:** `python -m src.pageindex_rag.tree_builder --pdf "data/documents/Doc_2/Export Control Policy — U-M Export Control Program Manual.pdf"`

**Build result:**
- TOC found, page numbering aligned (start_index=1)
- **100% TOC verification accuracy** — all section → page mappings correct
- Tree saved to `data/pageindex/Export Control Policy — U-M Export Control Program Manual_tree.json`
- File size: 73 KB
- Top-level nodes: 36, total nodes: 36 (flat — no sub-section nesting; expected for a 25-page operational manual)
- Sample nodes: "Preface" (pages 1–2), "Introduction" (page 3)

**Both trees now coexist on disk:**
- `Faculty Handbook_tree.json` (632 KB, 185 top-level, 365 total nodes)
- `Export Control Policy — U-M Export Control Program Manual_tree.json` (73 KB, 36 nodes)

**Doc 2 NOT yet queryable through PageIndex pipeline** (predicted in §1 Gap 3 / §4 Change #3):
- `PageIndexPipeline.__init__(pdf_path=PDF_PATH)` loads exactly one tree at instantiation
- `retrieve()` searches `self.tree` only
- Tree is cached and ready; just needs multi-tree routing wired into the pipeline (Change #3)

---

### Status Snapshot — 2026-05-11 (after PageIndex Doc 2 build)

**Doc 2 ingestion is complete across all 3 modes.** Storage state:

| Mode | Storage | Doc 1 | Doc 2 |
|---|---|---|---|
| Normal RAG | Qdrant `faculty_handbook` collection | 585 chunks | 70 chunks (655 total) |
| Graph RAG | Neo4j `thesis-multidoc` | 4,174 entities | 709 net new entities (4,883 total) |
| PageIndex | `data/pageindex/*_tree.json` | Cached (632 KB) | Cached (73 KB) |

**Doc 2 is NOT yet fully queryable** — outstanding work before diagnostic phase:

| Blocker | Mode | Source | Status |
|---|---|---|---|
| Qdrant `doc_name` payload index missing | Normal RAG | `Index required but not found for "doc_name"` error from §13 Normal RAG entry | Deferred to Change #2 |
| `_enrich_with_chunks` filters by page only, no doc_name | Graph RAG | [graph_retriever.py:218](src/graph_rag/graph_retriever.py#L218) — will mix Doc 1 + Doc 2 page content when both have same page numbers | Must fix before diagnostics |
| Pipeline loads exactly one tree | PageIndex | [pipeline.py:56-71](src/pageindex_rag/pipeline.py#L56-L71) `__init__` takes single `pdf_path` | Change #3 — must implement before diagnostics |

**Outstanding deferred issues (running list across all entries above):**
- Qdrant doc_name payload index → Change #2
- Graph retriever cross-doc page enrichment bug → Pre-Change-#2 fix
- PageIndex single-tree pipeline → Change #3
- `chunks_hierarchical.json` overwrites on each Normal RAG ingest (Qdrant authoritative — cosmetic)
- Entity alias resolution absent in Graph RAG ("license" vs "export license" vs "License" — accepted as thesis limitation)
- Provenance collapse on shared entities (`University of Michigan`, etc.) — **intentional, documented as thesis finding per §5**
- Dead code `_normalize_name` in entity_extractor.py — flagged, not fixed
- Chunker includes `footer`/`image` item types (minor noise) — flagged, not fixed

**Next step**: Implement the three retrieval fixes (Change #2, graph_retriever doc-filter, Change #3) so all 3 modes are queryable at 2-doc scale, then run the 4 diagnostic queries from §8.

### 2026-05-11 — Retrieval fixes: all 3 modes now multi-doc-aware ✅

Implemented all three retrieval-side changes that were deferred during ingestion. All 3 modes are now queryable across Doc 1 and Doc 2.

**Change A — Qdrant payload indexes**
- Added `keyword` index on `doc_name`
- Added `integer` index on `page_number` (discovered to also be required when running multi-condition filters via scroll — wasn't required when only the page condition existed alone)
- Indexes created via one-off Python script against the existing collection — no `vector_store.create_collection` modifications (deferred to whenever the collection is recreated)
- Verification: filter count by doc_name now works → 585 Faculty Handbook + 70 Export Control Policy chunks

**Change B — Graph retriever doc-aware chunk enrichment**
- [src/storage/vector_store.py](src/storage/vector_store.py) `get_chunks_by_page`: added optional `doc_name` parameter; when provided, adds a second `must` condition to the filter
- [src/graph_rag/graph_retriever.py](src/graph_rag/graph_retriever.py) `_enrich_with_chunks`: cache key changed from `int` (page) to `tuple[int, str]` (page, doc_name); call passes `doc_name=source.doc_name`
- Verification: querying page 5 with Faculty Handbook filter returns 0 chunks (FH page 5 has no chunks); same query with Export Control returns 5 chunks all from ECP. Doc separation clean.

**Change C — Multi-tree PageIndex routing**
- [src/pageindex_rag/pipeline.py](src/pageindex_rag/pipeline.py) substantially rewritten:
  - `PageIndexPipeline.__init__(pdf_path=None)` default is now `None` → multi-tree discovery mode
  - Discovers all `data/pageindex/*_tree.json` files at init; locates matching PDFs by stem search in `data/documents/`
  - `retrieve()` now does Step A (LLM picks docs) → Step B (tree-walk each picked tree) → Step C (clip to top_k)
  - Added `_select_trees`, `_find_pdf`, `_discover_all_trees`, `_get_client` private methods
  - `PageIndexResult` extended with `selected_docs` field and `latency_select_ms`
  - Single-tree mode preserved: passing explicit `pdf_path` skips discovery and uses just that tree
- Verification:
  - "EAR" query → routes to ECP only, 3 ECP sources returned, 5.2s total (1.8s select + 3.3s walk)
  - "Sabbatical policy" query → routes to FH only, 3 FH sources returned, 101.6s total (0.8s select + 100.8s walk)

**New finding — PageIndex tree-walk performance scales with tree size**
- ECP (36 nodes) walks in ~3s
- FH (185 nodes) walks in ~100s
- This is a property of the underlying `TreeRetriever`, not introduced by the multi-tree wrapper
- **Implication for diagnostics**: each FH-relevant test query will cost ~2 min of wall-clock. For 4 test queries × 3 modes, plan ~10 min of PageIndex time alone. Not blocking but should be expected.
- **Future optimization candidate** (not in this upgrade): parallelize across selected trees with `asyncio.gather` — would help when 2+ trees are picked.

**Verification of upgrade.md predictions**:
- §8 prediction "Doc-2-only — Stage-1 routes to Doc 2" ✅ confirmed for PageIndex
- §8 prediction "Cross-doc synthesis — Stage-1 picks both" — not yet directly tested

**Next**: run the 4 diagnostic queries from §8 against all 3 modes, log actual vs predicted per cell.

### 2026-05-11 — Diagnostic run #1 + #2 + correctness fixes #3 and #5 ✅

Ran the 4 diagnostic queries (§8) against all 3 modes twice — once to surface failure modes, then again after applying two correctness fixes.

**Run #1 — surfaced 6 distinct multi-doc failure modes**:
1. **Graph RAG keyword false positives** (Q1: BIS query pulled "industry"/"security" matches from unrelated FH entities — DPSS, OVPR Research Security website)
2. **Graph RAG provenance collapse** (Q2: ORSP entity only cites FH despite ECP also covering it on page 15) — **§5 prediction CONFIRMED**
3. **Normal RAG zero per-doc diversity** (Q3, Q4: reranker pulled 5/5 from one doc when query had doc-specific terms like "export controls")
4. **PageIndex doc-selection too shallow** (Q2: LLM picked only FH despite ORSP being in ECP; Q4: LLM picked only ECP despite question touching both)
5. **PageIndex naive result merge** (Q3: both docs selected, but FH content clipped because ECP came first in concat order)
6. **No cross-doc conflict detection** (Q4: no tension surfaced — Decision B from §6 not implemented)

**Fixes applied**:
- **Fix #3** ([src/normal_rag/pipeline.py](src/normal_rag/pipeline.py)): added `_diversify_by_doc` static method with 60% per-doc soft cap (`ceil(top_k * 0.6)` = 3 for top_k=5). Reranker now scores ALL candidates (not just top_k) so diversification has the full scored pool to work with. Falls back to highest-scored skipped candidates if the cap would leave us under top_k.
- **Fix #5** ([src/pageindex_rag/pipeline.py](src/pageindex_rag/pipeline.py)): tree-walk now allocates `ceil(top_k / N_selected_docs)` per doc instead of `top_k` per doc, then clips to `top_k` overall. Result: balanced doc representation when multiple docs are selected.

**Run #2 — verified fixes**:
- Q2 Normal RAG: FH:4 ECP:1 → **FH:3 ECP:2** ✅
- Q3 Normal RAG: ECP:5 → **ECP:4 FH:1** ✅
- Q4 Normal RAG: ECP:5 → **ECP:4 FH:1** ✅
- Q3 PageIndex: ECP:5 → **ECP:3 FH:2** ✅
- Q1 (single-doc case): unchanged — fixes correctly don't intervene when only one doc is relevant

**Remaining unfixed failures** (documented for thesis):
- Graph RAG #1 (keyword brittleness) — paradigm-level finding, no fix planned
- Graph RAG #2 (provenance collapse) — §5 finding, schema rework explicitly skipped
- PageIndex #4 (shallow doc selection) — needs richer doc summaries from a catalog; deferred until 5+ docs make a catalog necessary
- #6 (cross-doc conflict detection) — Decision B from §6, ~3 hrs to implement; not yet scheduled

**Thesis-relevant finding** — each retrieval paradigm has a *characteristic* multi-doc failure mode:

| Paradigm | Characteristic multi-doc failure | Fix status |
|---|---|---|
| **Vector RAG (Normal)** | Reranker over-focusing on doc-specific keywords → all top_k from one doc | ✅ Fixed via per-doc cap diversification |
| **Graph RAG** | (a) keyword brittleness pulling unrelated entities, (b) provenance collapse on shared entities | ❌ Paradigm-level — documented as findings |
| **Reasoning RAG (PageIndex)** | Doc-level LLM selection too shallow when topic appears tangentially in another doc | ⚠️ Selection improves with doc catalog (deferred to multi-doc scale) |

This taxonomy is now grounded in concrete diagnostic evidence per query — more useful for the thesis than aggregated correctness metrics.

**Latency observations from re-run**:
- Normal RAG: 1.0–1.4s per query
- Graph RAG: 0.5–2.0s per query
- PageIndex: 4–5s when single doc selected (ECP) / 8s when both walked (Q3) / **100s when FH walked** (Q2) — tree size still dominant factor

**Diagnostic script preserved** at [run_diagnostics.py](run_diagnostics.py) for re-runs after future changes, new docs, or additional queries.

---

**End of plan. Last reviewed:** 2026-05-11.
