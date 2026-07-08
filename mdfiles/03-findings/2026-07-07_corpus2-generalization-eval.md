---
name: 2026-07-07-corpus2-generalization-eval
description: Professor Rec 1 complete — 3 paradigms evaluated on corpus 2 (Nestlé, 99 verified Q) vs corpus 1. The paradigm ranking does NOT generalize: PageIndex dominates corpus 1 (91) but Normal RAG wins corpus 2 (78% vs PageIndex 73% vs Graph 66%). Root cause diagnosed: PageIndex's trees degenerate to 1-2 nodes on Nestlé's small flat docs, so its tree-reasoning advantage vanishes; its cross-doc failures are synthesis + over-abstention, NOT retrieval (Hit@5 identical to Normal). PageIndex's advantage is document-structure-dependent.
metadata:
  type: finding
---

# Finding: Corpus-2 Evaluation + Generalization + PageIndex Diagnosis

> **⚠️ NUMBERS UPDATED 2026-07-08** — two fixes landed after this was written (see
> [[2026-07-08_corpus-switch-bm25-and-graph-metadata-fix]]): a BM25 **bug correction**
> (corpus-2 Normal had been running BM25 over only 12 chunks) lifts **Normal 77 → 84**,
> and a corpus-2-only Graph **metadata-boost** lifts **Graph 65 → 71** (PageIndex 71,
> unchanged). The corrected corpus-2 headline is **Normal 84 / Graph 71 / PageIndex 71** —
> which *strengthens* the "Normal RAG wins corpus 2 / ranking does-not-generalize"
> conclusion below (13-pt Normal lead). The per-type tables and diagnosis below remain
> valid; treat the Normal/Graph totals as superseded by the corrected figures.

**Date**: 2026-07-07
**Context**: Professor Recommendation 1 — the second-corpus generalization test. Ingestion + test set in [[2026-07-06_corpus2-nestle-ingestion]]; this is the full evaluation, the cross-corpus comparison, and a root-cause diagnosis of PageIndex's under-performance.
**Data**: `results/corpus2_eval.json` (99 Q × 3 modes) · **Scripts**: [`_build_corpus2_testset.py`](../../_build_corpus2_testset.py), [`_scale_corpus2_to_100.py`](../../_scale_corpus2_to_100.py), [`_run_corpus2_eval.py`](../../_run_corpus2_eval.py) · corpus-1 baseline: `data/test_set/_routing_report_v2.json`
**Method**: identical hardened prompt + identical grading (reuses `experiment_manager` helpers); only retrieval differs. Fair, directly comparable to corpus 1's v2 benchmark.

> **Scale note**: an initial 62-question run had PageIndex marginally ahead (73 vs Normal 71); that 2pp lead was small-sample noise. The set was scaled to **99 verified questions (11 per category × 9 types, 11/11 docs)** and re-run — the authoritative result below. At the larger scale the ranking is clear and it **flips the earlier "PageIndex wins both" conclusion**.

---

## Overall result (99 Nestlé questions)

| Mode | Correct | Abstain | GREEN | RED | Hit@5 | Latency | Cost/99 |
|---|---|---|---|---|---|---|---|
| **Normal** | **77/99 (78%)** | 27% | 89% | 0% | 84% | 3.8s | $0.58 |
| PageIndex | 72/99 (73%) | 22% | 89% | 1% | 75% | 10.5s (max 24.7) | $1.76 |
| Graph | 65/99 (66%) | 37% | 88% | 1% | 72% | 2.0s | $0.60 |

**Corpus-1 (v2) baseline:** PageIndex **91** · Graph **78** · Normal **77** (of 100).

**Normal RAG wins corpus 2 — the opposite of corpus 1, where PageIndex dominated by 14 points.**

---

## Per-type comparison (correct out of n; corpus 1 = of its own n)

| Type | Corpus 1 (N/G/P) | Corpus 2 /11 (N/G/P) | C2 winner |
|---|---|---|---|
| local_fact | 7/8/**9** | **10**/5/9 | Normal |
| definitional | 10/6/**12** | 8/7/8 | tie |
| relational | **12/12**/11 | 10/8/**11** | PageIndex |
| procedural_obligation | 11/11/**12** | **10**/8/9 | Normal |
| negation_scope | 9/9/9 | 6/7/**9** | PageIndex |
| numeric_enumeration | **10/10**/9 | **10**/9/9 | Normal |
| multi_hop_synthesis | 7/8/**11** | 6/6/5 | tie (all weak) |
| cross_doc_disambiguation | 1/4/**10** | **6**/4/**2** | Normal (**PageIndex worst**) |
| unanswerable | **10/10**/8 | **11/11**/10 | tie |
| **Overall** | **77/78/91** | **77/65/72** | **Normal** |

---

## The headline: PageIndex's advantage INVERTS across corpora

On corpus 1, PageIndex crushed the synthesis types — cross_doc **10/10**, multi_hop **11/12** — which is its entire reason for existing. On corpus 2, PageIndex is **worst on cross_doc (2/11)** and tied-last on multi_hop (5/11). Normal RAG *wins* cross_doc on corpus 2 (6/11). This reversal is consistent across both the 62-Q and 99-Q runs, so it is not sampling noise.

---

## Root-cause diagnosis: why PageIndex under-performs on corpus 2

Diagnosed directly from the tree files + per-question failure modes (not theorised).

### 1. The trees are degenerate on Nestlé (the smoking gun)

PageIndex's mechanism is an LLM *reasoning over a hierarchical table-of-contents tree* to navigate to the right section. Top-level node counts:

| Faculty Handbook (corpus 1) | **185 nodes** |
|---|---|
| Nestlé Guidance on Bribery | **1 node** |
| Human Rights / Safety / Quality / Environmental | **2 nodes each** |
| most other Nestlé docs | 4–10 nodes |
| Responsible Sourcing (largest) | 30 nodes |

Nestlé's docs are short, flat policy documents (2–36 pp), so PageIndex builds **1–2 node "trees."** With a 1-node tree there is nothing to navigate — the tree-reasoning advantage that won corpus 1 is **absent**. PageIndex degrades to "return the whole doc" at ~3× the cost and ~3× the latency of Normal RAG, for no structural benefit.

### 2. The failure is SYNTHESIS + OVER-ABSTENTION, not retrieval

PageIndex cross_doc breakdown (2/11 correct): **5 abstained** (retrieved the right pages but refused), **4 wrong-answer** — and **all 4 had retrieved the correct page** (synthesis failure), zero retrieval misses. multi_hop: 5 correct, 2 abstained, 4 wrong (3 synthesis-fail, 1 retrieval-miss).

**Retrieval itself is not the problem:** PageIndex's deterministic Hit@5 on cross_doc is **9/11 — identical to Normal RAG's 9/11**. It finds the evidence as well as Normal; it fails *downstream* — over-abstaining and mis-synthesising.

### 3. Why the over-abstention

PageIndex assembles context as whole tree-sections (broader, noisier) rather than Normal's tight chunks. Under the hardened "refuse if the specific fact isn't clearly present" prompt, that broader context makes the generator **bail rather than synthesise across two flat docs** (5 needless cross-doc refusals). Normal's focused chunks give cleaner evidence, so it commits to an answer more often (6/11 correct on the same questions).

### Verdict
Nothing is *broken* — it is a paradigm-shape mismatch. **PageIndex's advantage is document-structure-dependent**: it shines on large, deeply-structured documents (145-page handbook, FinanceBench filings) and evaporates on small flat corpora, where flat dense retrieval (Normal) wins. The over-abstention is the only *potentially* tunable part, but tuning it would only make PageIndex behave more like Normal — which reinforces the finding rather than refuting it.

---

## What generalises vs what does not

**Generalises (robust across both corpora):**
- Graph RAG's high-GREEN (88–92%) / high-abstention (37–39%) trustworthy-refusal profile.
- All three solve unanswerable (≈10-11/11 each).
- Graph strong on numeric; Normal strong on local_fact + procedural + numeric.
- Cost/latency ordering: Graph cheapest+fastest, PageIndex most expensive+slowest.

**Does NOT generalise:**
- **The overall accuracy ranking.** Corpus 1: PageIndex ≫ Normal ≈ Graph. Corpus 2: **Normal > PageIndex > Graph.**
- **PageIndex's synthesis dominance** — reverses from best to worst on cross-doc.

**The deeper, more defensible finding is not "which paradigm wins" but a conditional rule:** *PageIndex wins when documents are large and hierarchically structured; flat dense retrieval wins when they are small and flat.* Document structure, not just question type, governs the paradigm ranking.

---

## Honest caveats
- Corpus-2 synthesis questions were programmatically authored (GPT-mined facts → GPT-authored → deterministic quote verification), looser-anchored than corpus 1's hand-built v2. This may depress *all* modes' synthesis scores; but the PageIndex cross-doc *reversal* holds across two independent runs and is explained by the degenerate-tree mechanism, so it is not merely a test-set artefact.
- No 100s latency cliff on corpus 2 (max 24.7s vs corpus 1's 126s) — small docs never build a tree large enough to trigger the "51-tool cliff." Worst-case latency is a function of document size, confirming the same structure-dependence.
- Corpus-2 significance tests + a hand-curated harder synthesis subset remain optional follow-ups.

---

## Thesis-ready statement

> Evaluated on a second, independent enterprise corpus (Nestlé, 99 verified questions), the paradigm ranking does **not** transfer: PageIndex, which dominates the University-of-Michigan corpus by 14 points, is *beaten* on Nestlé by plain vector RAG (Normal 78% vs PageIndex 73% vs Graph 66%). Diagnosis attributes this to document structure — Nestlé's short, flat policy documents produce degenerate 1–2-node PageIndex trees, neutralising its hierarchical-reasoning advantage; its cross-document failures are downstream synthesis errors and needless abstentions, not retrieval misses (its retrieval Hit@5 equals Normal's). The generalisable conclusion is a **conditional one**: reasoning-based retrieval is worth its cost only for large, hierarchically-structured documents; on flat corpora, vector retrieval is both cheaper and more accurate. This structure-dependence — rather than any fixed ranking — is the robust, transferable finding, and is itself the answer to whether the study is "just a case study."

---

## Related
- [[2026-07-06_corpus2-nestle-ingestion]] — ingestion + test-set build
- [[2026-06-03_routing-benchmark-v2-per-type-matrix]] — corpus-1 baseline
- [[2026-06-17_cost-analysis-pageindex-justified]] — corpus-1 cost/latency
- [[PageIndex-Paradigm]] — the paradigm whose structure-dependence this quantifies
- [[2026-07-06_full-ablation-run-and-significance-tests]] — corpus-1 significance
