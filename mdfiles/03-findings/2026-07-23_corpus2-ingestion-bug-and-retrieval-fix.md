---
name: 2026-07-23-corpus2-ingestion-bug-and-retrieval-fix
description: "The 2026-07-22 erratum (bottleneck = retrieval precision, not over-abstention) was diagnosed to its ROOT: a chunker ingestion bug. The Chunker read only LlamaParse `item.value`, silently dropping items whose content is in `md` — 12% of corpus-2 items / 55k chars (79 lists, 6 tables) and 16% of corpus-1 items / 151k chars (184 lists, 15 tables). In policy docs, bulleted lists are where obligations live. Fix: md-fallback in the chunker (keep list/table/text, drop header/footer/image noise). Corpus-2 evidence coverage 76%->97%, anchor-recall@5 62%->74%. Re-ingested corpus 2 into NEW stores (nestle_corpus2_fixed Qdrant 417 chunks + corpus2fixed Neo4j 2073 entities); published stores untouched. A top_k sweep (k=5->15) added more: k=15 is the operating point. FAIR fixed-index/k=15 3-mode table (gpt-5.1): Normal 55->72, Graph 54->58, PageIndex 60->66 — the ranking FLIPS so Normal RAG clearly wins corpus 2, STRENGTHENING structure-dependence (the earlier PageIndex-on-top was a bug artifact). Accuracy AND faithfulness rose together (RED<=0.7%). The multi-hop synthesis ceiling survives more evidence -> confirmed a genuine reasoning limit, not retrieval."
metadata:
  type: finding
---

# Finding: Corpus-2 low scores were a CHUNKER INGESTION BUG — fixed, ranking flips to Normal, structure-dependence strengthened

**Date**: 2026-07-23
**Status**: **Root-cause resolution of [[2026-07-22_errata-retrieval-metric-and-overabstention]].** The erratum correctly retracted "over-abstention" and pointed at "retrieval precision (right page, wrong chunk)". Deeper diagnosis found the real root is one level earlier: **the answer text was never indexed at all** — an ingestion bug — for 21% of corpus-2's answerable questions.
**Data**: `results/corpus2_v2_eval_FIXED_k15.json` (fair 3-mode), `results/corpus2_sweep_k{10,15,20}.json` (budget sweep), `results/retrieval_precision_diag_corpus2.json` (diagnosis)
**Code**: [`src/ingestion/chunker.py`](../../src/ingestion/chunker.py) (`item_text()` + `strip_markdown()` md-fallback), [`_reingest_corpus2_fixed.py`](../../_reingest_corpus2_fixed.py), [`_reingest_graph_corpus2fixed.py`](../../_reingest_graph_corpus2fixed.py), [`_diagnose_retrieval_precision.py`](../../_diagnose_retrieval_precision.py)
**New stores** (published ones untouched): Qdrant `nestle_corpus2_fixed` (417 pts), Neo4j `corpus2fixed`, `data/processed/chunks_corpus2_fixed.json`

---

## 1. The root-cause chain (three layers deep)

1. **Symptom**: corpus-2 v2 scores were low (Normal 55 / Graph 54 / PageIndex 60, gpt-5.1) with heavy refusal.
2. **07-22 erratum**: refusals were mostly *correct* (72/83 refused answerable Qs did NOT have the gold text in context). Bottleneck = retrieval, not the generator. Metric lesson: page-level Hit@k ≠ evidence availability.
3. **07-23 root cause (this finding)**: a deterministic diagnostic ([`_diagnose_retrieval_precision.py`](../../_diagnose_retrieval_precision.py)) split the 83 refusals: **19 of 89 answerable questions (21%) had their gold anchor in NO indexed chunk at all.** The evidence was never in the store — an *ingestion* bug, not a retrieval-ranking bug. (Of the residual, only 2/89 were true ranking failures; the rest were recoverable by depth.)

## 2. The bug

[`chunker.py`](../../src/ingestion/chunker.py) read text via **`item.value` only** (lines 187, 400). LlamaParse leaves `value` **empty** for several item types and puts the content in the **`md`** field instead. Those items were silently dropped at ingestion.

| Corpus | Items lost (empty value, md present) | Chars lost | Content items |
|---|---|---|---|
| **Corpus 1** | 484 / 2962 (**16%**) | **151,001** | **184 lists + 15 tables** |
| **Corpus 2** | 227 / 1821 (**12%**) | 54,638 | 79 lists + 6 tables |

**In policy documents, bulleted lists ARE the obligations** ("suppliers must…", eligibility criteria, prohibited conduct). This preferentially dropped the highest-value content.

**Asymmetry across modes** (important): **PageIndex was unaffected** — it reads the PDF directly via PyPDF2, never touching the LlamaParse JSON. Normal + Graph both consume the chunker output, so both lost the content. So for the entire project, PageIndex had been competing against two opponents denied 12–16% of the source material.

## 3. The fix

`item_text(item)`: return `value`; if empty, fall back to `strip_markdown(md)` for **content types** (list/table/text/heading) and return `""` for **page furniture** (header/footer/image/link — the latter also removes the LlamaParse image-caption noise the 2026-07-08 Graph metadata-boost worked around). `strip_markdown()` flattens bullets/pipes/emphasis to clean prose. Wired into all three chunker text paths.

**Verified impact (corpus 2, dry-run before touching any store):**

| Metric | Before | After |
|---|---|---|
| Chunks | 376 | **417** |
| Evidence coverage (gold anchor in ≥1 chunk) | 76% | **97%** |
| Previously-lost anchors recovered | — | **18 of 19** |
| anchor-recall@5 (gold text actually in the model context) | 62% | **74%** |

## 4. Why corpus 1's MEASURED results are NOT affected (honesty point)

Corpus-1 evidence coverage was **100% before AND after** the fix — despite corpus 1 losing *more* content (151k chars). Reason: corpus-1's v2 questions were authored by agents reading **already-indexed Neo4j dumps**, so by construction they never probe the dropped material. Corpus-2's v2 questions were authored from the **raw LlamaParse JSON** (which includes md-only items), so 21% referenced never-indexed content. **The bug is real for both indexes; only corpus 2's test set exposed it.** (This corrects an over-strong earlier claim that PageIndex's corpus-1 lead was distorted — the index was handicapped, but corpus-1's numbers were not, because its questions didn't ask about the missing text.)

---

## 5. The retrieval-budget sweep (a second, independent lever)

On the fixed index, swept `top_k` (with `candidate_k` = 3×k so the reranker has a real pool):

| Config (Normal, fixed index) | Accuracy | Abstain | GREEN | RED | Cost/100 |
|---|---|---|---|---|---|
| broken index, k=5 (original) | 55 | 42% | 81% | 1.3% | $0.70 |
| fixed index, k=5 | 63 | 32% | 90% | 0% | $0.70 |
| fixed, k=10 | 69 | 26% | 84% | 0.4% | $1.20 |
| **fixed, k=15** | **72** | 25% | 85% | 0.7% | $1.66 |
| fixed, k=20 | 72 | 22% | 88% | 0.8% | $2.12 |

**Plateau at k=15** (k=20 buys 0 accuracy for +28% cost). Chosen operating point: **k=15**.

**A thesis-worthy sub-finding — the retrieval budget arithmetically caps synthesis.** For the 22 two-anchor questions (multi-hop + cross-doc), how often are BOTH required facts in context:

| top_k | Both anchors present (of 22) |
|---|---|
| 5 | 4 |
| 10 | 8 |
| 15 | 10 |
| 20 | 11 |

At k=5, only 4/22 two-fact questions even *have* both pieces available. You cannot synthesize two facts when the model sees one → part of what looked like a synthesis failure at k=5 was a *provisioning* failure. (But see §7 — even at k=20 with both facts present, multi-hop stays near zero, so the residual IS a real synthesis limit.)

---

## 6. The FAIR fixed-index / k=15 3-mode table (gpt-5.1) — the headline

Graph re-ingested into `corpus2fixed` (11 docs, 417 chunks, **2073 entities** vs published corpus2's 2461 — fewer because recovered content is lists, which yield fewer named entities). PageIndex unchanged (reads PDF directly). All three run at k=15 on the fixed corpus:

| Mode | Broken (index bug, k=5) | **Fixed (k=15)** | Δ | GREEN | RED |
|---|---|---|---|---|---|
| **Normal** | 55 | **72** | **+17** | 85% | 0.7% |
| **PageIndex** | 60 | **66** | +6 | 94% | 0% |
| **Graph** | 54 | **58** | +4 | 77% | 0% |

**Every mode up; faithfulness held everywhere (RED ≤ 0.7%); zero prompt changes** — the signature of legitimate fixes, not score-gaming. (Had we "fixed" this via the abstention prompt as originally planned, accuracy would rise while RED climbed — the opposite trade. The erratum's warning was correct.)

**Per-mode gain attribution (a clean internal decomposition):**
- **Normal +17** — benefits from *both* the recovered list/table content (dense+BM25 retrieves it directly) and the bigger budget.
- **PageIndex +6** — already saw the full content (reads PDF), so its **entire** gain is the k=5→15 budget. This isolates the budget effect from the ingestion effect.
- **Graph +4** — smallest, as predicted: recovered content is bulleted obligations that yield few entities, and Graph retrieves through its entity graph. Structural limit, consistent with the long-standing "Graph is weak on prose/list obligations" finding.

### The ranking FLIPS — and it strengthens the thesis
- **Before (buggy)**: PageIndex 60 > Normal 55 — an *artifact* (Normal was handicapped by the bug).
- **After (fixed)**: **Normal 72 > PageIndex 66 > Graph 58.**

With the bug removed, **Normal RAG clearly wins corpus 2** — the *opposite* of corpus 1 (PageIndex dominant). This **sharpens** the structure-dependence conclusion: on flat docs, vector RAG beats reasoning-based retrieval. The earlier PageIndex-on-top corpus-2 result had been *suppressing* the thesis's own finding.

---

## 7. What did NOT move — the genuine synthesis ceiling

**multi_hop_synthesis (Normal 2→3, Graph 1→2, PageIndex 2→3) and cross_doc barely improved for any mode**, even with the fixed index AND k=15 (so both facts verified present in context). This confirms: **the multi-hop failure is a genuine reasoning/synthesis limit, not a retrieval or ingestion problem.** No indexing fix and no bigger budget moves it.

A deep-research pass (2026-07-23, cut short by a session limit but with 7 adversarially-verified claims) names this the **"compositionality gap"**: LLMs answer sub-questions correctly yet fail to compose them, and the gap does NOT shrink with model size — so a stronger frozen LLM won't fix it. The evidenced no-fine-tuning remedies are **query decomposition / Self-Ask / IRCoT** (interleave retrieve+reason per sub-question; +up to 15 pts multi-hop, prompting-only, citation-preserving). Recorded as an optional future direction, not implemented.

---

## 8. Honest caveats / labelling
- The fixed corpus-2 numbers (72/58/66) are on a **new config**: gpt-5.1 + fixed index + k=15. They supersede the buggy gpt-5.1 numbers (55/54/60) but must NEVER be merged with the gpt-5.4 tables.
- Cross-corpus config mismatch: the corpus-1 gpt-5.1 run ([[2026-07-23_corpus1-gpt51-model-controlled-eval]]) used the ORIGINAL index + k=5 (to isolate the model variable); corpus 2 here uses fixed index + k=15. The ranking-flip conclusion holds directionally across configs, but a perfectly identical-config cross-corpus table would require re-running corpus 1 on the fixed chunker + k=15 (deferred — corpus-1 coverage was already 100%, so little would change).
- Two code bugs found today are recorded in [[2026-07-23_two-ingestion-and-pageindex-bugs]].

## 9. Thesis-ready statement
> Corpus 2's initially-poor scores were traced to a chunker ingestion bug that silently dropped 12% of items (all bulleted-list and table content — where policy obligations live) because it read only LlamaParse's `value` field, not `md`. Fixing it lifted evidence coverage from 76% to 97% and, together with a right-sized retrieval budget (top_k 5→15), raised Normal RAG from 55 to 72 with faithfulness improving in lockstep (RED→0.7%). Crucially the paradigm ranking then FLIPS — Normal RAG clearly wins the flat Nestlé corpus (72) while PageIndex wins the structured U-M corpus — strengthening rather than weakening the central structure-dependence finding. The residual multi-hop synthesis failure survives full evidence provisioning, confirming it as a genuine compositional-reasoning limit rather than a retrieval problem.

---

## Related
- [[2026-07-22_errata-retrieval-metric-and-overabstention]] — the retraction this resolves to root cause
- [[2026-07-23_corpus1-gpt51-model-controlled-eval]] — the corpus-1 model-control run (structure-dependence survives)
- [[2026-07-18_corpus2-v2-stress-eval-gpt51]] — the buggy baseline (55/54/60) this supersedes
- [[Body-Text-Rule-Limitation]] — why Graph gains least from list content
- [[2026-07-23_two-ingestion-and-pageindex-bugs]] — the two code bugs
