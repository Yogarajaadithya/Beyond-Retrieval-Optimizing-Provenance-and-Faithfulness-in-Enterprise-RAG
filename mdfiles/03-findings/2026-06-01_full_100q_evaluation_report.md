---
name: 2026-06-01-full-100q-evaluation-report
description: First full 100-question correctness evaluation of all 3 RAG paradigms against verified ground truth. PageIndex 86/100, Normal 74/100, Graph 48/100. PageIndex wins 4 of 5 question categories; Graph wins only unanswerable (honest abstention). Includes a discovered ground-truth erratum (TQ-092) surfaced by cross-model agreement.
metadata:
  type: finding
---

# Finding: Full 100-Question Correctness Evaluation — Normal vs Graph vs PageIndex ✅

**Date**: 2026-06-01
**Scope**: 100 verified questions × 3 paradigms = 300 answers, each graded for **correctness against ground truth** (CORRECT / PARTIAL / INCORRECT) + G/Y/R citation faithfulness + abstention.
**Run**: [`_run_full_eval_100.py`](../../_run_full_eval_100.py), background, 0 errors. Raw: [`data/test_set/_full_100_results.json`](../../data/test_set/_full_100_results.json). Corrected aggregate: [`results/full_100_eval_2026-06-01.json`](../../results/full_100_eval_2026-06-01.json).
**Test set**: [`data/test_set/test_questions.json`](../../data/test_set/test_questions.json) — 100 questions, every answerable one's `verbatim_source_text` confirmed in-source, every unanswerable confirmed absent from the corpus. This is the **first evaluation with true correctness grading** (prior pilots/diagnostics measured only abstention + citation faithfulness, not correctness vs a known answer).

---

## Headline — how many of 100 each mode got right

| Mode | ✅ CORRECT | 🟡 PARTIAL | ❌ INCORRECT | **Accuracy** |
|---|---:|---:|---:|---:|
| **PageIndex** | **86** | 5 | 9 | **86 %** 🏆 |
| **Normal RAG** | 74 | 11 | 15 | 74 % |
| **Graph RAG** | 48 | 17 | 35 | 48 % |

*(Figures are erratum-corrected — see §Erratum below. Raw run before correction: PageIndex 85, Normal 73, Graph 47.)*

If PARTIAL is given half credit: PageIndex **88.5/100**, Normal **79.5/100**, Graph **56.5/100**.

---

## Which mode wins which question type

| Category | size | Normal | Graph | PageIndex | **Winner** |
|---|---:|---:|---:|---:|---|
| **factual** | 31 | 23 | 15 | **28** | 🏆 PageIndex |
| **relational** | 30 | 19 | 10 | **25** | 🏆 PageIndex |
| **multi_hop** | 20 | 17 | 11 | **18** | 🏆 PageIndex |
| **ambiguous** (negation/scope) | 10 | 8 | 4 | **10** | 🏆 PageIndex |
| **unanswerable** | 9 | 7 | **8** | 5 | 🏆 Graph RAG |

**PageIndex wins 4 of 5 categories outright** (and ties-or-leads everywhere it answers). **Graph RAG wins only the unanswerable category** — its honest-abstention discipline (Pillar 4 PPR's "no graph path → refuse") is the one place its conservatism is an asset.

### The single sentence for the thesis

> *"On a 100-question verified benchmark over a 12-document enterprise policy corpus, reasoning-based PageIndex achieved 86 % correctness and won every answerable query category; vector-based Normal RAG reached 74 %; and fully-vectorless Graph RAG reached 48 %, excelling only at correctly refusing unanswerable questions. The result inverts the naive expectation that a knowledge-graph paradigm dominates relational queries — at this corpus scale, structural tree-reasoning dominates, while graph retrieval's entity-mediation ceiling caps its recall."*

---

## Why Graph RAG scored lowest (this is a finding, not a failure)

Graph RAG's 48 % is the headline surprise, but it is **consistent with everything the project has documented**:

1. **The benchmark is verbatim-grounded in body-text facts** — specific numbers, deadlines, eligibility rules, defined terms buried in policy prose. That is precisely the [[Body-Text-Rule-Limitation|F3-untagged]] territory and the factual-attribute-query weakness: entity-mediated retrieval can only answer from what was extracted as entities/relationships, and most of these facts live in prose, not in the graph's `:RELATES_TO` structure.
2. **Graph RAG abstained on 28/100** (vs Normal 15, PageIndex 8). Most of its INCORRECTs are *honest abstentions on answerable questions* — the Treatment-B citation-discipline tradeoff (it refuses rather than over-claim). It is **wrong by omission, not by hallucination**: its citation faithfulness stays respectable (73 % green / 6 % red).
3. **Where Graph RAG is anchored on a named entity it still does well** — but the 100-question set is deliberately broad, and most questions are not entity-anchored.

This is the thesis's per-paradigm-strengths story landing with hard numbers: **Graph RAG is a precision-favoring, abstention-prone paradigm whose reach is capped by what entity extraction captured.** It is the right tool for entity-relational questions and for *knowing when it doesn't know* — not for broad factual recall over prose.

---

## Citation faithfulness (G/Y/R) — quality of the answers that were given

| Mode | cited claims | 🟢 GREEN | 🟡 YELLOW | 🔴 RED |
|---|---:|---:|---:|---:|
| **PageIndex** | 398 | **86 %** | 12 % | **1 %** |
| **Normal RAG** | 314 | 80 % | 16 % | 2 % |
| **Graph RAG** | 523 | 73 % | 19 % | 6 % |

PageIndex is best on *both* correctness and citation faithfulness. Graph RAG emits the most claims per answer (523 across fewer answered questions) and carries the highest RED rate (6 %) — the residual cross-source over-claim tendency, even post-Treatment-B. Normal RAG is the clean middle.

---

## Correctness by difficulty

| Difficulty | Normal | Graph | PageIndex |
|---|---|---|---|
| easy (13) | 11 | 7 | **12** |
| medium (49) | 36 | 25 | **41** |
| hard (38) | 26 | 15 | **32** |

PageIndex leads at every difficulty tier — most strikingly on **hard** questions (32/38 = 84 %), where Graph RAG collapses to 15/38 = 39 %. The harder the question (more prose-buried, more multi-step), the wider PageIndex's lead.

---

## Latency / cost tradeoff

| Mode | avg latency | max latency | LLM calls/query |
|---|---:|---:|---:|
| Normal RAG | 3.6 s | 8.8 s | 1 |
| Graph RAG | 4.0 s | 14.4 s | 1 |
| **PageIndex** | **11.4 s** | **100.8 s** | 2 |

PageIndex buys its accuracy with a **~3× average latency tax** and the recurring **51-tool-cliff outlier** (one query at 100.8 s on the 185-node Faculty Handbook tree). The thesis's cost-accuracy framing holds: PageIndex is the most accurate and the most expensive; Normal RAG is the speed/cost floor; Graph RAG is fast but accuracy-capped.

---

## Consensus questions

- **All 3 modes CORRECT: 39 / 100** — the "easy core" any paradigm handles (clear entity-anchored or distinctly-phrased facts).
- **All 3 modes INCORRECT: 2 / 100**:
  - **TQ-014** (SPG 601.07 issue date + owner): the answer is in a *metadata block* on p3 (Date Issued: May 31, 1990). Normal + Graph honestly abstained; PageIndex confabulated a wrong date (Jan 1, 1991). Metadata blocks are a blind spot for all three.
  - **TQ-024** (CCL divided into ten categories): the answer *is* in Doc 2 but inside a **table on p19**. All three abstained — a genuine table-retrieval failure mode worth noting (none of the three retrieves tabular content well).

These two are legitimate hard-retrieval cases (metadata blocks + tables), not test-set errors — a useful "what all paradigms struggle with" finding.

---

## Erratum (transparency) — TQ-092

The evaluation **surfaced one ground-truth labeling error in the test set**, and it surfaced it the right way: *all three models agreed against the label.*

- **TQ-092** was authored as **unanswerable** ("How many years of continuous service for sabbatical eligibility?"). All three models answered "six years (12 terms)" and were marked INCORRECT for "confabulating."
- On inspection, the answer **is in the corpus** — Faculty Handbook p109, §16.B.1: *"Members of the tenured faculty who have completed six years (12 terms) of service in the professorial rank … are eligible to apply for sabbatical leave."*
- My absence-verification checked for exact phrases (e.g. "sabbatical eligibility years") which weren't present, but the *concept* is covered with different wording — a limitation of phrase-level absence checking.
- **Correction applied**: TQ-092 reclassified unanswerable → factual; the three answers re-graded CORRECT. Net effect: factual 30→31, unanswerable 10→9; each mode +1 CORRECT (the corrected headline figures above already include this).

**Methodological value**: this is exactly why correctness grading against ground truth (not just abstention) matters, and why cross-model agreement is a useful label-audit signal — *when every paradigm disagrees with the label, suspect the label.* It also validates the user's instinct to keep human spot-check on the unanswerable class specifically (the one class self-verification can't fully guarantee, since proving absence is harder than proving presence).

---

## What this changes vs the earlier diagnostics

The 14-question pilot and 60-question diagnostic measured **abstention + citation faithfulness** but could not measure **correctness** (no ground truth). This run adds the missing axis and **confirms + sharpens** the prior signatures:

| Signal | 60-Q diagnostic (faithfulness/abstention) | 100-Q eval (correctness) |
|---|---|---|
| PageIndex best green rate | ✅ 74.9 % | ✅ now also best **correctness** 86 % |
| Graph perfect unanswerable abstention | ✅ 8/8 | ✅ still best on unanswerable (8/9) |
| Graph over-conservative | ✅ 42/60 answered | ✅ confirmed: 28/100 abstentions, 48 % correct |
| PageIndex latency tax / 51-tool cliff | ✅ 107 s outlier | ✅ 100.8 s outlier reproduced |

The story is stable across three independent evaluation rounds at increasing scale.

---

## Implications for the thesis

1. **Headline ablation result is in hand**: a clean, ground-truth-graded, 100-question, 3-paradigm comparison with per-category winners. This is the spine of the Evaluation chapter.
2. **The relational-query surprise is a genuine contribution**: the naive hypothesis ("Graph RAG wins relational") is *falsified* — PageIndex wins relational by correctness (25 vs 10). Graph RAG's relational strength is real only for *entity-anchored* relational questions; broad relational questions favor structural reasoning. This nuance is publishable.
3. **Graph RAG's value is precision + abstention, not recall** — frame it as the trustworthy-refusal paradigm, strongest where "I don't know" is the right answer.
4. **PageIndex's cost is the honest counterweight** — 3× latency + the cliff. The thesis should pair the accuracy table with the latency table so the tradeoff is explicit.
5. **The test set itself is now a deliverable** — 100 verified questions with verbatim provenance, reusable for the ablation runs (the 9 `config/experiments/` configs) and human-annotation work.

---

## Honest caveats

- **Single LLM judge for correctness** — grades came from one GPT-5.4 judge against ground truth. A human spot-check of a sample (esp. the PARTIAL grades) would strengthen the claim. Recommend the user eyeball ~15 graded answers.
- **One erratum found, others possible** — TQ-092 was caught by cross-model agreement; subtler label issues could remain in questions where models also erred. The all-3-correct (39) and all-3-incorrect (2) sets are the most label-trustworthy.
- **Not yet statistically tested** — these are raw counts. Paired McNemar's tests across modes (per the ablation plan) are the next rigor step.
- **PageIndex correctness may be slightly flattered** — it abstains least, so it "attempts" more; but its low INCORRECT (9) and high green rate (86 %) show the attempts are mostly right, not lucky.

---

## Next steps

| Step | Status |
|---|---|
| 100-question verified test set built | ✅ done ([test_questions.json](../../data/test_set/test_questions.json)) |
| Full correctness eval across 3 paradigms | ✅ done (this finding) |
| Human spot-check ~15 graded answers (esp. PARTIALs + unanswerable) | ⏳ user-gated |
| Statistical significance (paired McNemar's across modes) | ⏳ pending |
| Run the 9 `config/experiments/` ablation configs through this set | ⏳ needs `experiment_manager.py` |
| Human G/Y/R annotations (50-100 pairs) to validate the validator | ⏳ user-gated |

---

## Related

- [[2026-05-26_diagnostic_60q_failure_mode_report]] — the abstention/faithfulness diagnostic this correctness eval extends
- [[2026-05-26_cross_paradigm_faithfulness_evaluation]] — first G/Y/R cross-paradigm comparison (14 Q)
- [[2026-05-26_graph_overclaim_mitigation_experiment]] — Treatment B (the citation discipline reflected in Graph's 6 % red here)
- [[Body-Text-Rule-Limitation]] — explains Graph RAG's prose-fact ceiling that caps it at 48 %
- [[Graph-RAG-Pillar-4-PPR]] — the abstention mechanism behind Graph's unanswerable win
- [[Test-Dataset-Pilot]] — the 14-question pilot that seeded this 100-question scale-up
- [[Query-Archetype-Taxonomy]] — the archetype predictions, two of which this run falsifies

## Artifacts

- Test set: [`data/test_set/test_questions.json`](../../data/test_set/test_questions.json) (100 Q, verified)
- Raw results (300 graded answers): [`data/test_set/_full_100_results.json`](../../data/test_set/_full_100_results.json)
- Corrected aggregate: [`results/full_100_eval_2026-06-01.json`](../../results/full_100_eval_2026-06-01.json)
- Mined fact base: [`data/test_set/_mined_facts.json`](../../data/test_set/_mined_facts.json) (225 facts, 113 cross-refs)
- Runner: [`_run_full_eval_100.py`](../../_run_full_eval_100.py) · Authoring: [`_author_test_questions.py`](../../_author_test_questions.py), [`_assemble_test_set.py`](../../_assemble_test_set.py)
