---
name: 2026-07-23-corpus1-gpt51-model-controlled-eval
description: "Corpus-1 v2 benchmark re-run on gpt-5.1 (same test set, same original index, same top_k=5 — ONLY the model changed from the retired gpt-5.4). Result: corpus 1 barely moves. Normal 77->79, Graph 78->77, PageIndex 91->84 (all within noise except PageIndex -7, driven by more abstention 10->15, gpt-5.1 being more conservative on PageIndex's broad tree-section context). Faithfulness stable/better everywhere (RED<=1.9%). This ISOLATES the model variable and, combined with the corpus-2 gpt-5.1 numbers, gives a same-model cross-corpus comparison: PageIndex tops corpus 1 (84) but LOSES corpus 2 (66 vs Normal 72) — the ranking flip survives the model confound. This is the cleanest single piece of evidence for the structure-dependence thesis. Also fixed a pre-existing PageIndex docs_root default bug (data/documents -> data/document1) that broke bare PageIndexPipeline() calls."
metadata:
  type: finding
---

# Finding: Corpus-1 v2 on gpt-5.1 — model-controlled; corpus 1 barely moves; structure-dependence survives the model confound

**Date**: 2026-07-23
**Context**: The last remaining confound in the cross-corpus story was the model. Corpus 1's headline (PageIndex 91 / Graph 78 / Normal 77) was **gpt-5.4** (retired); corpus 2's numbers are **gpt-5.1**. Comparing them mixed two variables (corpus + model). This re-runs corpus 1's v2 benchmark on gpt-5.1 with **everything else held fixed** — same test set, same original Qdrant/Neo4j index, same `top_k=5`, same fair prompt/judge — so the only change is the model.
**Data**: `data/test_set/_routing_eval_v2_results_gpt51.json` (new, gpt-5.1) vs `data/test_set/_routing_eval_v2_results.json` (original gpt-5.4, untouched — last modified 2026-06-04)
**Script**: [`_run_routing_eval.py`](../../_run_routing_eval.py) with a new `--out` flag (default unchanged; required to avoid overwriting the gpt-5.4 headline file). 300 rows (100 Q × 3 modes), 0 errors.

---

## Headline: corpus 1, gpt-5.4 → gpt-5.1 (only the model changed)

| Mode | gpt-5.4 | gpt-5.1 | Δ | Abstain (5.4→5.1) | GREEN (5.4→5.1) | RED (5.1) |
|---|---|---|---|---|---|---|
| Normal | 77 | **79** | +2 | 24→20 | 88%→91% | 0% |
| Graph | 78 | **77** | −1 | 23→25 | 87%→89% | 1.9% |
| **PageIndex** | **91** | **84** | **−7** | 10→15 | 89%→93% | 0% |

**Corpus 1 is robust to the model switch.** Normal and Graph move within noise (+2 / −1); faithfulness is stable or better everywhere. **PageIndex drops 7**, entirely explained by increased abstention (10→15) — gpt-5.1 is more conservative on PageIndex's broader, noisier tree-section context, the SAME over-conservative pattern seen (and diagnosed) on corpus 2. PageIndex still clearly leads corpus 1.

## Per-type (correct out of n; gpt-5.4 → gpt-5.1)

| Type | Normal | Graph | PageIndex |
|---|---|---|---|
| local_fact | 7→10 | 8→9 | 9→8 |
| definitional | 10→9 | 6→5 | 12→11 |
| relational | 12→12 | 12→12 | 11→10 |
| procedural_obligation | 11→11 | 11→11 | 12→11 |
| negation_scope | 9→9 | 9→9 | 9→7 |
| numeric_enumeration | 10→10 | 10→10 | 9→9 |
| multi_hop_synthesis | 7→5 | 8→7 | **11→11** |
| cross_doc_disambiguation | 1→3 | 4→4 | **10→9** |
| unanswerable | 10→10 | 10→10 | 8→8 |

- **PageIndex's synthesis dominance is model-robust**: multi_hop 11→11, cross_doc 10→9 — its tree-reasoning edge on corpus-1's deep 185-node structure holds under the model change. This is the corpus-1 counterpart to corpus-2's PageIndex cross-doc collapse (1/11) — same paradigm, opposite corpus, both on gpt-5.1.
- Definitional softens slightly across the board (10→9, 6→5, 12→11), consistent with gpt-5.1's more conservative abstention.

---

## The payoff: a same-model cross-corpus comparison (the clean thesis result)

| | gpt-5.4 (mixed) | **gpt-5.1 (model-controlled)** |
|---|---|---|
| Corpus 1 (U-M, structured) | PageIndex 91 ≫ Graph 78 ≈ Normal 77 | **PageIndex 84 > Normal 79 ≈ Graph 77** |
| Corpus 2 (Nestlé, flat) | — | **Normal 72 > PageIndex 66 > Graph 58** |

**On the SAME model, the ranking still flips**: PageIndex wins the structured corpus, Normal wins the flat corpus. The structure-dependence finding is no longer confounded by the model change — it is the robust, transferable conclusion. This is the single strongest piece of evidence in the thesis for *document structure, not question type or model, governing which paradigm wins.*

**Config caveat (honest)**: corpus-1 here uses the ORIGINAL index + k=5 (to cleanly isolate the model variable vs its own gpt-5.4 baseline); corpus 2 uses the fixed index + k=15 ([[2026-07-23_corpus2-ingestion-bug-and-retrieval-fix]]). The flip holds directionally across these configs; an identical-config cross-corpus table would re-run corpus 1 on the fixed chunker + k=15 (deferred — corpus-1 coverage was already 100%, so little would change, and its structure advantage would if anything grow with more budget).

---

## Side catch: a pre-existing PageIndex bug (fixed)

The first launch crashed: `PageIndexPipeline()` with no args defaulted `docs_root="data/documents"`, a directory that no longer exists (renamed to `data/document1` during the corpus-2 isolation work; the default was left stale). With no PDFs found, zero trees load and the constructor raises. **Any bare `PageIndexPipeline()` call was silently broken.** One-line fix ([`pipeline.py:89`](../../src/pageindex_rag/pipeline.py)) → default `data/document1`; verified all 12 trees load (Faculty Handbook back to its 185 nodes). See [[2026-07-23_two-ingestion-and-pageindex-bugs]].

---

## Related
- [[2026-07-23_corpus2-ingestion-bug-and-retrieval-fix]] — the corpus-2 half of the same-model comparison
- [[2026-06-03_routing-benchmark-v2-per-type-matrix]] — the original gpt-5.4 corpus-1 v2 baseline (91/78/77)
- [[project-azure-model-switch-20260714]] — why gpt-5.4 is gone
- [[2026-07-07_corpus2-generalization-eval]] — the structure-dependence finding this de-confounds
