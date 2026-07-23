---
name: 2026-07-22-corpus2-human-annotation-gpt51
description: Professor Rec 2 (human validation) replicated for corpus 2 on the gpt-5.1 judge — the last piece of corpus-2 test parity. 300 correctness items + 119 stratified citation items graded BLIND by one human annotator. Correctness judge 93.7% agreement (F1 CORRECT 0.966 / INCORRECT 0.965 / PARTIAL 0.558); independent citation verifier 85.8% population-adjusted (GREEN 91.7% / YELLOW 57.4% / RED 100% on all 22). Essentially identical to corpus 1's gpt-5.4 numbers (94.3% / 88.9%) — which CLOSES the hole opened by the Azure model retirement: both judges are now independently human-validated, across two corpora and two models. Same signature pattern reproduces: near-perfect on clear classes, weak on the ambiguous PARTIAL/YELLOW middle. Only 2nd-annotator Kappa remains outstanding (same gap on both corpora).
metadata:
  type: finding
---

# Finding: Corpus-2 Human Annotation — the gpt-5.1 judge validated at 93.7% / 85.8%

**Date**: 2026-07-22 (Stage 0 ran 2026-07-21; Stages 1–5 on 2026-07-22)
**Context**: Professor Rec 2 (human validation) applied to corpus 2 — the final piece of corpus-2 test parity. This mattered more than a routine replication because **the judge model changed**: corpus 1's validation covered the now-retired **gpt-5.4** judge ([[project-azure-model-switch-20260714]]), leaving the **gpt-5.1** judge that produced every corpus-2 number formally unvalidated. An examiner could legitimately ask *"you validated the old judge — how do you know the new one is as good?"* This answers that.
**Data**: `results/human_annotation_agreement_corpus2.json` · queues + raw grades in `data/test_set/*_corpus2.json`
**Scripts**: all 6 annotation-pipeline stages made corpus-aware this session via a `--corpus` flag (corpus 1 untouched by default): [`_build_human_annotation_sample.py`](../../_build_human_annotation_sample.py), [`_verify_citations_independently.py`](../../_verify_citations_independently.py), [`_build_review_queues.py`](../../_build_review_queues.py), [`_build_citation_subset.py`](../../_build_citation_subset.py), [`_annotate.py`](../../_annotate.py), [`_compute_annotation_agreement.py`](../../_compute_annotation_agreement.py)

---

## Method (identical discipline to corpus 1)

| Stage | What | Scale |
|---|---|---|
| 0 | Regenerate answers on corpus-2 stores + gpt-5.1, capturing answer + full cited source text; system's own grades diverted to a **hidden** answer key | **300** (100 Q × 3 modes) |
| 1–2 | **Independent** claim verification: re-retrieve evidence for each *claim text itself* via full-corpus Normal RAG (not trusting what the answer cited), then gpt-5.1 GREEN/YELLOW/RED **×3 self-consistency**, majority wins | **610 claims** (609 usable, 1 API error) |
| 3 | Build BLIND, shuffled review queues (no system grades shown) + stratified citation subset | 300 + 119 |
| 4 | **Human grades blind** (annotator `yogi`) | 300 + 119 |
| 5 | Agreement + per-class P/R/F1 (+ Kappa if ≥2 annotators) | — |

**Verifier verdict distribution (all 609 claims)**: 477 GREEN / 110 YELLOW / 22 RED; 17 ensemble disagreements (2.8%).

**Why the citation subset is 119, not 609**: random sampling would yield ~95 GREEN / ~4 RED — far too few hard cases for a meaningful per-class F1. The stratified sampler takes **all 22 RED + all 17 disagreements + 61 YELLOW + 36 GREEN**. Raw agreement on this deliberately-hard sample is therefore *not* population-representative, so it is **reweighted by true class prevalence** (same treatment as corpus 1).

---

## Results

### Correctness judge — 93.7% agreement (n = 300)

| Class | Precision | Recall | F1 | n |
|---|---|---|---|---|
| CORRECT | 0.951 | 0.983 | **0.966** | 176 |
| INCORRECT | 0.932 | 1.000 | **0.965** | 96 |
| PARTIAL | 0.800 | 0.429 | **0.558** | 28 |

### Citation verifier — 85.8% population-adjusted (75.6% raw on the stratified sample)

| Class | Population prevalence | Agreement |
|---|---|---|
| GREEN | 78.3% | 91.7% |
| YELLOW | 18.1% | 57.4% |
| RED | 3.6% | **100%** (22/22) |

### Cross-corpus comparison — the headline

| | Corpus 1 (gpt-5.4 judge) | Corpus 2 (gpt-5.1 judge) |
|---|---|---|
| **Correctness agreement** | 94.3% | **93.7%** |
| **Citation (pop-adjusted)** | 88.9% | **85.8%** |
| CORRECT F1 | 0.972 | 0.966 |
| INCORRECT F1 | 0.954 | 0.965 |
| PARTIAL F1 | 0.429 | **0.558** |
| YELLOW agreement | 26.3% | **57.4%** |

**Both judges are now independently human-validated at ~94% (correctness) and ~86–89% (citations), across two corpora and two generator models.** The model-retirement gap is closed.

---

## The number deliberately NOT used as the headline (and why)

`human_annotation_agreement_corpus2.json` also contains **"LLM citation judge vs human = 52.1%"**. Corpus 1 produced the analogous 50.4% and likewise excluded it. It is **confounded, not a quality signal**:

1. **Different evidence.** The human graded each claim against evidence the *independent verifier* located by re-searching the whole corpus. The *original* citation judge graded that claim against whatever source the answer happened to cite. The two were looking at different text, so disagreement is expected by construction.
2. **Stratified on the wrong key.** The 119-item subset was stratified on the *verifier's* verdicts, biasing that particular comparison further.

The defensible measure is therefore **verifier vs. human (85.8% population-adjusted)**. The 52.1% is recorded openly here rather than buried, so a reader who opens the raw JSON finds it already accounted for.

---

## Two notable results

1. **RED = 100% agreement (22/22).** Every time the verifier judged a claim unsupported by anything in the corpus, the human agreed. This is the highest-stakes class — it means **hallucination detection is trustworthy**, which is the core promise of Contribution 2.
2. **The ambiguous middle improved but remains the weak spot**: PARTIAL F1 0.429 → 0.558, YELLOW 26.3% → 57.4%. Still the lowest class on both corpora. This is now a **two-corpus, two-model confirmed pattern**, not a one-off: automated grading is reliable on clear-cut cases (which dominate) and least reliable exactly where human judgement is also least consistent — humans collapse the middle into decisive calls.

---

## Caveats
- **One annotator** → no Cohen's Kappa. Identical outstanding gap on both corpora; tooling supports it via `--annotator` (~50–100 overlapping items would suffice).
- Citation agreement is **population-adjusted from a stratified sample**, not a raw population measurement — stated explicitly, same as corpus 1.
- 1 of 610 claims lost to a transient Azure error (0.2%); excluded from the queue.
- All corpus-2 numbers are **gpt-5.1** and are never merged with gpt-5.4 tables.

## Engineering note (worth recording)
Stage 0 originally wrote its output **only at the very end**, and had no per-item timeout. Under Azure's instability it hung twice and lost ~180 items of in-memory work both times. It was hardened with a **200s per-item timeout** (a stuck call is skipped, not fatal) plus **incremental save + resume** keyed on `(mode, question_id)` with deterministic `HA-` ids. The rebuilt run then survived **5 timeouts**, and a single re-invocation resumed and filled all 5 → a clean 300/300. Lesson, consistent with the earlier ablation data-loss incident: **any long LLM batch must save incrementally and be resumable** — the cost of adding it is minutes; the cost of omitting it is the whole run.

---

## Related
- [[2026-07-06_human-annotation-judge-validation]] — the corpus-1 validation this replicates
- [[2026-07-21_corpus2-ablation-gpt51]] — the corpus-2 ablation battery this completes
- [[2026-07-18_corpus2-v2-stress-eval-gpt51]] — the v2 benchmark these 300 answers were regenerated from
- [[project-azure-model-switch-20260714]] — why re-validating on gpt-5.1 was necessary
