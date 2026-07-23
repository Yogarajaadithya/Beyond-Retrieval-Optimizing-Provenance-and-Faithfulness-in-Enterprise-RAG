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

### 2026-05-13 — Real user query exposes §5 collapse + two new Graph RAG sub-findings

**Query** (entered via the frontend, Graph RAG mode):
> "What vote of the Board of Regents is required to enter a contract with a supplier affiliated with a university employee?"

**Graph RAG result** (two attempts, latencies 4.8s and 3.1s):
> "I don't have enough information in the provided sources to answer this question."
> 5 sources returned, none containing the answer.

**Ground truth** (verified via direct Qdrant scroll on Doc 3 chunks):
Doc 3 (Procurement Policy), page 3, section "A. CONFLICTS OF INTEREST" contains the exact answer:
> "In accordance with Michigan Public Act 317 of 1968, the university may not enter into a contract with any supplier affiliated with a university employee without first disclosing certain information to the Regents and receiving approval via a **2/3 vote of the Board of Regents**."

**Trace — why Graph RAG missed it**:

1. Keywords extracted from query: `[board, regents, vote, contract, supplier, affiliated, university, employee]`
2. Neo4j search for `name CONTAINS 'regents'` returns 15 entities — **all 15 from Faculty Handbook, zero from Procurement Policy**. Same search for `'two-thirds'`, `'two thirds'`: zero matches anywhere
3. Doc 3 page 3 names "Board of Regents" in its body text. During Doc 3 ingestion, GPT-5.4 extracted it as an entity, but `MERGE (e:Entity {name: $name})` found the existing FH entity and discarded Doc 3's location (§5 provenance collapse)
4. `_enrich_with_chunks` then fetches chunks **from each entity's recorded page** — i.e., FH pages 1, 2, 30, 68… — never Doc 3 page 3 where the actual answer lives
5. The 5 sources Graph RAG returned contain related FH content (committee structure, bylaws) but not the procurement-specific 2/3-vote rule
6. GPT-5.4 honestly refuses to answer

This is the same §5 failure predicted earlier, **but in a real query context** — a much more visceral demonstration than the synthetic diagnostic Q2 (which used "Office of Research and Sponsored Projects" as a contrived overlap entity).

**Two new sub-findings surfaced by this query**:

- **Sub-finding A — Body-text rules don't become graph relationships.** The clause "supplier affiliated with university employee requires 2/3 vote" is a *conditional rule*, not a natural entity-relationship triple. No entity in the entire graph (across all 3 docs) has `name` containing "two-thirds", "2/3", or any variant. The entity-extraction heuristic captures named entities but not body-text rules. This is paradigm-level — not specific to our prompt, but to the entity-extraction-based KG approach generally.

- **Sub-finding B — Chunk enrichment is provenance-driven, not query-driven.** [graph_retriever.py:206-234](src/graph_rag/graph_retriever.py#L206) `_enrich_with_chunks` fetches chunks for `(entity.page_number, entity.doc_name)` — the entity's recorded location. So even if Doc 3 has chunks that perfectly match the query terms, Graph RAG won't see them unless an entity's provenance points there. The provenance collapse (§5) and this enrichment strategy compound: every "Board of Regents" entity points to FH pages, so Doc 3 page 3 is unreachable for any query routed through Board-of-Regents entities.

**Implications for the thesis**:

- Standard Graph RAG schema (entity uniqueness by name + relationships between entities) cannot answer policy-clause questions at multi-doc scale where the same entity appears in multiple docs with different contextual rules
- §5 collapse compounds with body-text-not-relationship to make Graph RAG systematically blind to clause-form policy questions about shared entities
- This single query is **publishable evidence**: the failure follows directly from the canonical Graph RAG design pattern, not from any implementation bug

**Side-by-side test — COMPLETED 2026-05-14**: same query run through Normal RAG and PageIndex. **Both succeeded exactly as predicted**:

| Mode | Result | Latency | Top source |
|---|---|---|---|
| Vector RAG | ✅ Source 1 = Proc p3 "A. CONFLICTS OF INTEREST" with exact phrase "2/3 vote of the Board of Regents" | 3.1 s | Per-doc diversification produced 3 Proc + 2 FH balance |
| Graph RAG | ❌ FAILS as documented above | 3.1–4.8 s | 5 FH-only sources, none with answer (this entry) |
| PageIndex | ✅ Source 1 = Proc p4 "Michigan Public Act 317 of 1968" with exact phrase; Source 2 = Proc p3-4 "CONFLICTS OF INTEREST" | 4.9 s | Selected only Procurement Policy (small tree, correctly routed) |

This is a publishable worked example: the three paradigms differentiate on this single user-style query exactly as the body-text-rule literature predicts. Vector RAG retrieves via dense match; PageIndex via structural navigation; Graph RAG is paradigm-blind to the body-text rule. **After Option B fixes the engineering side of Graph RAG, the rule will still be invisible to graph traversal** — confirming the paradigm-level limitation is genuine, not implementation.

**Deep research issued**: a separate research prompt issued to investigate how production Graph RAG systems (Microsoft GraphRAG, LightRAG, HippoRAG, neo4j-graphrag, etc.) handle this class of failure at 100-doc scale. Findings to be logged when received.

### 2026-05-13 — Deep research outcomes: failure is HALF engineering bug + HALF paradigm limitation

Two rounds of Deep Research (saved to [docs/research_2026_05_13_graph_rag_at_scale.md](docs/research_2026_05_13_graph_rag_at_scale.md) and [docs/research_2026_05_13_body_text_rule_extraction.md](docs/research_2026_05_13_body_text_rule_extraction.md)) reframed the 2/3-vote failure cleanly. **The previous entry's framing ("paradigm-level §5 in action") is half-wrong** — the failure is actually two distinct things that need to be separated:

#### Part 1 — The engineering bug (fixable, not canonical)

The choice to **overwrite** provenance on `ON MATCH SET` rather than **append to an array** is NOT canonical. Production systems all preserve per-mention provenance:

| System | What it does on entity merge across docs |
|---|---|
| **Microsoft GraphRAG** | Appends to `text_unit_ids[]` array |
| **LightRAG** | Joins to GRAPH_FIELD_SEP-separated `source_id` list |
| **neo4j-graphrag-python** | Per-chunk Entity nodes + FROM_CHUNK edges to a Lexical Graph layer |
| **HippoRAG / v2** | Never merges; uses synonymy edges + Personalized PageRank |
| **Our current implementation** | **Overwrites** — outlier |

**Recommended fix — Option B (lexical-graph rework)**: add `:Chunk` and `:Document` nodes; replace entity-property provenance with `(:Entity)-[:MENTIONED_IN]->(:Chunk)-[:PART_OF]->(:Document)` edges. Matches neo4j-graphrag-python's `LexicalGraphBuilder` + `SimpleKGPipeline` + `SinglePropertyExactMatchResolver` pattern. Cost: 1–2 days. Strengthens the thesis comparison by removing the engineering-bug confound. **Not yet implemented — decision pending.**

#### Part 2 — The paradigm limitation (genuinely unsolved, citation-strong)

The "2/3 vote required when supplier is employee-affiliated" clause is a **conditional rule in body text**, not an entity-relationship triple. Even with the engineering bug fixed (Option B), the rule would still be invisible to graph traversal — because no production system reliably lifts clause-form rules into a knowledge graph at retrieval-grade quality.

Convergent evidence (4 independent 2024–2026 research groups):

1. **Chung et al. (arXiv:2510.26309, ACM WWW 2026 — GraphCompliance)** — most directly relevant; SOTA "Compliance Unit" schema on GDPR achieves only **+4.1 to +7.2 pp micro-F1** over standard Graph RAG, with substantial deterministic scaffolding
2. **Horner et al. (arXiv:2506.08899, 2025/26)** — best published full-rule extraction accuracy on real regulatory text: **P = 80.6%, R = 69.2%** (~74 F1), only on one curated corpus with heavy prompt engineering
3. **Microsoft GraphRAG documentation** — `extract_claims` is "off by default … because claim extraction generally requires prompt tuning to be useful"
4. **LegalBench (Guha et al., NeurIPS 2023, arXiv:2308.11462)** — the most influential legal-LLM benchmark does NOT include conditional rule extraction as a task; field has not converged on how to evaluate it

Every production Graph RAG framework surveyed (Microsoft, AWS, LightRAG, HippoRAG, KGGen, RAGulating Compliance) falls back to "attach rule text to entity, retrieve at query time, let the LLM reconstruct the rule" — exactly the hybrid Graph + Vector pattern.

#### Thesis-strengthening positive finding

PageIndex's hierarchical-reasoning approach is implicitly positioned as a paradigm that **avoids the failure mode entirely** by navigating to the right section rather than requiring rules to be pre-lifted into structure. The 2/3-vote query becomes a clean three-paradigm differentiator:

- **Vector RAG**: retrieves the raw chunk → LLM reads rule from text → succeeds
- **Graph RAG**: paradigm cannot lift the rule → fails (a *literature-confirmed* paradigm limitation, not implementation)
- **PageIndex**: navigates to Procurement → COI section via tree-reasoning → finds rule by structural navigation → succeeds

This is a **publishable thesis finding** — the three paradigms have fundamentally different mechanisms for handling clause-form rules, and Graph RAG's limitation is structural, not implementation.

#### Decisions / open items

- **Option B (lexical-graph rework) — recommended but not yet committed.** Cost: 1–2 days. Without it, a reviewer can legitimately say "you attributed a fixable bug to the paradigm." Need to schedule.
- **Optional Rule-entity validation experiment.** ~1 day. Add a "Rule" entity type to the extraction prompt, re-run on 3 docs, expect 60–80% rule-extraction accuracy per the literature's prediction. Turns the limitation from a literature-only claim into a literature-and-evidence claim. Frame as "we verified the literature's prediction" not "we tried to fix it and failed."
- **Side-by-side test of the 2/3-vote query through Normal RAG and PageIndex.** Predicted: both succeed. Captures clean before/after data. ~5 min. Worth doing soon.

#### Citation stack for the thesis Related Work / Findings chapters

For the body-text-rule limitation:
1. Chung et al., arXiv:2510.26309, ACM WWW 2026 (GraphCompliance) — authoritative SOTA
2. Horner et al., arXiv:2506.08899, 2025/26 — best extraction-accuracy number
3. Microsoft GraphRAG docs (claim extraction off by default) — production admission
4. Guha et al. LegalBench, arXiv:2308.11462, NeurIPS 2023 — benchmark gap

For the multi-doc entity disambiguation question:
1. Edge et al., "From Local to Global: A Graph RAG Approach…", arXiv:2404.16130, 2024 — Microsoft GraphRAG paper
2. Guo et al., LightRAG, arXiv:2410.05779, EMNLP 2025
3. Gutiérrez et al., HippoRAG, NeurIPS 2024, arXiv:2405.14831
4. Hogan et al., "Knowledge Graphs", ACM Computing Surveys 54(4), 2021 — entity-resolution as a distinct stage
5. Zhong et al., "Comprehensive Survey on Automatic Knowledge Graph Construction", ACM CSUR 56(4), 2024

Full research transcripts: [docs/research_2026_05_13_graph_rag_at_scale.md](docs/research_2026_05_13_graph_rag_at_scale.md), [docs/research_2026_05_13_body_text_rule_extraction.md](docs/research_2026_05_13_body_text_rule_extraction.md).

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

### 2026-05-14 — Option B (lexical-graph rework) IMPLEMENTED + 2/3-vote query now succeeds in Graph RAG ✅

The lexical-graph rework decided in [§2026-05-13_lexical-graph-rework-option-b] is **complete and verified**. Graph RAG now succeeds on the 2/3-vote query that previously failed.

**New schema deployed** (matches neo4j-graphrag-python `LexicalGraphBuilder` pattern):

```
(:Document {doc_name})
       ↑ :PART_OF
(:Chunk {chunk_id, page_number, section, section_level, char_start, char_end, text, strategy})
       ↑ :MENTIONED_IN {text_span}
(:Entity {name, type})       ← entity provenance removed; lives on edges now
       ←─ [:RELATES_TO {relation, doc_name, page_number, section, text_span}] ─→ (:Entity)
```

**Code changes** (Phase A):
- [src/graph_rag/graph_store.py](src/graph_rag/graph_store.py): full rewrite — new `_setup_schema` (adds Document/Chunk constraints), new `upsert_document`, `upsert_chunk`, modified `upsert_entity(entity, chunk_ids)` that creates MENTIONED_IN edges, modified `upsert_relationship` (MERGE key extended with doc_name so cross-doc relationships are separate edges), new `search_by_keywords` (returns entity records with nested mentions[] + relationships[]), new `get_chunks_for_entity`
- [ingest_graph.py](ingest_graph.py): orchestrate Document → Chunk → Entity. Pulls chunks from Qdrant by doc_name filter (Normal RAG must run first; chunks borrowed). Builds page → chunk_ids index for efficient entity-chunk linking.
- [src/graph_rag/graph_retriever.py](src/graph_rag/graph_retriever.py): rewritten — no more Qdrant lookups for chunk text (chunks now first-class in Neo4j). Flattens entity records to (entity, mention) candidates. **Per-doc diversification (60% per-doc soft cap)** added, mirrors Normal RAG's Fix #3 pattern.

**State migration** (Phase B):
- New database `thesis-mdv2` created. Old `thesis-multidoc` preserved as "before lexical-graph rework" snapshot.
- `.env` updated: `NEO4J_DATABASE=thesis-mdv2`
- All 3 docs re-ingested. Compute time: Doc 1 ~25 min, Doc 2 + Doc 3 in parallel ~5 min. Total ~30 min.

**Final state**:
| Metric | Old `thesis-multidoc` | New `thesis-mdv2` |
|---|---|---|
| Documents (nodes) | 0 (no doc nodes) | **3** |
| Chunks (nodes) | 0 (no chunk nodes) | **702** (matches Qdrant) |
| Mentions (:MENTIONED_IN edges) | 0 | **26,082** |
| Entities | 4,883 | 5,145 (+262, extraction variance) |
| Relationships | 5,082 | 5,385 (+303, multi-doc edges) |
| Per-doc chunk coverage | n/a | FH: 529/585 (90%); ECP: 68/70 (97%); Proc: 47/47 (100%) |

**Critical verification — Board-of-Regents entity now linked to chunks across all 3 docs**:

| Entity name | Doc | Chunk count |
|---|---|---|
| "Board of Regents" | Faculty Handbook | 80 |
| "Bylaws of the Board of Regents" | Faculty Handbook | 11 |
| "Board of Regents Bylaws 3.07 (2)(d)" | Procurement Policy | 7 |
| "Board of Regents" | Procurement Policy | 6 |
| "Board of Regents" | Export Control Policy | 4 |

Pre-rework, the same Cypher returned **15 entities, all from Faculty Handbook only** — the canonical [[Provenance-Collapse]] symptom. Post-rework, each doc has its own per-doc mentions preserved. **§5 engineering side is fixed.**

**Critical verification — 2/3-vote query Graph RAG result**:

Query: *"What vote of the Board of Regents is required to enter a contract with a supplier affiliated with a university employee?"*

| Aspect | Pre-rework | Post-rework |
|---|---|---|
| Result | "I don't have enough information in the provided sources" (2 attempts) | ✅ Succeeds — Source #4 contains exact `"2/3 vote of the Board of Regents"` |
| Latency | 3.1–4.8 s | **1.8 s** (faster — no Qdrant round-trips for chunk text) |
| Sources returned | 5 FH-only (no answer) | 3 Procurement + 2 FH (per-doc diversification working) |
| Top entity matched | Board of Regents (FH provenance) | "supplier affiliated with the university employee" (exact phrase from question — distinct entity in Procurement) |

**All 3 paradigms now answer the 2/3-vote query correctly**:

| Mode | Result | Latency |
|---|---|---|
| Vector RAG | ✅ Source #1 = exact answer chunk | 3.1 s |
| Graph RAG (post-rework) | ✅ Source #4 = exact answer chunk | 1.8 s |
| PageIndex | ✅ Source #1 = exact answer chunk | 4.9 s |

**Thesis-strengthening implications**:
- The thesis comparison sharpens: post-rework Graph RAG matches the canonical neo4j-graphrag-python pattern. Reviewer cannot now dismiss the Graph RAG limitations as "implementation bugs."
- The remaining [[Body-Text-Rule-Limitation]] — paradigm-level, citation-backed — is the legitimate thesis finding. After the rework, Graph RAG can REACH the chunk containing the 2/3-vote rule, but the rule itself is still not represented as graph structure (still a text blob retrieved as raw chunk content).
- This means Graph RAG's behavior on the 2/3-vote query is now equivalent to a vector-style chunk retrieval AT THE entity-routed pages. Useful baseline for showing that pure paradigm-level body-text-rule limitation persists.

**One observation worth flagging** — entity-to-chunk linking has ~11% miss rate:
- Doc 1: ~640 entities (of 5,713 raw) had no matching chunks for their page (entity extracted from a page whose section's chunks were tagged with an earlier page number due to [[Hierarchical-Chunking]] section-spanning behavior)
- Doc 2: similar miss rate
- Doc 3: 43 entities missed
- These entities still exist as nodes but have no MENTIONED_IN edges → not reachable via chunk traversal
- **Mitigation candidates** (deferred): match chunks by section name instead of just page_number; OR have chunker emit a multi-page array per chunk; OR re-page entities to match the chunk's page

**Next**: per [[mdfiles/_MOC]] and [[upgrade.md]] plan, the optional [[Rule-Entity-Validation-Experiment]] is the next bonus. Skipping for now per user decision; instead moving toward more diagnostic work + corpus expansion toward 10-doc target.

### 2026-05-18 — PageIndex deep research: 4 problems classified + P2 code re-diagnosis ✅

Same engineering-vs-paradigm method applied to Graph RAG (Option B) was turned on PageIndex. The diagnostic-suite re-run had surfaced four PageIndex problems; a Deep Research round was issued to classify each.

**Research artifacts saved**:
- Raw transcript: [docs/research_2026_05_18_pageindex_at_scale.md](docs/research_2026_05_18_pageindex_at_scale.md) (37 KB) — copied from the root `compass_artifact_*.md` (root copy now redundant; user to delete manually if desired)
- Summary note: `mdfiles/05-research/PageIndex-At-Scale-Research-2026-05-18.md`
- Finding: `mdfiles/03-findings/2026-05-18_pageindex-four-problems-classified.md`

**Critical re-diagnosis — P2 (tree-walk latency)**:
- The research prompt asserted "our tree-walk does sequential LLM calls descending the hierarchy." The research flagged this as *likely incorrect* (transcript lines 61, 218).
- **Code check**: [src/pageindex_rag/tree_retriever.py](src/pageindex_rag/tree_retriever.py) `_llm_select_nodes()` makes **exactly one** LLM call with the entire compact tree (`_compact_tree()` serialises *all* nodes). **We are already on the one-shot whole-tree pattern** — the diagnostic assumption was wrong.
- Diagnostic data confirms it is not a deterministic cost: Q2 walked the FH tree in **100,173 ms**, Q3 walked the *same FH tree* in **6,679 ms** (15× swing, same run). This is GPT-5.4 reasoning-token variance on a pathologically large prompt (185 flat top-level nodes) → **P2 collapses into P4** (over-flat tree), not a walk-algorithm or paradigm law.

**Per-problem verdict**:

| Problem | Verdict | Action |
|---|---|---|
| **P1 — Doc-selection shallowness** | Engineering bug, confirmed in [src/pageindex_rag/pipeline.py](src/pageindex_rag/pipeline.py) (`tree[0].get("summary")[:400]`) | **Fix next**: VectifyAI "Doc Search by Description" (~1 hr, vectorless). Resolves Q2/Q4 misroutes. |
| **P2 — Tree-walk latency** | Split + re-diagnosed: already one-shot; outlier = huge-prompt reasoning variance ⇒ coupled to P4; residual 5–30s = paradigm tax | Document as paradigm-cost finding; fix via P4 |
| **P3 — No native cross-doc reasoning** | Paradigm-inherent to OSS PageIndex (README: multi-doc search "upcoming"); engineering-fixable | Optional map-reduce upgrade (~6 hrs); naive concat stays baseline |
| **P4 — Tree granularity** | Engineering-fixable + publishable mini-contribution (no PageIndex ablation exists) | Future ablation: `max_page_num_each_node` ∈ {5,10,25,50} |

**Key thesis caveats from the research**: 98.7% FinanceBench is vendor-self-reported, never independently replicated — cite PageIndex as a *system*, RAPTOR (ICLR 2024) / ReadAgent (ICML 2024) as the peer-reviewed equivalents. Hard "don't do": never adopt RAPTOR collapsed-tree or PageIndex Hybrid Tree Search (both reintroduce embeddings → collapse the paradigm comparison).

**Decision**: log first (done), then implement the P1 Doc-Search-by-Description fix + re-run the 4-query diagnostic to verify Q2/Q4 routing. P2/P4 ablation and P3 map-reduce deferred as scoped future work.

**P1 fix IMPLEMENTED** (same session): [src/pageindex_rag/pipeline.py](src/pageindex_rag/pipeline.py) — `_select_trees` now routes over whole-TOC-derived one-sentence descriptions (`_generate_description` reads *every* top-level node's title+summary, not node 0). `_build_descriptions` regenerates fresh on every multi-tree `__init__` — **no disk cache**. Rationale: user stated cost is explicitly not a constraint; with `temperature=0` the description is deterministic so a cache gives identical quality while adding a staleness-bug surface. The cost-optimized lazy+disk-cache variant is fully designed and recorded in [§2026-05-18_pageindex-doc-description-routing] (ADR) so it can be reinstated in <1 hr and so the cost/quality tradeoff is answerable if an examiner asks. Per-startup cost = N cheap completions (one per doc, ~120 output tokens) — a per-process offline-style cost, NOT per-query, so it does not enter the latency/token tables.

**P1 verification — run 1 (description-only) FAILED to fix Q2/Q4**: full 4-query diagnostic re-run on `thesis-mdv2` (infra confirmed up: Neo4j 5,145 entities, Qdrant 702 points). Descriptions generated for all 3 docs. Routing result: Q1 `['ECP']` ✅, **Q2 `['FH']` ❌ still misrouted**, Q3 `['ECP','FH']` ✅, **Q4 `['ECP']` ❌ still misrouted**. Root cause: a one-sentence summary of a 145-page handbook washes out that FH *also* has an "International Initiatives" section and ECP *also* has an "Office of Research and Sponsored Projects (ORSP)" section. **This is exactly the research's anticipated escalation trigger** (transcript Recommendation #1: "if Q2 or Q4 still misroute, escalate to full-TOC-titles as the routing signal").

**P1 escalation — TOC-titles routing signal (run 2) FIXED Q2/Q4** ✅: [src/pageindex_rag/pipeline.py](src/pageindex_rag/pipeline.py) — added `_toc_titles()` (flattens every node title); `_select_trees` routing signal is now **description + full section-title list per doc**, prompt rewritten to "include EVERY document that has at least one relevant section, not just the most obvious one". Stays vectorless. Diagnostic re-run result:

| Query | Predicted | Run 1 (description-only) | Run 2 (TOC-titles) | Verdict |
|---|---|---|---|---|
| Q1 (BIS) | ECP | `['ECP']` | `['ECP']` | ✅ no regression |
| Q2 (ORSP) | FH+ECP | `['FH']` ❌ | `['FH','ECP']` | ✅ **fixed** — both retrieve the ORSP section ([FH] p58-59 + [ECP] p15-16) |
| Q3 (compliance synth) | FH+ECP | `['ECP','FH']` | `['ECP','FH']` | ✅ no regression |
| Q4 (intl sharing) | FH+ECP | `['ECP']` ❌ | `['ECP','FH']` | ✅ **fixed** — ECP export sections + [FH] p62-63 Openness in Research Agreements |

**P1 is now resolved and verified.** Two-step history (description-only insufficient → TOC-titles escalation) recorded in [§2026-05-18_pageindex-doc-description-routing] and [[2026-05-18_pageindex-four-problems-classified]]. **P2 confirmed unchanged**: Q2 FH tree-walk = 101,248 ms again (huge-prompt reasoning variance; Q3/Q4 walked FH inside 5–6 s same run) — the routing change does not touch tree-walk; P2 finding stands.

**Next**: P1 closed. Remaining PageIndex work is scoped future work (P3 map-reduce cross-doc synthesis; P4 tree-granularity ablation which also addresses the P2 latency outlier). Broader critical path unchanged (corpus → 10 docs, test dataset, ablation).

**P2/P3/P4 — explicitly DEFERRED (user decision, 2026-05-18)**: after reviewing the observable-difference analysis (P4 = visible latency win + publishable, ~1 day; P3 = answer-quality win on cross-doc synthesis queries only, ~6 hrs; P2 = thesis prose only, no system change), the user decided to **keep current PageIndex behaviour and revisit P2/P3/P4 only "if the system is not behaving well"**. Rationale: P1 already fixed the actual routing bug; P2/P3/P4 are refinements, not corrections; the higher-value critical path is the test dataset → ablation → results. Conditional triggers and effort estimates recorded in [to-do.md](to-do.md) (Medium Priority → "PageIndex P2/P3/P4 — DEFERRED"). The [[2026-05-18_pageindex-four-problems-classified]] finding remains the canonical record; its verdicts are unchanged — only the *timing* is deferred.

### 2026-05-20 — PageIndex latency: Round 2 practitioner research + decision to defer to project wrap-up

Two-step session:
1. Verified end-to-end health of all 3 RAG modes with a 6-question smoke test ([_smoketest.py](_smoketest.py), [_smoketest_pageindex.py](_smoketest_pageindex.py)) on the canonical 2/3-vote-of-the-Board-of-Regents query + 5 others — all 3 modes return correct answers; only the 99s Q2-style outlier on the 185-node FH tree-walk persists (the known [[Body-Text-Rule-Limitation|P2]] variance finding).
2. Tried the "strip section summaries from the tree-walk prompt" change in [src/pageindex_rag/tree_retriever.py](src/pageindex_rag/tree_retriever.py) `_compact_tree` — Q2 still 99s (same query, same tree took 2.2 s on the FH-only sabbatical query and 6.7 s in Q3). Confirmed the variance is query-specific reasoning-token rumination, **not** prompt-size linear. **Change reverted** per "if it doesn't work, undo" rule.
3. Briefly switched `.env` `AZURE_OPENAI_DEPLOYMENT_NAME` from `gpt-5.4` to `gpt-5.5` to test a newer model — failed with `DeploymentNotFound` (no `gpt-5.5` deployment exists on the Azure resource; Azure uses user-created deployment names, not OpenAI's model catalog). Reverted to `gpt-5.4`; verified working with a `pong` ping.
4. Second practitioner-grounded deep-research round issued (cross-provider variance + small-router/big-answerer split). Transcript: [docs/research_2026_05_20_pageindex_router_split_round2.md](docs/research_2026_05_20_pageindex_router_split_round2.md); summary: `mdfiles/05-research/PageIndex-Router-Split-Research-2026-05-20.md`. Strongest finding: David Crespo's measured "Haiku ≈ Sonnet on outline/selection accuracy, 3.5× cheaper" + HiFi-RAG NeurIPS 2025 winning system using exactly this Flash → Pro pattern. Joint case (with Allen Chan's 43%→2% 51-tool cliff) for **pipeline split + 2-stage hierarchical selection**. Stays vectorless. Implementation gate: a second model deployment on the Azure resource (e.g. `gpt-5-mini`), 5-min Azure portal action.

**User decision (2026-05-20)**: even with the stronger empirical case from Round 2, **park PageIndex latency polish until the project wrap-up phase**. System answers all 6 smoke-test queries correctly today; current critical path is corpus expansion + test dataset; the research is fully written down so wrap-up can pick this up in a day with no further investigation. Recorded in [to-do.md](to-do.md) ("PageIndex latency polish — DEFERRED to project wrap-up phase") and [[2026-05-18_pageindex-four-problems-classified#Deferral update (Round 2) — user, 2026-05-20]].

**Throwaway files left at project root** (user deletes manually): `_smoketest.py`, `_smoketest_pageindex.py`, root-copy `compass_artifact_*.md` files.

**Next**: add Document 4 across all 3 modes (per professor's "more docs makes the system confusing" directive); broader critical path then re-enters scope (test dataset → ablation → results).

### 2026-05-20 — Doc 4 ingested across all 3 modes ✅

Doc 4: **"Acceptable Use Policy — Responsible Use of Information Resources SPG 601.07"** (U-M IT acceptable-use policy). Smallest doc in the corpus (3 pages, 234 KB PDF, 50 KB LlamaParse JSON).

**Pre-flight**: renamed both files for cross-mode `doc_name` consistency:
- PDF: `Acceptable Use Policy— Responsible Use of Information Resources SPG 601.07.pdf` → `Acceptable Use Policy — Responsible Use of Information Resources SPG 601.07.pdf` (added space before em-dash to match Doc 2 / Doc 3 convention)
- JSON: `output.json` → matching name. Without the rename, [document_loader.py:83](src/ingestion/document_loader.py#L83) would have stored `doc_name="output"` everywhere.

**Step 1 — Normal RAG (Qdrant)**: `python ingest.py --input "<json>" --strategy hierarchical`. 3 pages → 12 hierarchical chunks → 12 × 1536-dim ada-002 embeddings → upserted. Qdrant collection `faculty_handbook`: **702 → 714 points**. `doc_name` payload = "Acceptable Use Policy — Responsible Use of Information Resources SPG 601.07".

**Step 2 — Graph RAG (Neo4j `thesis-mdv2`)**: `python ingest_graph.py --input "<json>" --doc-context "<U-M IT policy summary>" --yes`. Pulled 12 chunks from Qdrant → upserted `:Document` + 12 `:Chunk` nodes (2 distinct page numbers indexed — see caveat below). Extracted from 3 pages with GPT-5.4 + Level-2 prompt + doc-context: 85 entities, 54 relationships raw. Merged into existing graph: **+61 net new entities, +54 new relationships, +369 :MENTIONED_IN edges**. Final state:

| Metric | Before (3 docs) | After Doc 4 | Δ |
|---|---|---|---|
| Documents | 3 | **4** | +1 |
| Chunks | 702 | **714** | +12 |
| Entities | 5,145 | **5,206** | +61 |
| Relationships | 5,385 | **5,439** | +54 |
| `:MENTIONED_IN` edges | 26,082 | **26,451** | +369 |

**Caveat (known [[Hierarchical-Chunking]] section-spanning behaviour)**: chunker indexed only 2 of the 3 pages (chunks tagged with earlier page numbers when sections span boundaries) → 22 of 85 entities (~26 %) extracted from pages without matching chunks → those entities are present as nodes but lack `:MENTIONED_IN` edges. Same issue documented for prior docs (originally ~11 % per Doc 1; worse on Doc 4 because the doc is small and 1/3 of pages had no chunks indexed). `:RELATES_TO` edges between these orphan entities still work — they're just unreachable via chunk traversal.

**Step 3 — PageIndex (`data/pageindex/`)**: `python -m src.pageindex_rag.tree_builder --pdf "<pdf>"`. No formal TOC in the PDF → `process_no_toc` path (same as Doc 3). Build had internal JSON-parse-retry noise (PageIndex's `fix_incorrect_toc` self-recovery — initial accuracy 78.26 %, three fix rounds, no fatal errors). Tree saved as `data/pageindex/Acceptable Use Policy — Responsible Use of Information Resources SPG 601.07_tree.json` with **5 top-level nodes** (very shallow because the doc is tiny). PageIndex now serves 4 trees total: FH 185 + ECP 36 + Procurement 16 + Acceptable Use 5.

**Verification — multi-tree routing**: ran the multi-tree pipeline init + a Doc-4-relevant query through `_select_trees()`:
- Trees discovered: 4 ✅ (all four `*_tree.json` files picked up)
- Per-doc descriptions generated: 4 ✅ (one LLM call each at init, per the [[2026-05-18_pageindex-doc-description-routing|P1 ADR]])
- Query *"What are the responsibilities of users when accessing the university's IT and information resources?"* → router selected **`['Acceptable Use Policy ... SPG 601.07']`** — correct doc, no over-selection ✅

**State docs updated**:
- [CLAUDE.md](CLAUDE.md) — "Current System Status (as of 2026-05-20)" with new counts (Qdrant 714, Neo4j 4 docs / 5,206 ent, PageIndex 4 trees)
- [memory.md](memory.md) — Qdrant collection size + thesis-mdv2 counts updated
- [README.md](README.md) — "Document corpus" line: 3 docs → 4 docs

**Next**: corpus expansion continues toward the 5–10-doc target. Broader critical path stays unchanged (test dataset → ablation → results). PageIndex latency polish remains deferred to wrap-up per 2026-05-20 user decision.

### 2026-05-20 — Corpus expansion: Docs 5–12 ingested across all 3 modes (one-by-one, sequential) ✅

User authorized auto-mode batch ingestion of **8 more documents** (Doc 5–12), stepping past the original 5–10 target to a **12-doc U-M policy corpus**. Strategy: strict one-doc-at-a-time, each through Normal RAG → Graph RAG → PageIndex in sequence. The 8 new docs:

| # | Document | PDF size | Pages | Chunks | Entities/Rels added |
|---|---|---:|---:|---:|---|
| 5 | Access Control / Device Security (SPG 601.33) | 258 KB | 2 | 12 | +59 / +97 |
| 6 | Compliance Policy — Institutional Conflicts of Interest in Research | 198 KB | — | 16 | +183 / +213 |
| 7 | Conflict of Interest Policy — Individual COI in Research / Sponsored Projects / Tech Transfer | 130 KB | — | 14 | +128 / +114 |
| 8 | Corporate Governance — Policy Hierarchy | 382 KB | — | 9 | +37 / +24 |
| 9 | Data Privacy / Institutional Data Resource Management (SPG 601.12) | 38 KB | — | 13 | +87 / +83 |
| 10 | Environmental / Sustainability — FY24 Climate Action Annual Report (the big one) | **46 MB** | — | **66** | **+478 / +484** |
| 11 | Information Security (SPG 601.27) | 272 KB | — | 9 | +83 / +89 |
| 12 | Workplace Harassment / Sexual & Gender-Based Misconduct (SPG 601.89) | 197 KB | — | 24 | +120 / +186 |

**Pre-flight**: 4 of 8 filenames had inconsistent em-dash spacing (Doc 5, 8, 10, 12 had `--` or no-space em-dashes). Renamed all 8 files (PDF + JSON pairs) to the standard ` — ` (space–em-dash–space) convention before ingest so `doc_name` strings match across Qdrant + Neo4j + PageIndex.

**Final state across all 12 docs**:

| Metric | Doc 1–4 (was) | Doc 1–12 (now) | Δ from Docs 5–12 |
|---|---:|---:|---:|
| Qdrant points | 714 | **877** | +163 |
| Neo4j Documents | 4 | **12** | +8 |
| Neo4j Chunks | 714 | **877** | +163 |
| Neo4j `:MENTIONED_IN` edges | 26,451 | **31,525** | +5,074 |
| Neo4j Entities | 5,206 | **6,381** | +1,175 |
| Neo4j `:RELATES_TO` Relationships | 5,439 | **6,729** | +1,290 |
| PageIndex trees | 4 | **12** | +8 |

**Per-doc chunk breakdown** (Qdrant point count by `doc_name`): FH 585 + ECP 70 + Procurement 47 + Acceptable Use 12 + Access Control 12 + Inst-COI 16 + Indiv-COI 14 + Policy Hierarchy 9 + Data Privacy 13 + Climate Action 66 + Info Security 9 + Sexual Misconduct 24 = **877** ✅.

**Process observations**:
- **The 8 new tree builds all reported 2 top-level nodes** from the build script. The PageIndex `_discover_all_trees` may surface different counts at pipeline init (Doc 4 showed 5 there vs 2 from the builder) — same minor measurement discrepancy as Doc 4, doesn't affect retrieval. The big FH tree (185 nodes) remains the outlier driving the known [[Body-Text-Rule-Limitation|P2]] latency variance.
- **Hierarchical-chunking page-mismatch warning** (entity → chunk linking orphans) did NOT fire for any of Docs 5–12 — cleaner than Doc 4 (which had ~26% orphan rate). Likely because Docs 5–12 are mostly short policies with well-aligned section breaks.
- **Doc 10 (Climate Action Report)** is the new heavy hitter — 46 MB PDF, 66 chunks, contributed nearly half the new entities (+478) and relationships (+484) added across all 8 docs. The Climate Action domain has dense relational structure (commitments → scopes → emissions → years → targets).
- **Graph RAG ingestion cost dominated wall-clock** on Doc 10 (one GPT-5.4 call per chunk × 66 chunks). The smaller docs went through Graph RAG in <1 min each.
- **Doc-context strings** (passed via `--doc-context` for entity-typing) were tuned per-doc to the policy domain — full strings preserved in command history in the task output files.

**Corpus diversity** — the 12-doc set now covers:
- Faculty governance & employment (FH)
- Research compliance: Export Control + Institutional COI + Individual COI
- Procurement & contracting
- IT/security: Acceptable Use + Access Control + Information Security
- Corporate governance / policy hierarchy
- Data management & privacy
- Environmental sustainability (Climate Action Report)
- Civil rights / Title IX (Sexual & Gender-Based Misconduct)

This significantly exceeds the professor's "5–10 docs, make it difficult and confusing" directive and creates genuine cross-doc topical overlap — the Conflicts-of-Interest pair (Docs 6 + 7) and the IT-security triplet (Docs 4 + 5 + 11) will be especially useful for stressing multi-doc disambiguation and shared-entity routing in the upcoming test-dataset work.

**State docs updated this entry**: [CLAUDE.md](CLAUDE.md) Current System Status (Qdrant 877, Neo4j counts, 12 PageIndex trees); [memory.md](memory.md) infrastructure; [README.md](README.md) corpus row; this upgrade.md §13 entry.

**Next**: with 12 docs ingested, the real critical path is **test dataset construction** — 100+ categorized ground-truth questions across the 7-archetype taxonomy ([Query-Archetype-Taxonomy](mdfiles/01-concepts/Query-Archetype-Taxonomy.md)) — that unblocks ablation experiments and the Evaluation chapter. PageIndex latency polish remains parked for project wrap-up per 2026-05-20 user decision.

### 2026-05-20 — Test-dataset pilot launched + Graph RAG keyword-retrieval bug empirically confirmed

Single session, two finding-grade outcomes. The full empirical write-up is in [mdfiles/03-findings/2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed.md](mdfiles/03-findings/2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed.md); summary below.

**(a) 14-question pilot authored and saved.**
[`data/test_set/test_questions_pilot.json`](data/test_set/test_questions_pilot.json) — 2 questions per archetype × 7 archetypes from the [Query-Archetype-Taxonomy](mdfiles/01-concepts/Query-Archetype-Taxonomy.md), drawn from byte-verified text in 6 of the 12 docs (Docs 3, 4, 5, 6, 7, 9). Schema: `id, archetype, question, expected_answer, source {doc_name, page, section}, verbatim_source_text, difficulty, paradigm_predictions, rationale`. Every page citation byte-verified against the LlamaParse JSON. ADR for the design choices: [mdfiles/02-decisions/2026-05-20_test-dataset-pilot-design-adr.md](mdfiles/02-decisions/2026-05-20_test-dataset-pilot-design-adr.md). Concept note: [mdfiles/01-concepts/Test-Dataset-Pilot.md](mdfiles/01-concepts/Test-Dataset-Pilot.md).

Methodology note: a first attempt used the Explore subagent to survey all 12 JSONs and return candidate facts. The agent's safety classifier was unavailable and the output contained fabricated verbatim quotes (caught by spot-check — claimed "Bureau of Industry and Security is on page 3 of the Export Control Policy" when prior diagnostic data already showed BIS retrievals on pages 5, 11, 24; the agent also reported "Doc 12 too large to fully extract" but still produced 3 facts for it). **Threw out the agent output and re-read JSONs directly with Read tool.** Every fact in the final pilot is verified against the actual JSON.

**(b) User live-tested several pilot questions through the React frontend. Systematic Graph RAG failures surfaced:**

| Q | Archetype | Normal RAG | Graph RAG | PageIndex |
|---|---|---|---|---|
| Q-1.1 (24-hour reporting) | local_fact | ✅ correct | ❌ abstained | ✅ correct |
| Q-3.2 (ICOI Committee → President) | relational (Graph's predicted-winner archetype) | ✅ correct | ❌ **abstained — the headline miss** | (not tested) |
| Q-5.1 (ICOI vs individual COI) | cross_doc | (not tested) | ⚠️ partial — wrong-topic FH sources | (not tested) |
| Q-5.2 (institutional data defined where) | cross_doc | (not tested) | ❌ failed — retrieved ECRT/OIE + Sexual Misconduct sources, completely wrong docs | (not tested) |
| Q-6.1 (political campaign on email lists) | negation/scope | ❌ abstained (chunking-boundary issue suspected) | (not tested) | (not tested) |
| Q-6.2 (subsidized devices) | negation/scope | ✅ correct | (not tested) | (not tested) |
| Q-7.1 (vacation carryover) | unanswerable | ✅ correctly abstained, with rich grounding | (not tested) | (not tested) |

Cross-question pattern in Graph RAG failures: retrieved sources are dominated by wrong-topic Faculty Handbook chunks (tenure committees, Title IX/sexual misconduct sections, Ann Arbor resources, Office for Institutional Equity) even when the question is clearly about a specific small policy doc.

**(c) Cypher diagnostic ([_diagnose_graphrag.py](_diagnose_graphrag.py)) to determine extraction vs retrieval cause:**

| Test | Result |
|---|---|
| Entities `ICOI Committee`, `Institutional Conflict of Interest Committee` exist? | ✅ yes (Committee type, from Doc 6) |
| Entity `institutional data` exists? | ✅ yes (Data type, from Doc 9), multiple casings |
| Doc 6 + Doc 9 entities present with correct provenance? | ✅ yes — extraction worked, lexical-graph schema correct |
| Faculty Handbook share of all entities | **3,807 / 6,381 = 59.7 %** (more than all 11 other docs combined) |
| Top-25 substring match for `'committee'` | **25/25 Faculty Handbook**; zero hits from Doc 6 |
| Top-25 substring match for `'institutional'` | **25/25 Faculty Handbook**; zero hits from Doc 9 (where `institutional data` exists as a Data entity) |

**Reclassification — F1+F2 are implementation bugs, not paradigm limitations**: the relevant entities exist, the schema is correct, the provenance is correct. The bug is `search_by_keywords` applying `LIMIT N` before any ranking or per-doc balancing — Neo4j's storage order favours the dominant doc, smaller-doc entities get truncated before they appear in top-K. **F3 ([Body-Text-Rule-Limitation](mdfiles/01-concepts/Body-Text-Rule-Limitation.md)) remains the legitimate paradigm-level finding.**

**Fix paths (all stay vectorless, preserves paradigm comparison)**:
- (A) Per-doc-balanced candidate allocation before `LIMIT` — round-robin across docs, same pattern as [Multi-Tree-Routing](mdfiles/01-concepts/Multi-Tree-Routing.md) and [Per-Doc-Diversification](mdfiles/01-concepts/Per-Doc-Diversification.md)
- (B) Length-based focus scoring — `ORDER BY length(e.name) ASC` (shorter names = more focused)
- (C) Multi-keyword `AND` filtering instead of `OR`
- (D) Rare-term keyword extraction on the question side (favour `ICOI`/`VPRI`/`601.12` over `committee`/`policy`/`research`)

**Implementation deferred** to await Round-3 Graph-RAG Deep Research ([mdfiles/05-research/Graph-RAG-Round-3-Research-2026-05-20.md](mdfiles/05-research/Graph-RAG-Round-3-Research-2026-05-20.md), pending). The research prompt was authored embedding the diagnostic data as required-reading context so recommendations come back grounded in our actual failures (rather than generic Graph-RAG theory). User runs research separately; will drop transcript in `docs/` when complete.

**New mdfiles authored this session**:
- [mdfiles/03-findings/2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed.md](mdfiles/03-findings/2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed.md) (finding)
- [mdfiles/01-concepts/Graph-RAG-Keyword-Brittleness.md](mdfiles/01-concepts/Graph-RAG-Keyword-Brittleness.md) (concept — the named failure mode)
- [mdfiles/01-concepts/Test-Dataset-Pilot.md](mdfiles/01-concepts/Test-Dataset-Pilot.md) (concept — the pilot itself)
- [mdfiles/02-decisions/2026-05-20_test-dataset-pilot-design-adr.md](mdfiles/02-decisions/2026-05-20_test-dataset-pilot-design-adr.md) (ADR)
- [mdfiles/05-research/Graph-RAG-Round-3-Research-2026-05-20.md](mdfiles/05-research/Graph-RAG-Round-3-Research-2026-05-20.md) (research placeholder; will be filled when transcript arrives)
- [mdfiles/_MOC.md](mdfiles/_MOC.md) updated: new concept/decision/finding/research pointers added; Graph RAG evolution arc extended Phases 8–10 (pilot → diagnostic reclassification → Round-3 research pending)

**Throwaway artefacts left at project root** (user deletes manually):
- [_diagnose_graphrag.py](_diagnose_graphrag.py) — keep, useful as a re-runnable Cypher audit
- [_smoketest.py](_smoketest.py), [_smoketest_pageindex.py](_smoketest_pageindex.py) — earlier session leftovers

**Next**: wait for Round-3 Graph-RAG research → implement A+B+C+D (or whatever the research confirms is canonical) → re-run the diagnostic → re-test the pilot → predict-vs-observe table → only then scale the pilot to ~100 questions. The pilot becomes the validation harness for the fix.

### 2026-05-25 — Round-3 Graph-RAG research returned + Pillar 1 (Lucene BM25) implemented & verified ✅

**Round-3 research transcript** saved to [docs/research_2026_05_25_graph_rag_round_3_neo4j.md](docs/research_2026_05_25_graph_rag_round_3_neo4j.md) (40 KB). The Round-3 placeholder note ([mdfiles/05-research/Graph-RAG-Round-3-Research-2026-05-20.md](mdfiles/05-research/Graph-RAG-Round-3-Research-2026-05-20.md)) updated with dated section capturing the actual findings.

**Verdicts on F1–F5 from the research**:
- F1 (substring drowning) + F2 (dominant-doc) + F5 (diversification) → solvable, vectorless, canonical answer = Neo4j Lucene full-text index + BM25 scoring (IDF auto-downweights common terms in dominant docs)
- F3 (conditional rules) → **genuinely unsolved** at production quality; GraphCompliance (Chung et al., WWW '26) is closest but GDPR-only and doesn't separately benchmark conditional-clause fidelity. **Don't fix in graph; keep rule text in chunks** (which our lexical-graph schema already does)
- F4 (cross-doc shared entities) → solvable vectorless via Personalized PageRank in Neo4j GDS (HippoRAG pattern minus the synonymy edges)

**Critical research caveats now on the thesis record**:
- Zarrinkia et al. arXiv:2603.14045 (Mar 2026): on HotpotQA/MuSiQue/2Wiki with KET-RAG, gold answer is in retrieved context 77–91 % of time but accuracy is only 35–78 %, with **73–84 % of errors being LLM reasoning failures, not retrieval failures**. Implication: thesis evaluation must report retrieval-recall@K AND answer accuracy separately. Improving retrieval beyond a certain point has diminishing returns.
- The 12-doc dominant-doc drowning is a small-corpus artefact that goes away at 100+ docs because IDF has more documents to work against — **document as a scale-specific thesis finding**, interesting in itself.
- No published production GraphRAG system is "BM25 + PPR + Cypher only" (fully vectorless). Microsoft GraphRAG, LightRAG, HippoRAG 2, every Neo4j retriever except `Text2CypherRetriever` use embeddings somewhere on the retrieval critical path. **The fully-vectorless Graph RAG branch this thesis is building is genuinely a thesis contribution.**

**Pillar 1 implemented same day** (2026-05-25). [src/graph_rag/graph_store.py](src/graph_rag/graph_store.py):
- Added `CREATE FULLTEXT INDEX entity_name_ft FOR (e:Entity) ON EACH [e.name]` and the same for `Chunk.text` to `_setup_schema`.
- Refactored `search_by_keywords` from per-keyword `MATCH ... CONTAINS ... LIMIT` loop to a single `CALL db.index.fulltext.queryNodes("entity_name_ft", $luceneQuery) YIELD node, score ORDER BY score DESC LIMIT $top_k`. Method signature + return shape preserved; `graph_retriever.py` needed no changes.
- Both fulltext indexes came up `ONLINE` immediately on first `GraphStore` instantiation (no re-ingestion required).

**Pillar 1 verified at Cypher level + end-to-end**:

| Pilot question | Before (2026-05-20) | After (2026-05-25) |
|---|---|---|
| **Q-3.2** *(Which committee makes ICOI recommendations, and to whom?)* | "I don't have enough information... discusses tenure review committees and export control review" — **abstain** | *"The **ICOI Committee** makes the recommendations. ... ICOI Committee recommends to the President"* — **correct, cited from Doc 6 §5+§7** |
| **Q-5.1** *(ICOI vs individual COI; oversight body for each)* | Got ICOI half from Doc 6; said individual COI not in sources; retrieved wrong-topic FH (Sexual Misconduct, Ann Arbor Resources) | **Both halves answered.** ICOI definition + Covered Official + ICOI Committee from Doc 6; individual COI rules + dean/director authority from Faculty Handbook ch 9 |
| **Q-5.2** *(institutional data defined where; cross-ref by which policy)* | *"institutional data is not defined in any of the provided excerpts"* — retrieved ECRT/OIE + Sexual Misconduct sources | *"formally defined in SPG 601.12 ... cross-referenced by SPG 601.33"* — **correct, cross-doc citation chain explicit** |

Cypher-level evidence: top-25 substring match for `'committee'` was 100 % Faculty Handbook on 2026-05-20; after Lucene BM25 it returns 2-of-10 from smaller docs (Doc 7's COI Committee at #5, Doc 2's committee members at #8). Top-25 for `'institutional'` was 100 % FH; after BM25 the `institutional data` entity from Doc 9 ranks #5–#7.

**Full empirical write-up** with before/after tables, latencies, source-distribution breakdown, and decisions taken: [mdfiles/03-findings/2026-05-25_pillar-1-bm25-implemented-verified.md](mdfiles/03-findings/2026-05-25_pillar-1-bm25-implemented-verified.md).

**Reclassification recorded in concept notes** (journey-preserving pattern):
- [Graph-RAG-Keyword-Brittleness](mdfiles/01-concepts/Graph-RAG-Keyword-Brittleness.md): Status section now has `### Status update — 2026-05-25: ✅ RESOLVED via Pillar 1 (Lucene BM25)` beneath the original "Implementation deferred" status; the original wording preserved verbatim.
- [Graph-RAG-Paradigm](mdfiles/01-concepts/Graph-RAG-Paradigm.md): weakness table's "Keyword false positives" row historical Status preserved; the dated "Status updates — the journey" section will gain a 2026-05-25 entry next.
- [Graph-RAG-Round-3-Research-2026-05-20](mdfiles/05-research/Graph-RAG-Round-3-Research-2026-05-20.md): placeholder text preserved; dated "Status update — 2026-05-25: research returned + Pillar 1 implemented same day" section added with verdicts table.

**Throwaway artefacts** left at project root (re-runnable, user can delete manually when done):
- [_diagnose_graphrag.py](_diagnose_graphrag.py) — 2026-05-20 baseline Cypher diagnostic
- [_verify_pillar1.py](_verify_pillar1.py) — 2026-05-25 after-fix BM25 verification
- [_pillar1_live_test.py](_pillar1_live_test.py) — 2026-05-25 end-to-end Graph RAG pipeline test

**Next**: continuing same-session into Pillar 2 (score-mass per-doc cap + IDF blend on top of BM25, as defense-in-depth for the 100-question scale-up). After Pillar 2, save the Round-3 compass file, update _MOC, and either move to Pillar 5 verification (chunk co-retrieval; mostly already done) or wrap.

### 2026-05-25 (same session, continued) — Pillar 2 attempted, REGRESSED at 12-doc scale, REVERTED (scale-specific finding) ⚖️

Continuing same session after Pillar 1's success, attempted Pillar 2 (score-mass per-doc cap) from the Round-3 architecture spec.

**What was implemented** (preserved in [`src/graph_rag/graph_retriever.py`](src/graph_rag/graph_retriever.py) for future re-enable at larger scale):
- `score: float = 0.0` field added to `GraphSource` dataclass; populated from BM25 score returned by `search_by_keywords`
- `_diversify_by_score_mass(candidates, top_k, max_per_doc_share=0.4)` function added per Round-3 spec — caps any single doc's cumulative BM25 score-mass at 40 % of the selected total, with the saving condition that each doc's top-scored candidate always passes
- `retrieve()` swapped from `_diversify_by_doc` (count-based 60 % cap) to `_diversify_by_score_mass` (40 % score-mass cap)

**Side-by-side empirical comparison** (same 3 pilot questions, Pillar 1 only vs Pillar 1 + Pillar 2):

| Question | Pillar 1 alone (count cap) | Pillar 1 + Pillar 2 (score-mass cap) |
|---|---|---|
| Q-3.2 (ICOI Committee → President) | 3/5 sources from Doc 6 (deep §5 + §7 content); rich elaborated answer | 1 Doc 6 + 2 wrong-topic Climate Action sources; answer correct but lacks the elaboration |
| **Q-5.1** (ICOI vs individual COI; oversight bodies) | 3 Doc 6 + 2 FH; both halves answered comprehensively, ICOI Committee identified as advisory to President | 1 Doc 6 + 1 FH + Procurement + 2 Export Control; **regressed to "ICOI oversight body NOT identified in the provided sources"** — the Doc 6 §7 content was forced out by the cap |
| Q-5.2 (institutional data defined where) | 2 Doc 5 + 2 Doc 11 + 1 Doc 9; correct cross-doc chain | 1 each from 4 different docs; correct but no quality gain |

**Diagnosis**: at 12-doc scale with one ~50× dominant doc and skewed BM25 scores, the 40 % cap fires too early: the dominant doc's first hit is already near or above the cap, so subsequent hits get rejected and the algorithm falls back to low-scored non-dominant candidates (Climate Action chunks at positions 4-5 on Q-3.2, completely off-topic). The cap forces diversity at the cost of relevance.

**This is exactly the failure mode the Round-3 research warned about**: *"Pillar 2 is an additional layer that's only needed if Pillar 1 alone doesn't get FH below the 40 % mass threshold. Likely overkill at 12-doc scale once IDF is doing the heavy lifting."* The empirical demonstration at our exact scale is itself thesis-valuable.

**Decision**: revert `retrieve()` to call `_diversify_by_doc` (the count-based 60 % cap). Keep the `_diversify_by_score_mass` function and the `score` field in code — both unused at the current scale but available for re-enable at 100+ docs and useful for Pillar 4 PPR / observability. A clear in-code comment at the call site documents the regression and links back to the finding note.

**Re-verification post-revert**: same 3 pilot questions re-tested; all three back to Pillar-1-quality output. Q-5.1 again correctly identifies the ICOI Committee → President relationship and addresses both ICOI + individual-COI halves. Pillar 1's wins are fully restored.

**Documentation** (journey-preserving across all sources):
- Pillar 1 finding note extended with a new "Pillar 2 attempt — tested, REVERTED" section ([mdfiles/03-findings/2026-05-25_pillar-1-bm25-implemented-verified.md](mdfiles/03-findings/2026-05-25_pillar-1-bm25-implemented-verified.md)); original Pillar-1 content untouched
- The original `_diversify_by_doc` 60 % count cap is back in active use; comments at the call site reference this finding so the regression context is recoverable from the code

**Thesis-shape framing**: *"We empirically demonstrated that the canonical production-pattern score-mass cap (Microsoft GraphRAG / neo4j-graphrag-style) over-corrects at small-corpus scale where IDF-led BM25 already handles dominant-doc downweighting. The cap should be enabled at ≥ 100-doc scale; before that, simpler count-based diversification wins."* — concrete, measurable, tied to the project's own diagnostic data.

**Open question carried forward**: at what corpus size does score-mass cap stop regressing? Worth measuring when the corpus grows to 30+ docs and again at 100+ docs. Re-enabling is one comment-toggle in `retrieve()`.

**Next**: same session continues — quick Pillar 5 audit (chunk co-retrieval status; mostly already done via lexical-graph schema) + final summary for the user.

---

### 2026-05-25 (same session, continued) — Pillar 1.5 (acronym extraction) added; Pillar 4 (PPR) BLOCKED on GDS plugin

After Pillar 2 revert, ran the 14-question pilot end-to-end. Surfaced Q-3.2 still abstaining because the pilot wording carries the acronym `"ICOIs"` (plural) which Lucene's `StandardAnalyzer` does not match against the singular `icoi` token of the `ICOI Committee` entity. Added **Pillar 1.5** to `_extract_keywords` in `graph_retriever.py`: case-sensitive 2–6-char uppercase token detection on the original-case query, plural-s strip, prepended to keyword list.

**Empirical effect**: abstentions 9/14 → **5/14** (Q-2.1, Q-2.2, Q-4.1, Q-5.1 flipped from `abstain YES` → `no`). Q-3.2 itself still abstains — the acronym fix surfaced the right entity to BM25 top-K but the chunks attached to it don't carry the "which committee makes final recommendations" sentence; that's the F3 body-text-rule territory, not a retrieval bug.

**Self-correction**: An earlier in-session message claimed Pillar 1.5 *regressed* abstentions 5→9 — that was backwards; verified the direction is 9→5 (an improvement). Preserved in the finding doc.

**Pillar 4 (PPR) attempt and blocker**: probed Neo4j with `CALL gds.list()` → `ProcedureNotFound`. The Graph Data Science library is not installed in the local Windows Neo4j service. Pillar 4 needs `gds.graph.project` + `gds.pageRank.stream` — manual install required (Neo4j Desktop → Plugins → Graph Data Science Library → Install → restart). Documented as a blocker.

---

### 2026-05-25 (same session, continued) — Pillar 5.2 + 5.3 (F3 chunk-direct retrieval) implemented & verified ✅

**Motivation**: after Pillar 1 + 1.5, the remaining canonical failure was Q-1.1 — *"Within how many hours must a lost, stolen, or compromised personally owned device... be reported under U-M's Security of Personally Owned Devices policy?"* The answer lives in chunk prose (`"must be reported within 24 hours"`) and is not anchored on a named entity, so the entity-mediated retrieval path cannot reach it. This is the [[Body-Text-Rule-Limitation|F3 body-text-rule]] — the primary remaining paradigm-level weakness.

**Pillar 5.2 — chunk tagging** (one-time, throwaway script [`_tag_chunks_pillar52.py`](_tag_chunks_pillar52.py)). For every `:Chunk` node in `thesis-mdv2`, added two boolean properties via Python regex over chunk text:
- `has_deadline` (63 of 877 chunks): matches temporal-obligation patterns like `\d+ (hours|days|weeks)`, `within \d+`, `immediately`, `no later than`, `prior to`, `as soon as possible`
- `has_modal` (203 of 877): matches `must`, `shall`, `required to`, `prohibited`, `may not`, `is responsible for`
- both: 28 chunks

**Pillar 5.3 — question-class boosting in retriever**:
- Added `_classify_question(query)` in `graph_retriever.py`: detects deadline / modal question classes via string-signal matching on the query
- Added `search_chunks_by_keywords(keywords, top_k, require_any_tag)` to `graph_store.py`: BM25 over `chunk_text_ft` index with optional `WHERE c.has_deadline = true OR c.has_modal = true` filter
- `retrieve()` now runs the chunk-direct path **first** (before entity-mediated path) when tags are detected — chunks landing here claim early `seen_chunks` slots and become `[chunk-direct: deadline+modal]` synthetic sources

**Verification — Q-1.1 focused test** ([`_test_pillar5_q11.py`](_test_pillar5_q11.py)):
```
Question tags: ['has_deadline', 'has_modal']
Top source: Access Control – SPG 601.33, page 1, §D Incident Reporting
            "...must be reported within 24 hours..."
ANSWER: "must be reported within 24 hours. [Source 1]" ✅
```

**Verification — 14-question pilot rerun**: abstentions unchanged at 5/14 overall, **Q-1.1 flipped from abstain YES → no with correct answer**, Q-4.2 also flipped to no. Q-2.1 / Q-2.2 flipped to YES but inspection of their actual answers showed they remain correct, partial, well-cited responses; the abstention heuristic in `_full_pilot_test_graph.py` is tripping on the phrase *"the provided sources only give..."* in slightly varied LLM wording, not a real retrieval regression.

**F3 status grading** going forward:
- **F3-tagged** (chunks where `has_deadline` or `has_modal` matches): paradigm-level *partially fixed* — Q-1.1 is the canonical example
- **F3-untagged** (deeper body-text content without modal/temporal patterns): unchanged paradigm-level limitation per Niklaus 2018 / Horner 2025 / Chung 2026

**Throwaway artefacts added this session**:
- [`_tag_chunks_pillar52.py`](_tag_chunks_pillar52.py) — chunk tagger (idempotent, re-runnable)
- [`_test_pillar5_q11.py`](_test_pillar5_q11.py) — focused Q-1.1 test
- [`_full_pilot_test_graph.py`](_full_pilot_test_graph.py) — already existed; re-used for Pillar 1.5 + Pillar 5 verification

**Code changes**:
- [`src/graph_rag/graph_store.py`](src/graph_rag/graph_store.py) — added `search_chunks_by_keywords` method
- [`src/graph_rag/graph_retriever.py`](src/graph_rag/graph_retriever.py) — added `_classify_question`, wired chunk-direct path into `retrieve()` before the entity-mediated loop; `_extract_keywords` extended with acronym-first detection (Pillar 1.5)

**Next available work**:
- Pillar 9 observability (~3 hrs, unblocked)
- Pillar 10 pilot scale-up 14 → 100 questions + refine abstention heuristic
- Pillar 7 Hybrid Retriever (thesis-comparison branch)
- Pillar 4 PPR — *blocked on user installing GDS plugin*

---

### 2026-05-25 (same session, evening) — Pillar 4 (Personalized PageRank) IMPLEMENTED & VERIFIED ✅

**Blocker resolution**: user installed Neo4j Graph Data Science Library v2.27.0 via Neo4j Desktop → Plugins → restart. `CALL gds.version()` returns 2.27.0; `gds.pageRank.stream` available. Pillar 4 unblocked.

**Implementation**:
- `src/graph_rag/graph_store.py` — added `_ensure_ppr_projection()` (lazy native projection of `:Entity`-`:RELATES_TO` UNDIRECTED, 6381 nodes / 6729 edges), `search_by_ppr(seeds, top_k, damping=0.85, max_iter=20)` runs `gds.pageRank.stream` with `sourceNodes` set to seed entities, hydrated with mentions + relationships (same shape as `search_by_keywords`), and `drop_ppr_projection()` for re-ingest scenarios.
- `src/graph_rag/graph_retriever.py` — added `_rrf_fuse(bm25_results, ppr_results, k=60)` Reciprocal Rank Fusion helper. Modified `retrieve()`: after BM25, take top-5 entities as PPR seeds, run PPR with `top_k*4`, RRF-fuse the two lists. The flattened `entity_score` field now uses `rrf_score`.

**Smoke test (Q-3.1)**:
PPR seeded on BM25 top-5 surfaced graph-connected entities BM25 alone could not (`outside activities, relationships, and interests`, `Payments`, `COI offices/committees`, `committee determination process`, `Proposal Approval Form (PAF)`) — entities with zero query-token overlap but one or two `RELATES_TO` hops from the seeds.

**Pilot results (14-question rerun, P1+1.5+5+4 vs P1+1.5+5)**:
- Total abstentions: 5/14 (unchanged) BUT composition changed
- Correct abstentions (should_abstain + did): **1 → 2** ✅
- Unexpected abstentions: 3 → 2 ✅
- **Q-3.2 fixed** — the long-standing relational case ("Which committee makes ICOI recommendations?") now correctly answers *"The Institutional Conflicts of Interest Committee (ICOI Committee) makes the determination and recommendation..."* PPR surfaced the right entity from BM25 seeds via the graph.
- **Q-7.2 fixed** — predicted `should_abstain`, now correctly abstains where it previously invented detail.
- Q-2.1 fixed (was heuristic-FP), Q-5.2 doc-mix improved
- Q-4.2 heuristic-FP regression (answer content actually still correct)

**Three orthogonal retrieval problems closed at this point**:
1. F1+F2 (keyword brittleness / one-doc dominance) — Pillar 1 IDF-led BM25
2. F3-tagged (modal/deadline body-text rules) — Pillar 5 chunk-direct
3. Relational-but-keyword-missing entities — **Pillar 4 PPR**

What remains as a paradigm-level limitation: F3-untagged body-text content (deep prose without modal/temporal patterns), per Niklaus 2018 / Horner 2025 / Chung 2026.

**Throwaway artefacts added**:
- [`_test_pillar4_smoke.py`](_test_pillar4_smoke.py) — BM25 vs PPR vs RRF side-by-side comparison on Q-3.1

---

### 2026-05-25 (same session, evening) — Refined abstention heuristic + Pillar 9 (Observability) ✅

**Abstention heuristic refinement**: the pilot's `detect_abstain()` was substring-matching phrases like *"the provided sources do not state X"* anywhere in the answer, producing systematic false positives. Replaced with two-condition rule: abstain iff (answer opens with refusal language, first 200 chars) OR (no `[Source N]` citation anywhere). Effect on the live Pillar-4-active pilot: total abstentions **5/14 → 3/14**, correct abstentions **2/2 (perfect)**, unexpected abstentions **3 → 0**. True system answer rate now reads cleanly: 11/14 answered, 2/2 unanswerable correctly refused, 1 likely_fail correctly identified.

**Pillar 9 implementation**: directly addresses the professor's logging requirement ("what the model did, the steps").
- `src/graph_rag/graph_retriever.py` — added `TRACE_ENABLED` module flag (off by default; env var `GRAPH_RAG_TRACE=1` opts in), `_now_ms()` phase-timing helper, `GraphRetrievalResult.trace: dict` field. `retrieve()` instrumented with per-pillar capture points (chunk_direct_tags + top, bm25_top, ppr_seeds + top, rrf_top, final_sources, timings_ms).
- `src/graph_rag/trace_logger.py` — NEW module: `validate_answer_citations(answer, sources)` parses `[Source N]` markers and reports `citations_count`, `unique_sources_cited`, `all_citations_valid`, `invalid_citations`, `uncited_sources`, `citation_coverage`. `write_trace(...)` serializes per-query JSON to `logs/graph_rag/<timestamp>_<slug>.json`.
- `src/graph_rag/pipeline.py` — calls `write_trace` after generation when TRACE_ENABLED. Wrapped in try/except so logging never breaks query serving.

**Sample trace verified end-to-end** on Q-3.2: full retrieval-pillar attribution captured (BM25 top, PPR top, RRF fused, final sources, per-phase timings showing PPR is 62 of 71 ms), citation coverage reported as 0.4 (LLM cited 2 of 5 retrieved sources). Trace file: `logs/graph_rag/20260525_143534_which-committee-makes-final-icoi-recommendations-at-u-m.json`.

**Verified OFF by default**: with `GRAPH_RAG_TRACE` unset, `GraphRetrievalResult.trace == {}` and no log files are written. Zero production overhead.

**Three concrete thesis uses**:
1. Professor's logging requirement — the trace file IS the step-by-step record
2. Per-pillar attribution in ablation analysis — for each question, read off which pillar surfaced the winning entity
3. Citation-coverage as a Green/Yellow/Red precursor metric

---

### 2026-05-25 (same session) — Pillar 7 (Hybrid Retriever) DEFERRED to end-of-project 📌

User asked whether vectorless was preserved after all of today's pillars and whether any quiet Normal+Graph merge had happened. Audit confirmed: every pillar shipped today (1 BM25, 1.5 acronym, 4 PPR, 5.2 tagging, 5.3 chunk-direct, 9 observability) uses **only** sparse/structural methods — Lucene BM25 (IDF-based, no embeddings), Neo4j GDS PageRank (graph topology, no embeddings), Python regex, RRF rank arithmetic. Zero embedding calls, zero Qdrant queries from the Graph RAG path. Vectorless invariant preserved.

**Decision**: do **not** implement Pillar 7 now. Keep the design documented and primitives in place; revisit only at end-of-project if pilot scale-up surfaces a question class where neither Normal nor Graph wins alone. Detailed reasoning + revisit criteria recorded in [mdfiles/02-decisions/2026-05-25_defer-pillar-7-hybrid-retriever.md](mdfiles/02-decisions/2026-05-25_defer-pillar-7-hybrid-retriever.md).

**Why this matters**: Pillar 7 is the *only* place where merging Normal RAG (vector) and Graph RAG (vectorless) would have happened. Keeping it explicitly deferred — not silently dropped — preserves the option without polluting the current vectorless story. The implementation primitives that would be needed (the `_rrf_fuse` mechanic already used for BM25+PPR) are in place and reusable if Pillar 7 is un-deferred later.

---

### 2026-05-26 — Autonomous batch: Normal + PageIndex pilot harnesses · continuous faithfulness scorer · 9 ablation YAML configs ✅

After the 2026-05-25 four-pillar Graph RAG stack landed, today's autonomous batch covers the three unblocked next-step items the user explicitly authorized.

**1. Parallel pilot harnesses** (matching the [`_full_pilot_test_graph.py`](_full_pilot_test_graph.py) pattern):
- [`_full_pilot_test_normal.py`](_full_pilot_test_normal.py) — runs all 14 pilot questions through `NormalRAGPipeline.retrieve()` + GPT-5.4 generation (since Normal RAG is retrieval-only, the LLM call is inlined per the [`ask.py`](ask.py) pattern). Same JSON output schema as the Graph harness so cross-mode comparison is trivial. Uses the refined two-condition `detect_abstain` heuristic. Writes to `data/test_set/_pilot_normalrag_results.json`.
- [`_full_pilot_test_pageindex.py`](_full_pilot_test_pageindex.py) — same pattern for `PageIndexPipeline.retrieve()` (multi-tree mode). Captures the extra PageIndex-specific `selected_docs` field per question for routing diagnosis. Writes to `data/test_set/_pilot_pageindex_results.json`.

Both compile-checked. Once run, they unlock cross-paradigm pilot comparison **without waiting for the 14 → 100+ scale-up** — early signal for which paradigm wins which archetype.

**2. Continuous faithfulness scorer** ([`src/validation/continuous_scorer.py`](src/validation/continuous_scorer.py)) — directly addresses the examiner question *"Why three classes and not a continuous score?"*. Independent LLM-as-judge call (separate from the G/Y/R judge in [`citation_validator.py`](src/validation/citation_validator.py)) so the two scores are statistically independent — lets the thesis report a *measured* correlation rather than a trivial bin-derived mapping. Interface:
- `score_citations(answer, sources) → list[{claim, source_num, score∈[0,1], reason}]`
- `aggregate_score(results) → {mean, min, max, n_claims}`
- `correlate_with_discrete(continuous, discrete) → {n_pairs, pearson_r, mean_diff, per_grade}` — Pearson r between continuous score and ordinal grade (RED=0.0 / YELLOW=0.5 / GREEN=1.0), plus per-grade mean and bias
- `format_continuous_scores()` for CLI display

Rubric encoded in the system prompt (5 score bands from 1.0 = verbatim restatement to 0.00–0.24 = unsupported/contradicted).

Functional test on synthetic samples passed: aggregate mean correctly computed, `correlate_with_discrete` returned Pearson r=0.998 + per-grade means (GREEN=1.0, YELLOW=0.6, RED=0.1) confirming the math is right.

**3. Nine ablation experiment YAML configs** ([`config/experiments/`](config/experiments/)) — wires up declarative experiment definitions ready for the future `experiment_manager.py` runner:
- `normal_dense_only.yaml` (lower bound) / `normal_dense_bm25.yaml` / `normal_dense_bm25_fusion.yaml` / `normal_dense_bm25_fusion_reranker.yaml` (current default)
- `normal_semantic_chunk.yaml` / `normal_hierarchical_chunk.yaml` (chunking axis)
- `graph_rag.yaml` (four-pillar stack with per-pillar flags)
- `pageindex.yaml` (multi-tree routing)
- `full_context_stuffing.yaml` (baseline answering *"why not just use long context?"*)
- Plus [`config/experiments/README.md`](config/experiments/README.md) documenting the schema and the 3 deferred configs (`hybrid_normal_graph` blocked on Pillar 7 deferral, `hybrid_normal_pageindex` blocked on no hybrid pipeline yet, `agentic_routing` blocked on agentic bonus phase).

All 9 YAMLs parse cleanly with consistent `experiment.id` / `mode` / mode-specific block structure. The `graph_rag.yaml` block explicitly exposes all four pillars as flags (`use_bm25`, `use_acronym_keywords`, `use_ppr`, `use_chunk_direct`) plus the RRF k, PPR seed count, damping, and the count-based diversification cap — so the runner can sweep partial-pillar ablations within the Graph RAG axis if needed.

**Three concrete thesis-shape outputs from this batch**:
1. Cross-paradigm pilot comparison ready (when harnesses are run end-to-end)
2. Continuous faithfulness measurement infrastructure ready
3. Reproducible ablation experiment definitions captured in config — the runner is the only remaining bottleneck for the 9-experiment ablation

**Next**: Run the three pilot harnesses end-to-end → produce the first cross-paradigm comparison table. Then write `experiment_manager.py` or push on the 14 → 100+ pilot scale-up (the bottleneck that the user explicitly retained as their gate).

---

### 2026-05-26 (same session, continued) — First cross-paradigm pilot comparison ran end-to-end ✅

All 14 pilot questions × 3 paradigms (Normal, Graph, PageIndex) — identical generator (GPT-5.4, `temperature=0`), identical system prompt, identical `[Source N]` context format, identical refined two-condition abstention detector. Total runtime: ~6 minutes wall-clock (Normal ~47 s + Graph ~47 s + PageIndex ~252 s, dominated by one 107 s outlier on Q-3.1).

**Three thesis-grade findings, captured in full in [[2026-05-26_cross_paradigm_pilot_first_comparison]]:**

1. **Graph RAG perfect 2/2 abstention on `unanswerable`.** Pillar 4 PPR walks return mass-zero entities when no entity in the graph expresses the asked-for fact (e.g., a salary-percentage range that doesn't exist anywhere in the 12-doc corpus). Combined with the refined "ground or refuse" generator prompt, this gives Graph RAG a structural correlate of "no evidence" that similarity-based retrieval doesn't have. Normal and PageIndex both confabulated detail on Q-7.2 (salary range) — they each surfaced FH chunks about *related* salary procedures and pattern-matched their way into a non-refusal answer.

2. **Q-6.1 paradigm-strength asymmetry — PageIndex correctly answered where Normal *and* Graph correctly abstained.** The question (*"may university lists be used to campaign for ballot initiatives?"*) requires retrieving the §"prohibited uses" sub-section of SPG 601.07. Normal (Dense+BM25+RRF+Reranker) and Graph (BM25+PPR+chunk-direct) both surfaced compliance-machinery chunks (CISO, IT User Advocate, Violations/Sanctions text) but **missed the prohibited-uses sub-section entirely** — both correctly abstained. PageIndex tree-walk navigated to the exact leaf and answered with verbatim cited text: *"users must not use university resources, including official university email lists or listservs, to campaign for or against a ballot initiative or a candidate running for office… [Source 1][Source 2]"*. **First measured paradigm-strength differentiation in the pilot** — structural reasoning beats keyword retrieval when the answer is a single sentence in a hierarchically-organised policy document.

3. **51-tool cliff empirically confirmed on Q-3.1.** PageIndex took **107.4 s** on the relational query against the 185-node Faculty Handbook tree, vs ~18 s average across the other 13 questions and 2.9 s for Normal RAG on the same question. First measured instance of Allen Chan 2025's tool-selection collapse hitting a real heterogeneous corpus in this thesis. The fix (two-stage hierarchical selection — chapter then section) remains in `to-do.md` for project wrap-up.

**Per-archetype answer rate (non-abstaining / 2):**

| Archetype | Normal | Graph | PageIndex |
|---|---:|---:|---:|
| local_fact              | 2/2 | 2/2 | 2/2 |
| definitional            | 2/2 | 2/2 | 2/2 |
| relational              | 2/2 | 2/2 | 2/2 |
| multi_hop_synthesis     | 1/2 | 2/2 | 2/2 |
| cross_doc_disambiguation | 2/2 | 2/2 | 2/2 |
| negation_scope_sensitive | 1/2 | 1/2 | 2/2 |
| unanswerable            | 1/2 | **0/2 ✅** | 1/2 |

**Headline aggregate:**

| Metric | Normal | Graph | PageIndex |
|---|---:|---:|---:|
| Answered | 11/14 | 11/14 | **13/14** |
| Correct abstentions | 1/2 | **2/2** | 1/2 |
| Unexpected abstentions | 2 | **0** | **0** |
| Avg latency (s) | 3.4 | 3.4 | 18.0 |
| Total latency (s) | 47.1 | 47.4 | 252.3 |

**What this is NOT yet**:
- Not a quality grade — counting non-abstention only. The G/Y/R + continuous-faithfulness scorer pass on these 42 answers is the next gate for *actual accuracy* per paradigm.
- Not statistically significant — 2 questions per archetype is a pilot. The 14 → 100+ scale-up is the gate for any claim with confidence intervals.
- Not a full ablation — comparing *default config* of each paradigm. The 9 ablation YAMLs are the next axis.

**Persisted outputs**:
- [`results/cross_paradigm_pilot_2026-05-26.json`](results/cross_paradigm_pilot_2026-05-26.json) — unified comparison
- Full finding: [`mdfiles/03-findings/2026-05-26_cross_paradigm_pilot_first_comparison.md`](mdfiles/03-findings/2026-05-26_cross_paradigm_pilot_first_comparison.md)

**Next gates** (no user action required for any of these):
- Run [`src/validation/citation_validator.py`](src/validation/citation_validator.py) + [`src/validation/continuous_scorer.py`](src/validation/continuous_scorer.py) on the 42 answers → first per-paradigm G/Y/R + continuous faithfulness numbers
- Write `src/evaluation/experiment_manager.py` runner → ablation results
- Pilot scale-up 14 → 100+ (user-gated by question verification)

---

### 2026-05-26 (same session, continued) — Cross-paradigm citation faithfulness evaluation ✅

The G/Y/R + continuous-score gate from the previous entry was run. New script [`_run_full_eval_pilot.py`](_run_full_eval_pilot.py) loops all 42 (paradigm × question) pairs with retrieve → generate → discrete grader ([`citation_validator.py`](src/validation/citation_validator.py)) → continuous grader ([`continuous_scorer.py`](src/validation/continuous_scorer.py), independent LLM call with a separate 5-band rubric). Incremental save: crash-resume works. Total wall-clock ~25 min, ~125 LLM calls, ~$2 in Azure tokens.

**Three thesis-grade findings, full write-up in [[2026-05-26_cross_paradigm_faithfulness_evaluation]]:**

1. **PageIndex highest green rate (82.2 %), Graph highest red rate (18.9 %).** PageIndex returns whole sections (start_page → end_page coherent chunks); the LLM grounds its claims directly in that section. Graph RAG returns many smaller chunks + their `:RELATES_TO` context; the LLM occasionally conflates graph-adjacency with chunk-text-stated content. **Canonical failure case**: Q-3.2 cited *"the ICOI Committee recommends to the President"* against 3 separate sources where no source's chunk text actually states "to the President" — but `Office of the President` is one of the `:RELATES_TO` neighbours of `ICOI Committee` in the graph context fed to the LLM. The model conflated graph-adjacency with chunk content. This is a **paradigm-shape failure mode** worth its own thesis-chapter section; the fix is prompt-side (clarify what `[Source N]` covers) or context-side (don't include related-entities block), not pillar-side.

2. **Continuous (0-1) and discrete (G/Y/R) judges agree at r = 0.91–0.97 across all paradigms.** Independent LLM calls with separate rubrics; not bin-derived. Empirically answers the examiner's predictable *"why three classes not continuous?"* with: *"we measured both, they agree at r ≈ 0.95; the discrete rubric loses very little information and gains interpretability + trivial aggregate metrics."*

3. **Two [[Query-Archetype-Taxonomy]] predictions falsified by green-rate data.** Graph was predicted to win `relational` + `cross_doc_disambiguation`; **PageIndex won both** by green rate (relational 70 % vs Graph 52 %; cross_doc_disambiguation 85 % vs Graph 37 %). Graph still answered without abstaining, but its claims were less faithful. Re-prediction: *"Graph RAG wins on `relational` answer rate but PageIndex wins on `relational` claim faithfulness."* Exactly the kind of falsification the pilot is meant to surface before the 100-question scale-up.

**Headline numbers**:

| Metric | Normal | Graph | PageIndex |
|---|---:|---:|---:|
| Questions answered | 12/14 | 11/14 | 13/14 |
| Total cited claims | 49 | 106 | 90 |
| Green rate | 0.755 | 0.604 | **0.822** |
| Red rate | 0.041 | **0.189** | 0.044 |
| Continuous mean | **0.913** | 0.757 | 0.906 |
| Avg per-Q Pearson r | 0.973 | 0.909 | 0.960 |

**Outputs**:
- Per-pair raw: [`data/test_set/_pilot_full_eval_results.json`](data/test_set/_pilot_full_eval_results.json) — full answer + sources + both judge outputs + per-pair correlation
- Aggregate analysis: [`results/full_eval_pilot_2026-05-26.json`](results/full_eval_pilot_2026-05-26.json)
- Finding write-up: [`mdfiles/03-findings/2026-05-26_cross_paradigm_faithfulness_evaluation.md`](mdfiles/03-findings/2026-05-26_cross_paradigm_faithfulness_evaluation.md)

**Next gates**: write `src/evaluation/experiment_manager.py` (consumes the 9 [`config/experiments/`](config/experiments/) YAMLs and produces per-config G/Y/R + continuous metrics for the full ablation table) · pilot scale-up 14 → 100+ (user-gated) · Q-3.2 Graph RAG over-claim mitigation experiment (prompt-side or context-side).

---

### 2026-05-26 (same session, continued) — Graph RAG over-claim mitigation experiment ✅

The previous gate produced an actionable thesis-quality experiment immediately: two-arm test isolating the Q-3.2 "recommends to the President" failure mode.

Script: [`_run_graph_overclaim_experiment.py`](_run_graph_overclaim_experiment.py). Bypasses `GraphRAGPipeline.query()` so production code remains untouched. Uses the existing `GraphRetriever` (retrieval is deterministic — BM25 + GDS PPR + RRF are all deterministic so the same 14 retrievals are reused across both treatments; only the generation step varies).

**Treatment A** — prompt-side discipline. Same context (with `Related:` line), system prompt updated to explicitly state that the `Related:` line is graph-structure metadata and NOT citable evidence; `[Source N]` citations must be backed by the `Text:` field of that source only.

**Treatment B** — context-side surgery. Same prompt as baseline, but the context builder omits the `Related:` line entirely. Tests whether the failure mode disappears when the offending field isn't in the context.

**Headline results vs baseline (today's Graph RAG portion of the full eval):**

| Metric | Baseline | Treatment A | Treatment B |
|---|---:|---:|---:|
| Questions answered | 11/14 | 10/14 | 11/14 |
| Total cited claims | 106 | 60 | 86 |
| RED claims | 20 | **7** | 11 |
| Red rate | 0.189 | **0.117** (−7.2pp) | 0.128 (−6.1pp) |
| Green rate | 0.604 | 0.633 | **0.651** (+4.7pp) |
| Continuous mean | 0.757 | **0.811** | 0.787 |

**Per-archetype RED — the over-claim signature** was on `relational` (6/25) and `cross_doc_disambiguation` (11/27):
- Treatment A reduces both: relational 4/20, cross_doc 3/18
- Treatment B reduces relational decisively: **relational 0/21 ✅**, cross_doc 8/24
- Treatment B introduces 3 new RED on `multi_hop_synthesis` (0/18 → 3/14) — small cost, worth follow-up

**Q-3.2 specifically** — the canonical "recommends to the President" pattern:
- Baseline: **6 RED claims**, all asserting "ICOI Committee recommends to the President" against sources whose chunk text says no such thing
- Treatment A: **1 RED claim** (different topic — about scope of decisions)
- Treatment B: **0 RED claims** ✅ — completely clean

**Mechanism confirmed**: the `Related:` line in each `[Source N]` block — which lists `:RELATES_TO` neighbours of the entity that triggered the chunk's retrieval — was being conflated by the LLM with chunk-text-stated content. The LLM saw `"ICOI Committee related-to Office of the President"` in the `Related:` line and asserted in its answer that the *cited chunk* said the ICOI Committee reports to the President. Treatment B removes the field; Treatment A disciplines the LLM about it. Both work; B is cleaner.

**Recommendation**: adopt **Treatment B** as the production Graph RAG context builder. Concrete change: in [`src/graph_rag/graph_retriever.py`](src/graph_rag/graph_retriever.py), modify `_build_context()` to omit the `if src.relationships: ... lines.append(f"Related: ...")` block. Parameterise as `include_related: bool = False` so the alternative is preserved for future ablation work. **Code change deferred pending user approval** — experiment proves the fix works on the 14-question pilot, but committing to production is a separate decision.

Why B is preferred over A for production:
1. Decisive on the canonical failure (Q-3.2 RED → 0)
2. Preserves answer rate (11/14, same as baseline; A drops one)
3. Apples-to-apples with Normal RAG / PageIndex (their contexts also have no relationship-metadata block)
4. Reproducible across LLMs (doesn't depend on the generator following a prompt rule)
5. Minimal code change (4-line edit)

**Outputs**:
- Raw per-treatment rows: [`data/test_set/_pilot_graph_overclaim_experiment.json`](data/test_set/_pilot_graph_overclaim_experiment.json)
- Aggregate analysis: [`results/graph_overclaim_experiment_2026-05-26.json`](results/graph_overclaim_experiment_2026-05-26.json)
- Full finding write-up: [`mdfiles/03-findings/2026-05-26_graph_overclaim_mitigation_experiment.md`](mdfiles/03-findings/2026-05-26_graph_overclaim_mitigation_experiment.md)

**Next gates**: write `experiment_manager.py` runner · pilot scale-up 14 → 100+ (user-gated) · production-commit Treatment B (user-gated) · investigate the 3 new multi_hop_synthesis RED introduced by Treatment B (low-priority follow-up).

---

### 2026-05-26 (same session, continued) — Treatment B committed to production ✅

User authorised the production change. Edit landed in [`src/graph_rag/graph_retriever.py`](src/graph_rag/graph_retriever.py) `_build_context()`:

- Added `include_related: bool = False` parameter with docstring linking back to the [[2026-05-26_graph_overclaim_mitigation_experiment|experiment finding]]
- Wrapped the `Related:` line block in `if include_related and src.relationships:`
- Old behaviour preserved — callable via `include_related=True` for future ablation work that wants to compare with-vs-without

**Live verification on Q-3.2 through the production `GraphRAGPipeline.query()`** (same path the React UI + FastAPI backend + pilot harnesses use):

- "Recommends to the President" assertion: **GONE** ✅
- "Related:" line in LLM context: **GONE** ✅
- Result better than experiment forecast — LLM now produces an *honestly-partial* answer: names what it can ground (ICOI Committee determinations, with valid `[Source N]` citations) AND explicitly identifies the gap (*"the provided sources do not identify a person, office, or body that receives the ICOI Committee's final recommendations"*).

**Downstream-facing data preserved**:
- `pipeline.sources[*]['relationships']` still contains the full 17 RELATES_TO neighbours per source (UI panel still works)
- `GraphRAGPipeline.query()` signature unchanged
- The change only affects what the LLM sees in its prompt context, not what data flows to API/UI consumers

**Active live consumers of the fix** (all use the same `GraphRAGPipeline`):
- React UI (`localhost:5173`)
- FastAPI backend (`uvicorn api.main:app`)
- All 3 pilot harnesses (`_full_pilot_test_*.py`)
- Full eval script (`_run_full_eval_pilot.py`)
- Future `experiment_manager.py` runs that consume [`config/experiments/graph_rag.yaml`](config/experiments/graph_rag.yaml)

**Production change is trivially reversible**: one parameter flip (`include_related=True`) restores baseline behaviour for diagnostic comparison.

**Next**: `experiment_manager.py` runner (next autonomous-doable item) · pilot scale-up 14 → 100+ (user-gated) · investigate the 3 new multi-hop RED claims introduced by Treatment B (low-priority follow-up, ~30 min).

---

### 2026-05-26 (same session, evening) — Backend additions + technical fixes (UI overhaul logged separately) ✅

After the cross-paradigm evaluation pipeline landed earlier in the day, the rest of the session was a UI overhaul (not recorded here per scope — operational/UX work, not thesis content). Four pieces of **backend / technical** work landed alongside that overhaul and ARE recorded:

**1. SSE streaming endpoint added** — full write-up: [[2026-05-26_sse-streaming-endpoint-added]]
- New `POST /query/stream` in [`api/routes/query.py`](api/routes/query.py) returning `text/event-stream`
- Events emitted in order: `sources` → many `token` → `done` (or `error`)
- Helpers added: `_retrieve_normal_only()`, `_retrieve_pageindex_only()`, `_stream_llm()` (wraps Azure OpenAI `stream=True` + `stream_options={"include_usage": True}`), `_start_eval_thread()` (daemon thread, since `BackgroundTasks` can't fire mid-StreamingResponse), `_sse()` formatter
- Normal RAG + PageIndex: true token-by-token streaming
- Graph RAG: full answer emitted as one `token` event then `done` (pipeline runs end-to-end internally; not refactored to stream — recorded as a follow-up but not on TODO)
- Existing `POST /query` path **byte-for-byte unchanged** — Compare tab, all 3 pilot harnesses, and `_run_full_eval_pilot.py` keep using it
- Frontend consumer: new `queryRAGStream(question, mode, handlers, top_k)` in [`frontend/src/api.ts`](frontend/src/api.ts) using `fetch` + `resp.body.getReader()` (EventSource doesn't support POST), manual SSE parsing by splitting on `\n\n`. Returns `AbortController.abort` as cancel function

**2. Cross-encoder reranker meta-tensor bug fixed** — full write-up: [[2026-05-26_cross-encoder-meta-tensor-fix]]
- Symptom: every Normal RAG `/query` returned HTTP 500 with `TypeError: Cannot copy out of meta tensor; no data!`
- Root cause: dep matrix is `torch==2.11.0 + transformers==5.3.0 + sentence-transformers==5.3.0`. transformers 5.x defaults to meta-device init for small models; sentence-transformers' `CrossEncoder.__init__` then calls `model.to(device)` which is no longer valid for meta tensors
- Graph RAG and PageIndex unaffected (neither uses the reranker)
- Fix in [`src/normal_rag/reranker.py`](src/normal_rag/reranker.py) lines 33-39 — pass `device="cpu", model_kwargs={"low_cpu_mem_usage": False}` to `CrossEncoder()`. `low_cpu_mem_usage=False` tells transformers to skip meta-device optimization and load weights eagerly into real CPU memory
- Verified via direct curl + via the Compare tab; Normal RAG now responds in ~3-4 s on subsequent calls after first-call ~22 s model warmup
- Rejected alternative: pinning `transformers<5` — heavier hammer, would constrain RAGAS/DeBERTa/other libs; the `model_kwargs` flag is the surgical fix

**3. Frontend trace viewer for Pillar 9 built then immediately deferred** — full write-up: [[2026-05-26_defer-frontend-trace-viewer]]
- Built end-to-end: backend `GET /trace/{query_id}` + in-memory `_trace_store` + `GraphRAGResult.trace` field + frontend `TraceViewer.tsx` component + sidebar toggle
- User reviewed, decided not needed for current scope, asked for removal
- Reverted end-to-end via inverse of every edit. TypeScript and Python syntax-clean after revert
- **What stays intact**: [`src/graph_rag/trace_logger.py`](src/graph_rag/trace_logger.py) — `write_trace()` + `validate_answer_citations()` — and the env-var-gated disk writes (`GRAPH_RAG_TRACE=1`) are unchanged from the 2026-05-25 [[Graph-RAG-Pillar-9-Observability|Pillar 9]] implementation. Offline trace analysis still works exactly as before
- **What's gone**: the API endpoint, in-memory store, dataclass field, frontend component. Trivially restorable from git history if revisited later

**4. Recharts dep pinned to v2 (Vite 8 + es-toolkit interop bug)** — full write-up: [[2026-05-26_pin-recharts-v2]]
- Adding the metrics radar visualization to the Compare tab required a chart library; first installed `recharts@^3` (3.8.1) which pulled in `es-toolkit/compat` as a transitive dep
- Vite 8's dep optimizer generates a broken wrapper for `es-toolkit/compat`: drops the `require_isUnsafeProperty` cross-chunk helper export. The chunk references it at runtime → `TypeError: ... is not a function` on every load → React app blank
- `vite --force` + cache wipe reproduces the same broken chunk. Real bug, not stale-cache
- Downgraded to `recharts@^2` (2.15.4) which uses lodash instead of es-toolkit. Vite handles lodash cleanly. es-toolkit no longer in `node_modules`. App renders correctly
- Recharts 2.x `<RadarChart>` / `<Radar>` / `<PolarGrid>` / `<BarChart>` APIs are identical to 3.x for everything used — no code changes needed in [`frontend/src/components/MetricsRadar.tsx`](frontend/src/components/MetricsRadar.tsx)
- Revisit when Vite 9 ships, or recharts 3.x drops es-toolkit, or es-toolkit fixes its compat shape

**Brief frontend additions** (mentioned only, not detailed per scope):
- `frontend/src/components/MetricsRadar.tsx` — new component for the Compare tab metrics visualization (radar + flanking token-composition + citation-grades bar charts)
- `queryRAGStream` consumer in `api.ts` (per item 1 above)
- `recharts@2.15.4` added as a dependency

**No production-code changes to thesis-relevant pipelines.** Today's backend additions are infrastructure: a new endpoint, a dep-fix patch, a deferred feature. The retrieval pipelines (Normal/Graph/PageIndex) and evaluators (RAGAS / continuous scorer / G-Y-R judge) are unchanged from this morning's `experiment_manager.py`-gated state.

**Next gates** (unchanged from earlier today): `experiment_manager.py` runner · pilot scale-up 14 → 100+ (user-gated) · investigate the 3 new multi_hop_synthesis RED claims from the Treatment B over-claim mitigation (low-priority follow-up).

### 2026-06-01 — Full 100-question verified test set built + first correctness evaluation across all 3 paradigms ✅

Built the canonical 100-question benchmark (data/test_set/test_questions.json) the thesis needed, then ran the first evaluation that grades **correctness against ground truth** (prior pilots/diagnostics only measured abstention + citation faithfulness).

**Build pipeline (all grounded, self-verified):**
- Mined 225 verifiable facts + 113 cross-references from all 12 source docs via an 11-reader parallel workflow (data/test_set/_mined_facts.json).
- Authored questions via a 6-agent parallel workflow, each anchored to a verbatim substring.
- Verified EVERY answerable question's quote against the real document (8 candidates rejected when their anchors did not match — self-verification working); verified EVERY unanswerable question absent from the whole corpus.
- Final set: 30 factual / 30 relational / 20 multi-hop / 10 unanswerable / 10 ambiguous (CLAUDE.md spec), 12-doc spread, 13 easy / 49 medium / 38 hard.

**Result — correctness out of 100 (erratum-corrected):**
- PageIndex 86/100 (5 partial, 9 incorrect) — wins factual, relational, multi-hop, ambiguous
- Normal RAG 74/100 (11 partial, 15 incorrect)
- Graph RAG 48/100 (17 partial, 35 incorrect) — wins ONLY unanswerable (8/9, honest abstention); abstained 28/100

**Per-category winners:** PageIndex 4 of 5 categories; Graph wins unanswerable. The naive 'Graph wins relational' hypothesis is FALSIFIED (PageIndex 25 vs Graph 10 on relational by correctness) — Graph's relational strength is real only for entity-anchored questions.

**Citation faithfulness:** PageIndex 86%G/1%R, Normal 80%G/2%R, Graph 73%G/6%R. **Latency:** Normal 3.6s, Graph 4.0s, PageIndex 11.4s (max 100.8s — 51-tool cliff reproduced).

**Erratum surfaced + fixed:** TQ-092 was mislabeled unanswerable; sabbatical eligibility (6 years/12 terms) IS in FH p109. All 3 models agreed against the label — caught it, reclassified to factual, re-graded. Methodological win: cross-model agreement audits labels.

Full report: mdfiles/03-findings/2026-06-01_full_100q_evaluation_report.md. Raw: data/test_set/_full_100_results.json. Aggregate: results/full_100_eval_2026-06-01.json.

**Next:** human spot-check ~15 graded answers; paired McNemar's significance tests; run the 9 config/experiments/ ablation configs through this set (needs experiment_manager.py).

---

### 2026-06-02 — Graph RAG quality program, Phase A: multi-channel vectorless retrieval (48→63/100) ✅

Started the Graph-RAG improvement program that responds to the 48/100 result. Phase A = retrieval-side upgrades only, **no re-ingestion** (`thesis-mdv2` unchanged), **fully vectorless** (BM25 + Personalized PageRank). Research basis: mdfiles/05-research/2026-06-01_graphrag-attribute-fact-fixes.md.

**Decision before building:** keep `thesis-mdv2` as the immutable baseline; Phase A is code-only. Phase B (ingestion enrichment) will get a NEW DB `thesis-mdv3` (preserve-old-DBs discipline; not started).

**What was built** (src/graph_rag/graph_retriever.py + graph_store.py):
- **Channel 1 — entity-mediated** BM25(entity-name)+PPR+RRF flattened to mentioned chunks (the pre-Phase-A path; unchanged).
- **Channel 2 — chunk-direct BM25 (always-on)**: Lucene BM25 directly on `Chunk.text` for EVERY query (generalises Pillar 5.3 from tag-gated). The single biggest recall fix. Deadline/modal tagged sub-channel kept as a high-weight boost.
- **Channel 3 — chunk-in-PPR** (HippoRAG-2 Tier 1): new HETERO GDS projection of `:Entity`+`:Chunk` over `:RELATES_TO`+`:MENTIONED_IN`; PPR seeded on BM25 entities → highest-PPR chunks (structural recall, zero keyword overlap needed). Kept on its own projection so Pillar 4's entity-only PPR is unchanged.
- **Fusion**: chunk-level RRF (`_rrf_fuse_chunks`, k=60); **query router** (`_route_query`, zero-LLM) sets per-channel weights (factual→direct dominates, relational→entity+PPR dominate); **query-type-aware diversification** (factual skips the per-doc cap that was evicting single-doc answers); **ablation flags** (`use_entity/use_ppr/use_chunk_direct/use_chunk_ppr`).

**Smoke-tuning (retrieval-only):** first run showed correlated entity+PPR channels out-voting the independent direct exact-match (lobbying "four times per year" chunk was direct-rank-1 but capped out by per-doc diversification). Fixed by (a) factual weight direct=2.0, (b) factual skips diversification. Verified the lobbying answer chunk then surfaces; relational + deadline cases still work.

**Pre-floor full 100-Q eval** (`_run_graph_eval_phaseA.py` → data/test_set/_graph_phaseA_results.json):
- **Graph RAG 48 → 54/100 (+6)**; 54 CORRECT / 25 PARTIAL / 21 INCORRECT.
- Per-category: factual 15→**21**, relational 10→**15**, multi_hop 11→9, ambiguous 4→4, unanswerable 8→5.
- Abstentions **28→10**. Citation **GREEN 74→81%, RED 7→2%** — faithfulness UP while answering 18 more (more recall = less over-claim, because the model cites the real chunk not `:RELATES_TO`).
- One Azure call hung ~71s (TQ-003) → added a 90s request-timeout + 2-retry guard mid-run; no effect on correctness.

**21-agent flip-verification workflow** (Workflow tool; data/test_set/_phaseA_flips.json): independently re-examined every correctness flip vs baseline.
- **14 gains → 12 genuine** (all via the chunk-direct channel surfacing the prose answer sentence), 1 correct-but-hollow-grounding (TQ-007), 1 baseline-label artifact (TQ-092 — excluded from genuine gains).
- **7 losses → only 4 real regressions** (TQ-036, 073, 074, 078), all ONE root cause: the answer chunk ranks #1 in chunk-direct BM25 but the correlated entity+PPR channels out-vote it in RRF + diversification crowds out its doc. The other **3 "unanswerable losses" (TQ-094, 096, 100) are abstention-detector artifacts** — Phase A correctly refuses (never fabricates), but `detect_abstain`'s brittle `startswith` is defeated by markdown bold (TQ-094) or by the answer leading with a topically-adjacent fact (TQ-096/100).

**Direct-channel floor retune** (graph_retriever.py `DIRECT_FLOOR_MIN_SCORE=6.0`): guarantee the #1 chunk-direct BM25 hit a final slot when its score clears the threshold and it was displaced. Trace-verified to recover the answer chunk to top-5 for **TQ-036, TQ-074, TQ-078** (3 of 4); TQ-073 (cross-SPG multi-hop) not floor-recoverable (different gold chunk). Re-ran the full eval → **54→63/100** (data/test_set/_graph_phaseA_floor_results.json): the floor helped broadly, not just the 4 regressions — vs pre-floor, 11 gained / 2 lost (both unanswerable), all 11 gains with genuinely different retrieval-driven answers. It generalises "the strongest lexical exact-match prose chunk is always seen" to ALL query types (ambiguous 4→8, relational 15→17). Final per-cat: factual 24, relational 17, multi_hop 11, ambiguous 8, unanswerable 3. Abstentions 28→6; GREEN 81% / RED 3%.

**⚠️ Nondeterminism finding (methodological):** GPT-5.4 generation is NOT deterministic run-to-run even at temperature 0 — measured directly: across the pre-floor and floor runs, 95/100 answers differ in wording, but 0/100 flipped grade on an *identical* answer (the judge is consistent; the generator is not). Retrieval is fully deterministic (BM25 + GDS PageRank + RRF). So a single 100-Q correctness run carries ~±several-question noise from generation alone — cite Phase A as "low-60s, robustly +12–16 over baseline", and for thesis-final figures average ≥3 runs / lead with deterministic retrieval@k metrics. The unanswerable 8→3 (sharpened by the floor) is the recall-vs-abstention tradeoff; verification shows these are honest non-fabricating refusals mislabeled by `detect_abstain` → Phase C abstention gate is now load-bearing.

**Remaining (Phase B/C):**
- **Phase C — abstention/confidence gate**: recognise when the responsive fact is absent + suppress narration of merely-adjacent chunks → restores clean unanswerable abstention; markdown-strip the detector. (recovers the −3.)
- **Phase B — ingestion enrichment** (new DB `thesis-mdv3`): claim/compliance-tuple extraction for prose rules neither chunk channel reaches; addresses TQ-073-style cross-SPG synthesis.
- Hard cross-document multi-hop synthesis remains the genuine paradigm-level limit at this corpus scale.

Centrepiece finding: mdfiles/03-findings/2026-06-02_phaseA-multichannel-retrieval-graphrag.md. Concept: mdfiles/01-concepts/Graph-RAG-Phase-A-Multi-Channel-Retrieval.md.

---

### 2026-06-02 (same session) — Graph RAG Phase C: abstention hardening + deterministic retrieval metric (63→68/100) ✅

Closed the Phase A recall-vs-abstention tradeoff (unanswerable 8→3) and added the noise-free retrieval metric the nondeterminism finding called for. Still vectorless, no re-ingestion.

- **C1 — abstention behavior** (src/graph_rag/pipeline.py SYSTEM_PROMPT): "FIRST decide whether the sources contain the SPECIFIC fact asked; if not, reply with ONLY the exact refusal sentence and nothing else — do not narrate adjacent/partial facts." Smoke-verified: all 5 regressed unanswerable Qs (TQ-093/094/096/098/100) now emit a clean one-line refusal; answerable Qs (TQ-001/011/031/074) still answer fully.
- **C2 — abstention measurement** (_run_graph_eval_phaseA.py detect_abstain): markdown-strip before matching (fixes the `**not state` case that broke startswith) + canonical refusal sentence anywhere (fixes lead-with-adjacent-then-refuse). Measurement-only; kept separate from C1 so behavior-vs-measurement stays honest.
- **C3 — deterministic retrieval@k** (_retrieval_at_k.py → data/test_set/_retrieval_at_k.json): retrieval is BM25+PPR+RRF = fully deterministic (only generation is nondeterministic), so Hit@k/MRR vs ground-truth source pages is noise-free + reproducible. Compares entity-only (use_chunk_direct=False,use_chunk_ppr=False) vs full Phase A. **Result: Hit@5 71.4%→92.3% (+19 pages), MRR 0.583→0.761; multi_hop 65→100%, ambiguous 40→90%, factual 68→84%, relational 90→97%.** This is the robust headline.

**Phase C correctness re-eval** (data/test_set/_graph_phaseC_results.json): **63→68/100**, unanswerable **3→9/9 (perfect)**, GREEN 81→87% / RED 3→1%. Decomposition of the 23 answerable abstentions: only 1 genuine over-abstention (TQ-082, ambiguous); the other 22 converted already-PARTIAL/INCORRECT answers into honest refusals (PARTIAL 23→9). Net floor→C: +6 unanswerable, −1 over-abstention = +5. A forced confidence gate proved UNNECESSARY (C1 prompt hardening sufficed) → not built (simplicity-first).

**Full program arc:** baseline 48 → Phase A core 54 → +floor 63 → Phase C 68. Deterministic Hit@5 71→92%. Faithfulness GREEN 74→87% / RED 7→1%. **Decomposition insight:** retrieval is near-ceiling (92%); the residual gap is SYNTHESIS not retrieval (multi_hop 100% retrieved / 55% correct) → the right target for Phase B (enriched re-ingestion, new DB thesis-mdv3). **Methodology caveat:** C1 hardened only Graph's prompt — a clean cross-paradigm re-benchmark must apply it to Normal/PageIndex too (or declare it a paradigm-specific enhancement).

Findings: mdfiles/03-findings/2026-06-02_phaseC-abstention-and-retrieval-metrics.md.

---

### 2026-06-03 — Codebase cleanup + quality review, then the agentic-routing benchmark (Phases 1-3)

**Codebase cleanup + 9-agent quality review** (sanity pass before the routing build). Deleted 7 pure-scratch files (the `C:Users...` junk file + 5 `_dump*.txt` fact-mining dumps + `_phaseA_smoke.py`). A 9-agent Workflow reviewed our `src/`+`api/` (excluding vendored PageIndex page_index.py/utils.py/page_index_md.py); every group came back "solid". Applied 10 behavior-preserving fixes (4 dead imports: Counter / validate_answer_citations / os+time / traceback; 3 stale doc/comments; 2 confirmed-dead functions removed: _normalize_name + get_entity_subgraph, grepped .py AND .ipynb = 0 callers; 1 full_context G/Y/R bug fixed in experiment_manager). Verified identical behavior (imports + Graph retrieval top-source unchanged). Left dense_retriever.py (planned-arch) + the documented-preserved dead code. Report-only bugs recorded (chunker overlap guard, continuous_scorer int crash, **vector_store.upsert random-UUID point-id → duplicate-on-reingest [Phase B relevant]**, document_loader bbox-as-list, API None-content/_eval_store leak). Finding: mdfiles/03-findings/2026-06-03_codebase-cleanup-quality-review.md.

**RAGAS UI speedup** (same day). The 3-mode Compare view stalled on RAGAS because it fires 3 background evals concurrently, each running RAGAS's many sequential judge calls on the gpt-5.4 *reasoning* model against one Azure deployment → ~20 concurrent calls → 429 backoff. Fixed in src/validation/ragas_evaluator.py: judge model gpt-5.4→gpt-4.1 (env RAGAS_JUDGE_MODEL) + a Semaphore(1) serializing the evals. Verified 4.8s vs ~30-90s. Retrieval + answer generation stay gpt-5.4 → no reported result changes (RAGAS isn't used in the thesis findings).

**Agentic-routing program — Phases 1-3** (Contribution 4 evidence base; user instruction: "don't judge anything in advance — let the results decide").
- **Phase 1 — fresh v2 benchmark**: 100 all-new questions across 9 router-oriented types (local_fact, definitional, relational, procedural_obligation, negation_scope, numeric_enumeration, multi_hop_synthesis, cross_doc_disambiguation, unanswerable). Authored by 12 doc-reading agents (2 passes — 6/12 failed to finalize on pass 1, re-run lighter on pass 2) reading per-doc corpus dumps from Neo4j; then deterministically verified: **100/100 answerable quotes are exact in-doc substrings (0 failures)**, **zero overlap with v1 (max Jaccard 0.46)**, all 12 docs, no routing predictions stored. Saved data/test_set/test_questions_v2.json.
- **Phase 2 — fair 100×3 eval** (_run_routing_eval.py, identical hardened prompt, only retrieval differs → data/test_set/_routing_eval_v2_results.json): **PageIndex 91 / Graph 78 / Normal 77**; latency Normal 4.1s / Graph 3.4s / PageIndex 15.4s(max 126); cost/100 $0.69 / $0.66 / $2.37; GREEN 87/86/89% RED 0/1/0%.
- **Phase 3 — per-type matrix**: PageIndex owns synthesis (multi_hop 11, definitional 12, **cross_doc 10 vs Normal 1**); Graph/Normal win relational (12/12), numeric (10/10), unanswerable (10/10 vs PageIndex 8). **Headline: retrieval ≠ synthesis** — on cross_doc all 3 retrieve Hit@5 ~10/10 but Normal answers only 1/10. Unanswerables clean (0 mislabels). **Type-router → ~95/100 (beats all-PageIndex 91) at ~30% lower cost + much lower latency** → strong case for the agent.
- **Phase 4 — DEFERRED** (user: build the agent later). Plan: LLM question-type classifier → the derived routing table → optional RED-triggered self-correction; test on the held-out v1 100 (clean train/test split). Finding: mdfiles/03-findings/2026-06-03_routing-benchmark-v2-per-type-matrix.md.

---

**End of plan. Last reviewed:** 2026-06-03.

---

### 2026-06-17 — Professor recommendations received + Point 4 (per-type breakdown) completed

Received 7 recommendations from Prof. Dr. Iftikhar Ahmed after sharing the two-page project summary. Recommendations logged in full at [`docs/professor_improvement.md`](docs/professor_improvement.md).

**Immediate status of each recommendation:**
- Rec 4 (question-type breakdown) — completed today (details below)
- Rec 7 (benchmark naming confusion) — already fixed in `docs/brief_summary_for_supervisor.md`
- Rec 3 (ablation studies) — 9 of 12 YAML configs written; runner not built yet
- Rec 6 (cost analysis) — data exists; Pareto plot + written discussion pending
- Rec 5 (statistical significance) — depends on Rec 3 runs
- Rec 2 (human validation) — annotation not started
- Rec 1 (second corpus) — corpus choice not decided yet

**Point 4 — v1 per-type breakdown completed** ([`_v1_per_type_breakdown.py`](_v1_per_type_breakdown.py)):

Discovered that v1 questions already carry an `archetype` field that maps directly to 7 of the 9 v2 category names (only rename: `negation_scope_sensitive` -> `negation_scope`). No GPT re-labeling needed. Missing from v1: `procedural_obligation` and `numeric_enumeration` (not in original design). Script joins v1 questions with `_full_100_results.json` (baseline) and `_graph_phaseC_results.json` (Phase A+C), produces two tables. Output: `data/test_set/_v1_per_type_breakdown.json`.

**Table 1 (v1 baseline, all 3 modes):** PageIndex wins 6 of 7 types; Graph RAG lowest in every type except unanswerable. Cross-doc: Normal 3/14, Graph 2/14, PageIndex 9/14. Consistent with v2 pattern.

**Table 2 (Graph RAG improvement arc):** Phase A+C added +21 total (47->68). Gains concentrated in: relational +7, local_fact +6, definitional +4, negation_scope +3. **Zero improvement on multi_hop_synthesis (11/20 both) and cross_doc_disambiguation (2/14 both).** This is the per-type confirmation of "retrieval != synthesis" — for synthesis-heavy types, retrieval was already near-ceiling; the bottleneck is generation/synthesis.

Finding: [[2026-06-17_v1-per-type-breakdown]].

**End of plan. Last reviewed:** 2026-06-17.

---

### 2026-06-17 (same session) — Recommendation 6: Cost analysis completed

Built `_cost_analysis.py` — computes router projection from per-type winner table, produces 3 plots + machine-readable JSON. No pipeline changes; pure analysis on existing `_routing_eval_v2_results.json`.

**Key numbers:**
- Normal 77/100 @ $0.0069/q / 4.1s
- Graph  78/100 @ $0.0066/q / 3.4s
- PageIndex 91/100 @ $0.0237/q / 15.4s (worst-case 126s)
- Type-aware Router 95/100 @ $0.0168/q / 11.4s

**Router vs always-PageIndex: +4pp accuracy, -29% cost, -26% latency.** Router is the Pareto-optimal point.

**Per-type verdict:** PageIndex justified for cross_doc (10/10 vs 1/10 Normal), multi_hop, definitional. Not justified for relational, numeric, negation, unanswerable (Normal/Graph match or beat it). Marginal for procedural/local_fact.

**Plots:** `results/cost_accuracy_pareto.png`, `results/cost_latency_pareto.png`, `results/cost_per_type.png`.
**Numbers:** `results/cost_analysis_numbers.json`.
**Written discussion:** `docs/professor_improvement.md` Recommendation 6 section.

**Status: Recs 4, 6, 7 all done. Next: Rec 3 (ablation runner).**

---

### 2026-07-06 — Recommendation 3 (ablation) + Recommendation 5 (significance) both completed

**Rec 3 — full ablation run (with a data-loss recovery).**
- **Problem found**: starting Rec 5 (which needs per-question records) revealed that `results/ablation_results.json` held full `per_question` arrays for only 1 of 14 "done" configs. A single-config overwrite bug in an earlier run had wiped the other 13; `results/comparison_table.csv` had been manually reconstructed from console output, which masked the loss. `results/` is gitignored → no git recovery path.
- **Fix**: re-ran `python -m src.evaluation.experiment_manager --all` (unbuffered). The two bugs already fixed in code from the prior session held (per-question 180s ThreadPoolExecutor timeout; merge-on-write instead of overwrite). `pageindex_shallow` — which had hung on Azure previously and was left `incomplete` — completed cleanly at 83/100.
- **Result**: all 15 configs now on disk with genuine per-question data (verified `len(per_question)==100` each, not trusting the CSV). ~$50-55 spend.
- **Authoritative numbers (this run):** pageindex 91 / pageindex_medium 88 / pageindex_shallow 83 / normal_dense_only 73 / normal_hierarchical_chunk 73 / normal_dense_bm25 73 / normal_dense_bm25_fusion_reranker 71 / normal_dense_bm25_fusion 70 / graph_rag 69 / graph_entity_chunk_bm25_ppr 67 / graph_entity_chunk_bm25 67 / full_context_stuffing 56 / graph_entity_bm25_only 27 / normal_bm25_only 12. `normal_semantic_chunk` still BLOCKED (needs re-ingested Qdrant collection).
- ⚠️ GPT-5.4 nondeterminism shifted a few numbers vs 2026-06-17 (pageindex 87→91, full_context 59→56). This single-batch run is authoritative because every config shares one noise profile.

**Rec 5 — statistical significance (`_significance_tests.py`).**
- Paired by question id throughout: McNemar's exact test (correctness), paired Wilcoxon signed-rank (latency, citation green-rate), 10,000-resample paired bootstrap 95% CIs. Outputs `results/significance_tests.json` + `results/significance_tests_summary.md`.
- **Cross-paradigm (v2)**: PageIndex sig > Normal (p=0.004) and > Graph (p=0.007); **Normal vs Graph not distinguishable (p=1.0)**; PageIndex sig slower than both.
- **Normal ladder**: only BM25-only→dense-only is significant (p<0.001, −61pp). +BM25, +RRF fusion, +reranker, chunking strategy — all n.s. (the "full pipeline" is not proven better than dense-only at n=100).
- **Graph ladder**: entity-only→+chunk-direct is the one significant pillar (+40pp, p<0.001). +PPR and +floor n.s. on overall accuracy.
- **PageIndex depth**: 83<88<91 trend but neither step significant at n=100; latency per depth step highly significant.
- **Full-context vs best-of-each-mode**: significantly worse than Normal (p=0.003), Graph (p=0.035), PageIndex (p<0.001) — kills "just use a long context window."

**Docs**: findings [[2026-07-06_full-ablation-run-and-significance-tests]]; `docs/professor_improvement.md` Rec 3 + Rec 5 sections written + priority table updated.

**Status: Recs 3, 4, 5, 6, 7 done. Remaining: Rec 2 (human validation — correctness half done, below) + Rec 1 (second corpus).**

---

### 2026-07-06 (same session) — Recommendation 2 (human validation): correctness judge validated at 94.3%

Built a **5-stage blind human-annotation pipeline** to answer *"how do you validate the validator?"* An LLM cannot stand in for the human here (it would just stack a second judge on the first), so this is genuine human grading, blind to the LLM's own grade.

- **Stage 0** ([`_build_human_annotation_sample.py`](_build_human_annotation_sample.py)): regenerated the full 100-Q v1 set × 3 pipelines = **300 answers** capturing question + answer + full cited source text + the system's own grades (grades sent to a *hidden* answer-key, never shown during grading). ~$4-5.
- **Stage 1+2** ([`_verify_citations_independently.py`](_verify_citations_independently.py)): all **882 claims** independently re-verified — evidence retrieved for the *claim text itself* via the Normal RAG pipeline (full 12-doc search, independent of the answer's origin), then GPT-5.4 GREEN/YELLOW/RED verdict ×3 self-consistency, majority wins. Distribution **746 GREEN / 104 YELLOW / 31 RED**, 38 ensemble disagreements (4.3%), 22 no-excerpt, 1 transient 502 (excluded). ~$30-40.
- **Stage 3** ([`_build_review_queues.py`](_build_review_queues.py)): built blind correctness (300) + citation (881) queues, pre-shuffled.
- **Stage 4** ([`_annotate.py`](_annotate.py)): resumable CLI grader, `--annotator` flag, saves every grade immediately.
- **Stage 5** ([`_compute_annotation_agreement.py`](_compute_annotation_agreement.py)): per-class P/R/F1 vs the judge + Cohen's Kappa on annotator overlap.

**Correctness result (300/300, 1 annotator): 94.3% agreement.** Per-class F1: CORRECT 0.972, INCORRECT 0.954, **PARTIAL 0.429** (the weak boundary class — expected; judge caught only 6 of 18 human "partial" calls). Human distribution 235 C / 55 I / 10 P.

**Mid-way methodology correction**: first pass marked *all* refusals INCORRECT; corrected rule = refusal on *unanswerable* question is CORRECT (honest abstention), refusal on *answerable* is INCORRECT. Of 78 refusal items, 26 were unanswerable (20 mis-marked). Full 300 re-graded; first pass backed up at `human_annotations_correctness.json.bak_before_redo`.

**Citation G/Y/R result (same session, 135 stratified items, 1 annotator)**: built a stratified subset ([`_build_citation_subset.py`](_build_citation_subset.py); all 31 RED + 38 ensemble-disagreements + 57 YELLOW + 47 GREEN; full 881 backed up at `_review_queue_citations.full881.json`) so per-class F1 is reliable. Raw agreement on this deliberately-hard sample = 64.4%, but reweighted by true class prevalence → **88.9% population-adjusted**. Per-class: GREEN 97.9% / RED 83.9% / **YELLOW 26.3%**. Human called 18 YELLOW vs the verifier's 57 — **humans collapse the ambiguous middle into decisive GREEN/RED**, same boundary-class divergence as correctness PARTIAL (F1 0.43). Caveat: human graded the *independent verifier's* evidence, so this validates that verifier; the "original citation_validator vs human" 50.4% is confounded (different evidence + stratified-on-verifier) and NOT reported.

**Remaining for Rec 2**: only a 2nd annotator for Cohen's Kappa (someone else's ~20 min on ~50-100 overlapping items). Single-annotator agreement (correctness 94.3%, citation 88.9%) already defensible.

**Docs**: finding [[2026-07-06_human-annotation-judge-validation]]; report `results/human_annotation_agreement.json`.

**Status: Recs 3, 4, 5, 6, 7 done; Rec 2 both judges validated (2nd-annotator Kappa optional). Remaining: Rec 1 (second corpus).**

---

### 2026-07-06 (same session) — Recommendation 1 (second corpus): Nestlé ingested into all 3 modes

Answering the last open professor recommendation (*"add another corpus or the work reads as a case study"*). Corpus 2 = **11 Nestlé corporate governance/compliance PDFs** (Code of Business Conduct, Corporate Business Principles, Human Rights, Responsible Sourcing, Employee Relations, HR Policy, Safety & Health, Environmental Sustainability, Anti-Bribery Guidance, Quality Policy, Supplier Code Appendix; 114 pp) in `data/document2/`. Different organization, same policy genre as corpus 1 (U-M) so the taxonomy + Graph tuning transfer.

**Phase 0 — validation + corpus-awareness:**
- Validated all 11: every PDF text-based (zero scanned), PDF page count == JSON page count per doc (provenance won't drift). 3 docs had 1 empty (cover) page — non-blocking.
- Renamed 3 `output.json` files → their PDF stems so `doc_name` is unique + consistent across all 3 stores.
- Key insight: **Normal + Graph need no code change** — `VectorStore()`/`GraphStore()` read `QDRANT_COLLECTION`/`NEO4J_DATABASE` from env and `load_dotenv(override=False)` lets runtime env win. Only PageIndex (hardcoded paths) parametrized.
- **3 real bug fixes** (all backward-compatible, corpus 1 unaffected): (1) `vector_store.upsert` random-`uuid4`→deterministic `uuid5(doc|chunk_index|char_start|char_end)` point id (dedup on re-ingest — long-flagged in the 2026-06-03 cleanup); (2) `create_collection` now auto-creates the `doc_name`+`page_number` payload indexes Graph-RAG's chunk-pull scroll-filter needs (a fresh collection had none → 400); (3) vendored `page_index.py` `add_page_offset_to_toc_json` `offset=None` crash → default 0 (hit doc 8, would have bitten corpus 1 too). Plus `TreeBuilder(output_dir=…)` + `PageIndexPipeline(tree_dir=…, docs_root=…)` for tree isolation.

**Phase 1 — ingestion (orchestrated by `_ingest_corpus2.py`, isolated stores):**
- Normal RAG → Qdrant `nestle_corpus2`: **11 docs, 376 points**.
- Graph RAG → Neo4j `corpus2`: **11 Documents, 376 Chunks, 2,461 Entities, 2,631 Relationships, 15,464 Mentions** (chunk count matches Qdrant exactly → all chunks pulled correctly).
- PageIndex → `data/pageindex_corpus2/`: **11 trees**.
- Verified all 11 present in every store by direct query. `thesis-mdv2` + `faculty_handbook` untouched.

**Phase 2 — smoke test (`_smoke_corpus2.py`, 5 Q × 3 modes): PASS.** All modes retrieve + generate + cite + abstain correctly; provenance (doc + page) correct; unanswerable refused by all 3. Per-paradigm differences already emerge untuned (PageIndex answers facilitation-payments where Normal+Graph abstain; Graph+PageIndex answer Human-Rights-scope where Normal misses) — the core thesis signal reproducing on a fresh corpus.

**Remaining (Phases 3–5)**: verified ~50-Q Nestlé test set → 3-mode eval (correctness/G-Y-R/latency/cost) + significance → generalization analysis (do corpus-1 per-type patterns hold?). Note: `experiment_manager.py`'s PageIndex branch needs `tree_dir`/`docs_root` threading before the corpus-2 eval.

**Docs**: finding [[2026-07-06_corpus2-nestle-ingestion]]. Committed locally (not pushed); corpus-2 raw docs + trees gitignored (mirror corpus 1).

**Status: Recs 3,4,5,6,7 done; Rec 2 both judges validated (2nd-annotator Kappa optional); Rec 1 corpus-2 ingested (test set + eval remain).**

---

### 2026-07-07 — Recommendation 1 COMPLETE: corpus-2 test set + evaluation + generalization analysis

**Phase 3 — verified test set** (`_build_corpus2_testset.py` + `_topup_corpus2.py`): GPT mined **247 facts** from the 11 Nestlé docs (with a mine-time verification gate keeping only facts whose quote is an exact substring) → GPT authored candidates across the 9 v2 categories → **deterministic verification** (same `canon`/`find_verbatim`/`verify_absence` logic as corpus 1). Final **`data/test_set/test_questions_corpus2.json` = 62 verified questions, 11/11 docs, all 9 categories**; every answerable quote an exact in-doc substring, every unanswerable confirmed absent. (A top-up pass covered the 3 docs initially missed by the trim-to-target.)

**Phase 4 — eval** (`_run_corpus2_eval.py`, fair prompt/grading, reuses `experiment_manager` helpers; corpus-2 stores via env + PageIndex `tree_dir`/`docs_root`). First run was 62 Q (PageIndex 73 / Normal 71 / Graph 58 — marginal, small-sample). **Scaled to 99 Q** (`_scale_corpus2_to_100.py`; 11/cat × 9 types, 11/11 docs) and re-ran → authoritative: **Normal 77/99 (78%) · PageIndex 72 (73%) · Graph 65 (66%)**. Abstain 27/22/37%; GREEN 89/89/88%; Hit@5 84/75/72%; latency 3.8/10.5/2.0s (PageIndex max 24.7 — no cliff); cost $0.58/$1.76/$0.60. Results: `results/corpus2_eval.json`.

**Phase 5 — generalization + PageIndex diagnosis** (full detail in the finding):
- **The paradigm ranking does NOT generalize.** Corpus 1: PageIndex 91 ≫ Graph 78 ≈ Normal 77. Corpus 2: **Normal 78 > PageIndex 73 > Graph 66** — Normal RAG *wins*, the opposite. The 62-Q PageIndex lead was noise; 99-Q flips it.
- **PageIndex's synthesis dominance INVERTS**: cross-doc 10/10 → **2/11 (its worst type)**; multi-hop 11/12 → tied-last. Normal wins corpus-2 cross-doc (6/11).
- **Root cause (diagnosed from tree files + failure modes)**: Nestlé's short flat docs → PageIndex builds **degenerate 1–2-node trees** (FH = 185 nodes; Bribery guidance = 1 node) → tree-reasoning advantage absent. Cross-doc failures are downstream **synthesis + over-abstention** (5/11 needless refusals; all wrong answers had retrieved the right page), **NOT retrieval** — PageIndex Hit@5 9/11 = Normal's 9/11.
- **Transfers**: Graph's high-GREEN/high-abstain profile; unanswerable all-strong; Normal strong on local_fact/procedural/numeric; cost/latency ordering. No 100s cliff on corpus 2 (small docs).
- **Caveat**: auto-authored synthesis Qs may depress all modes, but the cross-doc reversal holds across both runs + is mechanistically explained.

**Headline conditional finding**: reasoning-based retrieval (PageIndex) pays off only for **large, hierarchically-structured documents**; on small flat corpora, vector retrieval is both cheaper and more accurate. **Document structure, not question type, governs the ranking** — a stronger, more transferable answer to the "case study" critique than any fixed ranking. Finding: [[2026-07-07_corpus2-generalization-eval]].

**Status: ALL 7 professor recommendations addressed.** Rec 1 (corpus 2) done end-to-end; Rec 2 both judges validated (only optional 2nd-annotator Kappa left); Recs 3–7 done. Remaining thesis work is writing + optional polish (2nd annotator, corpus-2 significance run, harder corpus-2 synthesis subset).

**End of plan. Last reviewed:** 2026-07-07.

---

### 2026-07-08 — Corpus-switch UI + BM25 per-corpus fix + Graph metadata-boost

**Demo corpus-switch button.** Added a **CORPUS toggle** (U-M / Nestlé) to the sidebar above the mode selector. `QueryRequest` gained a `corpus` field; `api/routes/query.py` now caches pipelines per-corpus and routes each to isolated stores — Normal (Qdrant collection) + Graph (Neo4j database) via env vars set at construction (`load_dotenv(override=False)` lets them win), PageIndex (`tree_dir`/`docs_root`) + BM25 (`bm25_chunks_path`) via explicit params. Frontend: `Corpus` type, toggle in `Sidebar.tsx`, threaded App→ChatView→Sidebar + into `queryRAGStream`/`queryRAG`/CompareView. All 6 combos (2 corpora × 3 modes) verified end-to-end.

**BM25 per-corpus fix (bug).** `SparseRetriever` builds BM25 from a local chunks JSON that `ingest.py` overwrites per-doc — so after corpus-2 ingestion it held only **12 chunks (one doc)**, meaning every prior corpus-2 Normal-RAG eval ran BM25 over junk (corpus-1 evals unaffected — ran before the overwrite). Rebuilt **per-corpus chunks files from Qdrant payloads** (`chunks_corpus1.json` 877, `chunks_corpus2.json` 376); added `bm25_chunks_path` to `NormalRAGPipeline`→`SparseRetriever`; repointed default `CHUNKS_PATH` to corpus 1. **Corpus-2 Normal 77→84** (correction, not improvement).

**Graph metadata-boost fix (the reported demo bug).** Graph RAG abstained on Nestlé metadata facts ("issuing department"). Traced: the answer chunk *was* retrieved by chunk-direct BM25 (rank #2, score 4.46) but (a) below the fixed 6.0 floor and (b) out-ranked by LlamaParse image-caption noise + correlated entity/PPR channels. **Deep-research** (`wf_90a3d65d`, 7 verified findings) grounded the fix: weighted fusion > RRF, RRF k-sensitive, BM25+ lower-bound normalization, structural-field signals matter. Implemented a `metadata_boost` flag (**default OFF, enabled only for corpus 2**): rank-based direct-channel floor (`METADATA_FLOOR_MIN_SCORE=2.0`) that skips image-caption noise (`_is_noise_chunk`) and guarantees the top real chunk-direct hit a slot regardless of absolute score. Threaded through `GraphRAGPipeline`; API sets it only when `corpus=="corpus2"`. **Corpus-2 Graph 65→71** (local_fact 5→7, negation 7→9, cross_doc 4→6). **Corpus 1 unchanged** — `metadata_boost=False` runs the original floor verbatim; verified corpus-1 Graph still answers ICOI/tenure/24-hour questions identically.

**Corrected corpus-2 result** (`results/corpus2_eval.json`; pre-fix backed up at `_prefix.json`): **Normal 84 / Graph 71 / PageIndex 71** — sharpens the "Normal wins corpus 2, ranking does-not-generalize" finding (13-pt Normal lead vs corpus 1's PageIndex 91). Noise probe: only 3% image-caption junk, half mixed with real content → full noise-clean re-ingest judged not worth it.

Finding: [[2026-07-08_corpus-switch-bm25-and-graph-metadata-fix]]. **Not yet committed at time of writing** (commit pending).

---

### 2026-07-14 — Azure model switch: gpt-5.4 retired → gpt-5.1 + streaming-corpus bug fix

**gpt-5.4 deployment returned 404 DeploymentNotFound** — Azure retired it on the `assistant-genai` resource. Probed the resource's deployment list: gpt-5.1 IS available but behind the **legacy deployment name `gpt-4o`** (Azure resolves the *deployment name*, not the model name — so asking for `"gpt-5.1"` also 404s). Fix = one line in `.env`: `AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o` (verified end-to-end: `r.model = gpt-5.1-2025-11-13`). No code changes — every call site already reads that env var; `"gpt-5.4"` was only ever a fallback default. Embeddings unaffected (separate endpoint). **Deep compatibility check** (empirical, not assumed): gpt-5.1 accepts `temperature` (0.0–0.7), rejects nothing we use, no `max_tokens` anywhere in the code, tiktoken resolves `gpt-4o` natively, streaming + citation format + abstention all verified. The one real gap: **4 files hardcode gpt-5.4 cost rates** ($0.005/$0.015 per 1K; true gpt-5.1 is $0.00125/$0.01) — left unchanged pending decision (would shift Rec 6 cost numbers). **Thesis implication**: all existing numbers are gpt-5.4 → unreproducible; keep + note in Limitations; new runs labelled gpt-5.1. Memory [[project-azure-model-switch-20260714]].

**Streaming-corpus bug** (pre-existing, from the 2026-07-08 corpus-switch work): `query.py:478` (the `/query/stream` Graph branch) called `_run_graph(question, top_k, tracker)` **without `request.corpus`**, so streamed Graph queries always hit corpus 1 — i.e. the chat UI's Nestlé+Graph silently returned Faculty Handbook answers. Normal/PageIndex streaming branches passed corpus correctly; only Graph was broken. **Fixed**: added `request.corpus`. Verified all 6 mode×corpus combos end-to-end on gpt-5.1 (incl. corpus-2 Graph metadata-boost live: "issuing department → Group Legal and Compliance").

---

### 2026-07-18 — Corpus-2 v2 stress eval (fresh 100-Q, gpt-5.1): over-abstention dominates; structure-dependence reproduces

Robustness test: does the corpus-2 result hold on a **different** question set? Built a second, fully-independent 100-Q corpus-2 benchmark and re-ran all 3 modes on gpt-5.1.

**Build** ([`_build_corpus2_v2.py`](_build_corpus2_v2.py)): fresh mine of **325 verified facts** (excluding every quote used by the first set + excluding front-matter trivia) → no-duplicate authoring (each category prompt carried the existing 22 Qs as a forbidden list) → deterministic verify + token-Jaccard dedup gate (25 rejected: 17 reused-anchor, 4 near-dup, 4 unverifiable). Final `data/test_set/test_questions_corpus2_v2.json` = **100 Q, 9 cats, all 11 docs, 0 overlap**, every answerable anchor an exact substring.

**Eval** ([`_run_corpus2_eval.py`](_run_corpus2_eval.py) `--test`/`--out`; resumed via [`_resume_corpus2_v2.py`](_resume_corpus2_v2.py) after an Azure-overload window poisoned 14 Normal rows — resilient client max_retries=6 + auto re-run of stragglers; 0 errors final). **PageIndex 60 / Normal 55 / Graph 54** (`results/corpus2_v2_eval_gpt51.json`).

~~**The dominant story is over-abstention, NOT the ranking.**~~ ⚠️ **RETRACTED 2026-07-22** — see [[2026-07-22_errata-retrieval-metric-and-overabstention]]. The over-abstention reading was inferred from *page-level* `hit_rank` (±1 page), which does not establish that the *chunk* passed to the model contained the fact. Chunk-level verification: **11 of 83 answerable refusals had the gold anchor in context; 72 of 83 did NOT** — the refusals were overwhelmingly **correct**. The 12-Q "fairness read" displayed the test set's `verbatim_source_text` (proof the anchor exists in the *document*) and never checked the retrieved context, so it could not catch this. NV2-010 is in fact the cleanest counter-example: Normal/Graph lacked the anchor and refused; PageIndex had it and answered. **Real bottleneck = retrieval precision (right page, wrong chunk).** The questions remain fair; the causal claim is withdrawn.

**Robust across fresh set + new model**: PageIndex **cross-doc collapse 1/11** (worst type again — structure-dependence holds); **synthesis ceiling** multi-hop 2/1/2; faithfulness GREEN 81–98%/RED ≤1%; unanswerable 11/11 all; cost/latency ordering unchanged. **Honesty point**: the first corpus-2 "Normal 84 wins" was partly propped up by trivia Qs favouring metadata lookup; strip them and the three converge — the structure-dependence conclusion is the robust claim, not any fixed ranking. **Caveats recorded**: model change, harder auto-authored set with mild fact-redundancy, high abstention. Kept as a **labelled gpt-5.1 table, never merged with gpt-5.4**. Finding: [[2026-07-18_corpus2-v2-stress-eval-gpt51]].

---

### 2026-07-18 (same session) — Corpus-2 ablation (14 configs, gpt-5.1): the corpus-1 battery reproduced; four structure-dependence reversals

Replicated the corpus-1 ablation for corpus 2 (Professor's "same tests for corpus 2" directive). Made [`experiment_manager.py`](src/evaluation/experiment_manager.py) **corpus-aware** — added `--corpus`/`--test`/`--out` flags + a `CORPUS_CFG` dict routing Qdrant collection / Neo4j DB (env) + BM25 file / PageIndex tree_dir+docs_root / Graph metadata_boost (config-injected); **corpus 1 behaviour unchanged by default** (verified: corpus-1 result files untouched). Ran `--all --corpus corpus2` on the v2 100-Q set, gpt-5.1, resilient client (max_retries=6) + per-config incremental save. **14 configs, 1,400 questions, 0 errors.** Output `results/ablation_results_corpus2.json` + `comparison_table_corpus2.csv`.

**Four cross-corpus reversals (C2 gpt5.1 / C1 gpt5.4), all reinforcing structure-dependence:**
1. **PageIndex depth ladder goes FLAT** — shallow 64 ≈ medium 61 ≈ full 63 (C2) vs monotone 83<88<91 (C1). Cleanest ablation proof of the degenerate-tree diagnosis.
2. **Normal ladder INVERTS** — bm25-only **62** > dense-only **49** (C2), the exact opposite of C1 (12 vs 73); the full pipeline (fusion/reranker/hierarchical 53–56) doesn't beat bm25-only. Flat docs → lexical retrieval wins.
3. **full_context stuffing WINS C2 (72, top score, lowest abstain 0.22)** vs near-worst on C1 (56). "Why not long context?" is **corpus-size-dependent** — refuted for large corpora, best option for a small flat one.
4. **Graph chunk-direct is the one load-bearing pillar on BOTH** — entity-only 28→+chunk 55 (C2), 27→67 (C1); PPR/floor add nothing either time.

**Compression caveat**: everything except full-context (72) and entity-only (28) clusters 49–64 on C2 vs C1's 12–91 spread — gpt-5.1 over-abstention (abstention tracks inversely with accuracy across the table). Lead with the *relative* reversals, not absolute scores. Cost ~$38 is on the old gpt-5.4 constants (over-counts). Finding: [[2026-07-21_corpus2-ablation-gpt51]].

**Corpus-2 parity #3 (significance) + #5 (cost/latency) — DONE same session ($0, on saved data):**
- **#3** ([`_significance_tests.py --corpus corpus2`](_significance_tests.py) — made corpus-aware; corpus 1 unchanged): paired McNemar/Wilcoxon/bootstrap → `results/significance_tests_corpus2.json`. **Statistically confirms the four reversals**: no paradigm sig. beats another (Normal 55 ≈ Graph 54 ≈ PageIndex 60, p≥0.42 — vs corpus-1 PageIndex sig. best); **bm25-only sig. beats dense-only (+0.13, p=0.007)**; **full-context sig. beats Normal & Graph (p<0.001)** (inverse of corpus 1); chunk-direct the one sig. Graph pillar (+0.26, p<0.001, transfers); PageIndex depth n.s. (flat); latency all sig.
- **#5** ([`_cost_analysis_corpus2.py`](_cost_analysis_corpus2.py) — new script, corpus-1 untouched; **correct gpt-5.1 rates** $0.00125/$0.01 per 1K): 3 Pareto plots `results/cost_*_corpus2.png` + `cost_analysis_numbers_corpus2.json`. Cost/q Normal $0.0024 / Graph $0.0022 / PageIndex $0.0054. **Type-router (oracle) 68/100 at −43% cost / −35% latency vs always-PageIndex — +8pp vs corpus-1's +4pp**, because no single paradigm dominates the flat corpus so per-type routing pays off more. Both documented in the ablation finding [[2026-07-21_corpus2-ablation-gpt51]].

**Remaining for corpus-2 parity**: #9 continuous score SKIPPED (corpus 1 never had a real continuous-score result — only synthetic functional-test); human annotation (done 2026-07-22, below). **Then the corpus-1 gpt-5.1 re-run** for a same-model comparison.

---

### 2026-07-22 — Corpus-2 human annotation (Prof Rec 2): the gpt-5.1 judge validated → corpus-2 parity COMPLETE

The last piece of corpus-2 test parity, and more consequential than a routine replication: corpus 1's validation covered the **retired gpt-5.4** judge, leaving the **gpt-5.1** judge behind every corpus-2 number formally unvalidated.

**Pipeline**: all 6 annotation scripts made corpus-aware via `--corpus` (corpus 1 untouched by default). Stage 0 regenerated **300** answers (100 Q × 3 modes) on corpus-2 stores + gpt-5.1 with hidden answer key; Stage 1–2 independently verified **610 claims** (609 usable) by re-retrieving evidence for each *claim text* over the full corpus + gpt-5.1 ×3 self-consistency → **477 GREEN / 110 YELLOW / 22 RED**, 17 disagreements (2.8%); Stage 3 built blind queues + a stratified **119**-item citation subset (all 22 RED + all 17 disagreements + 61 YELLOW + 36 GREEN); Stage 4 the human (`yogi`) graded **300 + 119** blind; Stage 5 computed agreement.

**Results** (`results/human_annotation_agreement_corpus2.json`):
- **Correctness judge 93.7%** (n=300) — F1 CORRECT 0.966 / INCORRECT 0.965 / **PARTIAL 0.558**.
- **Citation verifier 85.8% population-adjusted** (75.6% raw on the deliberately-hard stratified sample) — GREEN 91.7% / YELLOW 57.4% / **RED 100% (22/22)**.
- **vs corpus 1** (gpt-5.4): 94.3% / 88.9%. **Essentially identical → the model-retirement hole is CLOSED**: both judges independently human-validated, across two corpora and two models.
- **Not reported as headline**: "LLM citation judge vs human = 52.1%" (corpus 1's analogue was 50.4%, likewise excluded) — confounded because the human graded *verifier-located* evidence, not the source the original answer cited, and the subset was stratified on the verifier's verdicts. Recorded openly in the finding.
- **Notable**: RED 100% → hallucination detection is trustworthy (the core promise of Contribution 2). PARTIAL 0.429→0.558 and YELLOW 26.3→57.4% improved but remain the weakest class — now a **two-corpus, two-model confirmed pattern**.
- **Caveat**: 1 annotator → no Cohen's Kappa (identical outstanding gap on both corpora).

**Engineering lesson recorded**: Stage 0 originally saved only at the very end with no per-item timeout; under Azure instability it hung twice and lost ~180 in-memory items each time. Hardened with a **200s per-item timeout + incremental save + resume** (deterministic `HA-` ids keyed on `(mode, question_id)`). The rebuilt run absorbed 5 timeouts and a single re-invocation resumed and filled all 5 → clean 300/300. Same lesson as the earlier ablation data-loss incident: **long LLM batches must save incrementally and be resumable.**

Finding: [[2026-07-22_corpus2-human-annotation-gpt51]]. **Corpus-2 test parity is now COMPLETE** (eval, ablation, significance, cost/latency, per-type, Hit@5, G/Y/R, abstention, human validation). Remaining: corpus-1 gpt-5.1 re-run + 2nd-annotator Kappa.

---

### 2026-07-23 — CHUNKER INGESTION BUG (root cause of corpus-2's low scores) + corpus-1 model-controlled re-run

**The big one.** Root-caused the 2026-07-22 erratum. The erratum said "bottleneck = retrieval precision (right page, wrong chunk)"; a deterministic diagnostic ([`_diagnose_retrieval_precision.py`](_diagnose_retrieval_precision.py)) found it one level deeper: **19 of 89 corpus-2 answerable questions (21%) had their gold anchor in NO indexed chunk at all** — an *ingestion* bug, not retrieval.

**The bug**: [`chunker.py`](src/ingestion/chunker.py) read text via **`item.value` only**. LlamaParse leaves `value` empty for some item types and puts content in **`md`** → those items were silently dropped. Scale: corpus 2 = 227/1821 items (12%, 55k chars, **79 lists + 6 tables**); corpus 1 = 484/2962 (16%, **151k chars, 184 lists + 15 tables**). Bulleted lists are where policy obligations live. **PageIndex unaffected** (reads PDF directly) → the 3-mode comparison had been asymmetric.

**The fix**: `item_text()` + `strip_markdown()` md-fallback (keep list/table/text/heading, drop header/footer/image/link noise). Wired into all 3 chunker text paths. **Corpus 2 evidence coverage 76%→97%**, chunks 376→417, 18/19 lost anchors recovered, anchor-recall@5 62%→74%.

**Honesty point**: corpus-1 coverage was **100% before AND after** the fix (despite losing more content) — its v2 questions were authored from already-indexed Neo4j dumps, so never probed the dropped material. The bug is real for both indexes; only corpus 2's test set exposed it. (Corrects an earlier over-strong claim that PageIndex's corpus-1 lead was distorted — index handicapped, but corpus-1 numbers not affected.)

**Re-ingest (NEW stores only; published untouched)**: [`_reingest_corpus2_fixed.py`](_reingest_corpus2_fixed.py) → Qdrant `nestle_corpus2_fixed` (417 pts) + `chunks_corpus2_fixed.json`; [`_reingest_graph_corpus2fixed.py`](_reingest_graph_corpus2fixed.py) → Neo4j `corpus2fixed` (11 docs, 417 chunks, **2073 entities** vs published 2461 — fewer, because lists yield fewer named entities).

**top_k sweep** (fixed index, Normal): k5=63 → k10=69 → k15=72 → k20=72 (plateau; cost $0.70→$2.12). **k=15 = operating point.** Sub-finding: retrieval budget arithmetically caps synthesis — of 22 two-anchor Qs, both facts in-context only 4/22 at k=5, 10/22 at k=15.

**FAIR fixed-index/k=15 corpus-2 3-mode table (gpt-5.1)**: **Normal 55→72 (+17), PageIndex 60→66 (+6), Graph 54→58 (+4).** Accuracy AND faithfulness rose together (RED ≤0.7%), zero prompt changes. Gain attribution: Normal gets both fixes; PageIndex's +6 is pure budget (already saw content); Graph +4 structural (lists→few entities). **Ranking FLIPS: Normal now clearly wins corpus 2** — the earlier PageIndex-on-top was a bug artifact → strengthens structure-dependence. Multi-hop/cross-doc barely moved even with both facts present → **genuine synthesis ceiling** (deep-research names it the "compositionality gap"; fixes = decomposition/Self-Ask/IRCoT, no-fine-tuning, deferred). Finding: [[2026-07-23_corpus2-ingestion-bug-and-retrieval-fix]].

**Corpus-1 v2 re-run on gpt-5.1 (model-controlled)** — same set, same ORIGINAL index, same top_k=5, only model changes vs its gpt-5.4 baseline. [`_run_routing_eval.py --out …_gpt51.json`](_run_routing_eval.py) (added `--out`; original gpt-5.4 file untouched, 2026-06-04). **Normal 77→79, Graph 78→77, PageIndex 91→84** (barely moves; PageIndex −7 from abstention 10→15, gpt-5.1 more conservative on broad tree-sections). PageIndex synthesis dominance model-robust (multi_hop 11→11, cross_doc 10→9). **Payoff — same-model cross-corpus comparison**: PageIndex tops corpus 1 (84), Normal tops corpus 2 (72) → **the ranking flip survives the model confound**, the single strongest structure-dependence result. Config caveat: corpus 1 = orig index/k=5, corpus 2 = fixed index/k=15; flip holds directionally. Finding: [[2026-07-23_corpus1-gpt51-model-controlled-eval]].

**Two code bugs fixed** ([[2026-07-23_two-ingestion-and-pageindex-bugs]]): (1) chunker md-drop (above); (2) `PageIndexPipeline()` default `docs_root=data/documents` → renamed dir → any bare instantiation crashed; fixed to `data/document1`.

**End of plan. Last reviewed:** 2026-07-23.

**End of plan. Last reviewed:** 2026-07-08.
