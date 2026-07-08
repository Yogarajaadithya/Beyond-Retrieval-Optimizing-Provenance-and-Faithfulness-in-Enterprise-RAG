---
name: 2026-07-08-corpus-switch-bm25-and-graph-metadata-fix
description: Demo corpus-switch button (UI toggle between corpus 1 / corpus 2, all 3 modes) + two retrieval fixes. (1) Per-corpus BM25 — the shared chunks file was overwritten per-doc at ingest, so corpus-2 Normal RAG had been running BM25 over only 12 chunks; rebuilt per-corpus files (877 + 376), corpus-2 Normal 77→84. (2) Graph metadata-boost (deep-research-grounded, gated to corpus 2) — rank-based direct-channel floor + image-caption-noise skip fixes header/metadata facts ("Issuing department X") that entity+PPR fusion buried; Graph 65→71. Corpus 1 byte-for-byte unchanged (flag off). Corrected corpus-2 result: Normal 84 / Graph 71 / PageIndex 71.
metadata:
  type: finding
---

# Finding: Corpus-Switch UI + BM25 Per-Corpus Fix + Graph Metadata-Boost

**Date**: 2026-07-08
**Context**: After corpus 2 went live, added a demo corpus-switch toggle and, while testing, found Graph RAG abstaining on simple Nestlé metadata questions. Diagnosed and fixed two distinct retrieval problems. Grounded partly by a deep-research run on hybrid/graph exact-match retrieval.
**Code**: [`api/routes/query.py`](../../api/routes/query.py), [`src/normal_rag/pipeline.py`](../../src/normal_rag/pipeline.py), [`src/normal_rag/sparse_retriever.py`](../../src/normal_rag/sparse_retriever.py), [`src/graph_rag/graph_retriever.py`](../../src/graph_rag/graph_retriever.py), [`src/graph_rag/pipeline.py`](../../src/graph_rag/pipeline.py), frontend `Sidebar.tsx` / `ChatView.tsx` / `App.tsx` / `api.ts` / `CompareView.tsx`
**Data**: `results/corpus2_eval.json` (post-fix), `results/corpus2_eval_prefix.json` (pre-fix baseline)

---

## 1. Corpus-switch UI (demo feature)

A **CORPUS toggle** (U-M / Nestlé) added to the sidebar, above the mode selector. The API now takes a `corpus` field; per-corpus pipeline instances are cached and routed to isolated stores:

| Store | corpus1 | corpus2 |
|---|---|---|
| Qdrant collection | `faculty_handbook` | `nestle_corpus2` |
| Neo4j database | `thesis-mdv2` | `corpus2` |
| PageIndex tree dir / docs root | `data/pageindex` / `data/document1` | `data/pageindex_corpus2` / `data/document2` |
| BM25 chunks file | `chunks_corpus1.json` | `chunks_corpus2.json` |

Normal + Graph switch via env vars set at construction time (`load_dotenv(override=False)` lets them win); PageIndex + BM25 take explicit paths. All 6 combinations (2 corpora × 3 modes) verified end-to-end.

## 2. BM25 per-corpus fix (a real bug — inflated by re-measurement)

**Problem**: `SparseRetriever` builds BM25 from a **local chunks JSON**, and `ingest.py` **overwrites** that file per document. After corpus-2 ingestion it held only **12 chunks (one Nestlé doc)** — so every prior corpus-2 Normal-RAG eval had run BM25 over near-empty junk. (Corpus-1 evals were unaffected — they ran before the overwrite.)

**Fix**: rebuilt **per-corpus chunks files from the Qdrant payloads** — `chunks_corpus1.json` (877) + `chunks_corpus2.json` (376); added a `bm25_chunks_path` param to `NormalRAGPipeline` → `SparseRetriever`; repointed the default `CHUNKS_PATH` to corpus 1. The API passes the right file per corpus.

**Effect**: corpus-2 Normal RAG **77 → 84/99** (+7). This is a *correction*, not an improvement — the earlier 77/78 was artificially low. Reinforces the ablation finding that dense retrieval is load-bearing and BM25 is secondary (Normal still scored 77 with BM25 essentially broken).

## 3. Graph metadata-boost fix (the reported bug)

**Symptom**: Graph RAG answered *"I don't have enough information"* for facts like *"issuing department of the Code of Business Conduct"* — despite the answer being in the corpus.

**Diagnosis (from tracing)**: the answer chunk (`"…Issuing department Group Legal and Compliance…"`) *was* retrieved by chunk-direct BM25 — but at **rank #2 (score 4.46)**, with **rank #1 being LlamaParse image-caption noise** (`"…document thumbnail…"`). Two failure modes stacked: (a) short header/metadata chunks are under-scored by BM25 length normalization so they fall below the fixed `DIRECT_FLOOR_MIN_SCORE=6.0`; (b) the correlated entity+PPR channels + image-caption noise out-rank the exact match in RRF. Graph then honestly refused (its trustworthy-refusal profile).

**Deep-research grounding** (7 verified findings, `wf_90a3d65d`): weighted/convex fusion beats plain RRF (verified 3-0); RRF is sensitive to `k` (3-0); BM25+ lower-bound TF normalization guarantees a presence/absence score gap regardless of doc length (2-0); generic similarity ignores structural field signals so metadata lookups get buried (3-0).

**Fix** (`metadata_boost` flag, **default OFF, enabled only for corpus 2**): replaces the *score-based* floor with a **rank-based** guarantee — skip image-caption noise chunks (`_is_noise_chunk`) and reserve a slot for the top *real* chunk-direct hit clearing a low floor (`METADATA_FLOOR_MIN_SCORE=2.0`), regardless of absolute BM25 score. Threaded through `GraphRAGPipeline`; the API sets it only when `corpus=="corpus2"`.

**Corpus 1 guarantee**: `metadata_boost=False` runs the original `else`-branch floor verbatim. Verified empirically — corpus-1 Graph still answers its normal questions (ICOI committee, tenure, 24-hour device reporting) identically. Untouched.

**Effect**: corpus-2 Graph **65 → 71/99** (+6). Per-type: local_fact 5→7, negation 7→9, cross_doc 4→6, relational +1, multi_hop +1 (definitional/procedural −1 = GPT run-to-run noise). Fixes the *header-metadata-fact* class specifically; does NOT help conceptual/definitional questions (a different retrieval problem).

---

## Corrected corpus-2 result (supersedes the 2026-07-07 numbers)

| Mode | Pre-fix (99Q) | Post-fix (99Q) | Note |
|---|---|---|---|
| **Normal** | 77 | **84 (85%)** | BM25 correction |
| **Graph** | 65 | **71 (72%)** | metadata-boost (corpus-2 only) |
| **PageIndex** | 72 | **71** | unchanged (−1 = noise) |

**The "Normal RAG wins corpus 2" finding is now sharper**: Normal 84 vs Graph 71 ≈ PageIndex 71 — a 13-point lead, the strongest reversal yet from corpus 1 (PageIndex 91). The corpus-1-vs-corpus-2 **structure-dependence** conclusion ([[2026-07-07_corpus2-generalization-eval]]) holds and strengthens.

## Honesty notes for the thesis
- The BM25 fix is a **bug correction** applicable to both corpora (corpus-1 numbers already ran with correct BM25). Report corpus-2 Normal as **84**, not 77.
- The metadata-boost is a **corpus-2-specific enhancement** (gated off for corpus 1). For a clean *paradigm* comparison, Graph's un-tuned corpus-2 baseline is **65**; with the enhancement, **71**. Report both, and note that corpus 2 is a *generalization* test — resist over-tuning it.
- Noise investigation: only **3% of corpus-2 chunks are image-caption noise**, and half of those have real content (metadata) with a caption prepended — so a full noise-clean re-ingestion was judged **not worth it** (metadata-boost already surfaces the real chunk).

## Related
- [[2026-07-07_corpus2-generalization-eval]] — the generalization finding these numbers correct
- [[2026-07-06_corpus2-nestle-ingestion]] — corpus-2 ingestion + the isolation design the switch relies on
- [[Graph-RAG-Phase-A-Multi-Channel-Retrieval]] — the multi-channel fusion + original direct-floor this extends
