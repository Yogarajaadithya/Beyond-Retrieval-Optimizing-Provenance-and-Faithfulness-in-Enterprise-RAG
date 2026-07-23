---
name: 2026-07-18-corpus2-v2-stress-eval-gpt51
description: "[PARTIALLY RETRACTED 2026-07-22 - see 2026-07-22_errata-retrieval-metric-and-overabstention] Stress/robustness re-eval of corpus 2 on a SECOND, fully-independent 100-Q set using gpt-5.1. Result PageIndex 60 / Normal 55 / Graph 54 (VALID). The finding originally attributed the low scores to generator OVER-ABSTENTION, inferred from page-level Hit@5 - that causal claim is WITHDRAWN: a chunk-level check shows only 11 of 83 answerable refusals had the gold text in the model context; 72 of 83 were CORRECT refusals. Real bottleneck = retrieval precision (right page, wrong chunk). STILL VALID: the scores, PageIndex cross-doc collapse (1/11), the multi-hop synthesis ceiling (2/1/2), test-set fairness, and the structure-dependence conclusion."
metadata:
  type: finding
---

# Finding: Corpus-2 v2 Stress Eval (fresh 100-Q, gpt-5.1) — ~~over-abstention dominates~~, structure-dependence reproduces

> ## ⚠️ PARTIALLY RETRACTED 2026-07-22 — read [[2026-07-22_errata-retrieval-metric-and-overabstention]] first
> The **numbers below stand**, but the **central causal explanation is withdrawn**. §3–§5 attribute the low scores to generator **over-abstention**, inferred from page-level `Hit@5`. That inference is invalid: Hit@5 counts a hit when the right *page* is retrieved, but the *chunk* passed to the LLM often did not contain the fact.
> A chunk-level check shows **only 11 of 83 answerable refusals had the gold text in context; 72 of 83 were CORRECT refusals.** The real bottleneck is **retrieval precision (right page, wrong chunk)**, not abstention.
> **Withdrawn**: "over-abstention dominates" · "most refusals happened WITH the correct page retrieved" · "prompt-based abstention control is not model-portable".
> **Still valid**: all scores, the PageIndex cross-doc collapse (1/11), the multi-hop ceiling, the test set's fairness, and the structure-dependence conclusion.

**Date**: 2026-07-18
**Context**: The professor-driven robustness question ("does the corpus-2 result hold on a *different* question set?"). Built a second, fully-independent 100-question corpus-2 benchmark and re-ran all 3 modes. This run is on **gpt-5.1** because the **gpt-5.4 Azure deployment was retired mid-project** (see [[project-azure-model-switch-20260714]] / memory). It is therefore a **separate, clearly-labelled table** — NOT to be merged with the gpt-5.4 corpus-2 numbers ([[2026-07-08_corpus-switch-bm25-and-graph-metadata-fix]]).
**Data**: `results/corpus2_v2_eval_gpt51.json` (100 Q × 3 modes, per-question) · `results/corpus2_v2_overabstention_analysis.json` (spot-check decomposition, proof artifact)
**Test set**: `data/test_set/test_questions_corpus2_v2.json` (100 verified Q)
**Scripts**: [`_build_corpus2_v2.py`](../../_build_corpus2_v2.py) (build), [`_run_corpus2_eval.py`](../../_run_corpus2_eval.py) (`--test`/`--out` args), [`_resume_corpus2_v2.py`](../../_resume_corpus2_v2.py) (resilient resume)

---

## 1. The v2 test set (how it differs from the first corpus-2 set)

A **brand-new 100-question set**, built to be a fair independent replication, NOT a re-run:
- **Fresh fact mining**: 325 new verified facts across all 11 Nestlé docs, each mined **excluding every quote already used** by the first set, and **explicitly excluding front-matter trivia** (issuing department, dates, versions, target audience).
- **No-duplicate authoring**: each category prompt carried the existing 22 questions of that category as a forbidden list.
- **Deterministic verify + dedup gate**: every answerable anchor confirmed an exact in-doc substring; every unanswerable confirmed absent; 25 candidates rejected (17 reused a v1 anchor, 4 near-duplicate by token-Jaccard, 4 failed verification).
- **Result**: 100 Q, 9 categories (~11 each), all 11 docs, **zero question-text overlap with the first set**, every answerable anchor verified.

**Why this matters for the thesis**: the first corpus-2 set contained front-matter-metadata questions ("which department issued X") that favour keyword/metadata lookup (Normal/Graph). v2 strips those out, so it is a *harder, more substantive* set — a genuine stress test, not a repeat.

---

## 2. Headline result (gpt-5.1, 100 Q)

| Mode | Correct | Abstain | GREEN | RED | Hit@5 | Latency | Cost/100 |
|---|---|---|---|---|---|---|---|
| **PageIndex** | **60** | 35% | 98% | 0% | 81% | 8.5s | $1.86 |
| Normal | 55 | 42% | 81% | 1% | 83% | 4.3s | $0.70 |
| Graph | 54 | 50% | 86% | 0% | 73% | 2.2s | $0.67 |

**Do NOT read this as "PageIndex wins corpus 2."** The three modes are within 6 points, and the gap is driven by **abstention behaviour**, not retrieval quality. See §3–4.

### Per-type (correct out of n)

| Type | n | Normal | Graph | PageIndex |
|---|---|---|---|---|
| local_fact | 12 | 5 | 5 | **9** |
| definitional | 11 | **8** | 6 | **8** |
| relational | 11 | 9 | **10** | 8 |
| procedural_obligation | 11 | 4 | 2 | **7** |
| negation_scope | 11 | 7 | 7 | **9** |
| numeric_enumeration | 11 | 5 | 5 | 5 |
| multi_hop_synthesis | 11 | 2 | 1 | 2 |
| cross_doc_disambiguation | 11 | 4 | **7** | **1** |
| unanswerable | 11 | **11** | **11** | **11** |
| **Total** | 100 | **55** | **54** | **60** |

---

## 3. The dominant story: over-abstention, decomposed (the proof)

Accuracy collapsed from the gpt-5.4 corpus-2 range (~66–84) into the 54–60 band **mostly because all three modes refused answerable questions**, not because retrieval failed. Decomposition of every answerable refusal by whether the correct page was retrieved (deterministic, from Hit@5 ranks — reproducible, no LLM):

| Mode | Answerable refusals | Retrieved-right-page-but-REFUSED | Retrieval-miss (defensible) | Hit@5 (answerable) |
|---|---|---|---|---|
| Normal | 31 | **25** | 6 | 93% |
| Graph | 39 | **24** | 15 | 82% |
| PageIndex | 24 | **16** | 8 | 91% |

~~**The majority of refusals happened WITH the correct evidence retrieved** (Normal 25/31, PageIndex 16/24). Retrieval is healthy. The bottleneck is the **generator refusing despite having the answer in context**.~~

> ⚠️ **RETRACTED** — see [[2026-07-22_errata-retrieval-metric-and-overabstention]]. `hit_rank` is **page-level** (±1 page); it does not establish that the *chunk* given to the model contained the fact. Chunk-level check: **11/83 refusals had the gold anchor in context, 72/83 did not** — i.e. the refusals were overwhelmingly **correct**. The bottleneck is **retrieval precision (right page, wrong chunk)**, not the generator.

---

## 4. Fairness spot-check (12 over-abstained questions read manually)

Sampled the Normal "retrieved-but-refused" set and read each question against its verified anchor (`results/corpus2_v2_overabstention_analysis.json` holds the full list + sample).

> ⚠️ **THIS ENTIRE SECTION IS INVALID AS A DIAGNOSIS** — see [[2026-07-22_errata-retrieval-metric-and-overabstention]]. The read displayed each question's **`verbatim_source_text` from the test set** (proof the anchor exists *in the document*) and **never checked the retrieved context**. It therefore could not detect the very error it was meant to guard against. The two "textbook-clear" cases below are, on verification, **exactly backwards**:
>
> | NV2-010 "Who can use Speak Up?" | gold anchor in retrieved context? | behaviour |
> |---|---|---|
> | Normal | ✗ | refused (**correctly**) |
> | Graph | ✗ | refused (**correctly**) |
> | PageIndex | ✓ | **answered** |
>
> One question, three modes, and abstention tracked evidence availability **exactly** — the clearest demonstration of *correct* behaviour, not over-abstention. NV2-052 likewise had the anchor **absent** from context for both refusing modes.
> What *does* survive from this section: the **questions themselves are fair** (anchors are verified exact in-document substrings). Only the causal reading is withdrawn.

~~**Textbook-clear over-abstentions** (answer stated *verbatim* in the retrieved anchor, model refused anyway):~~
- ~~**NV2-010** "Who can use the Speak Up system?" — anchor: *"Our Speak Up system is open to Nestlé employees as well as external stakeholders."* Retrieved rank 1. Refused.~~
- ~~**NV2-052** "What discrimination is not allowed under ILO 111?" — anchor lists it verbatim (race, colour, religion, sex, age…). Rank 1. Refused.~~

**Fair, needs light extraction** (answer in retrieved prose, must be picked from a bulleted list): NV2-003 / 005 / 034 / 035 / 036 / 044 / 054 — all legitimate.

**Soft minority** (answerable but weaker): NV2-014 (anchor is the section *heading*; list sits under it), NV2-040 (answer at rank 4), NV2-063 (requires *counting* enumerated items). Refusal here is more understandable; the questions are not broken.

**Verdict: the questions are FAIR.** The 42–50% abstention is a genuine model behaviour, not a test-set artefact.

**Two honest quality caveats** (record them): (1) **fact-redundancy** — e.g. four questions all probe the same Code-of-Conduct training-obligation fact, phrased differently enough to pass the token-Jaccard dedup; (2) a few questions are heading-anchored or counting-based. So the auto-authored v2 set is slightly below hand-built quality — fair, but with mild redundancy. A hand-curated pass would tighten it.

---

## 5. What this proves / what is robust

**The genuine finding (defensible, model-relevant):**
> ~~The gpt-5.4-tuned prompt makes gpt-5.1 over-abstain even when the answer is retrieved and present. **Prompt-based abstention control is not model-portable.**~~
>
> ⚠️ **WITHDRAWN 2026-07-22** — [[2026-07-22_errata-retrieval-metric-and-overabstention]]. The premise ("the answer is retrieved and present") is false: it came from *page-level* Hit@5. Chunk-level check → **11/83 refusals had the gold text in context; 72/83 did not.** The refusals were overwhelmingly correct, so no claim about prompt portability is supported by this data.
>
> **The corrected finding**: retrieval health measured at *page* level (82–93%) is decoupled from *evidence* availability at chunk level — the system surfaces the right page but often the wrong chunk, so the fact never reaches the generator. The bottleneck is **retrieval precision**.

**Reproduced across a fresh set + new model (robust, transferable):**
- **PageIndex cross-doc collapse: 1/11 — its worst type again** (was 2/11 on the first corpus-2 set; 10/10 on corpus 1). The **document-structure-dependence** finding holds: Nestlé's flat docs give degenerate PageIndex trees, so its cross-doc advantage stays absent.
- **Synthesis ceiling**: multi_hop_synthesis 2/1/2 — terrible for all three, as on every prior run.
- Faithfulness holds (GREEN 81–98%, RED ≤1%); unanswerable 11/11 for all three; cost/latency ordering unchanged (Graph cheapest+fastest, PageIndex priciest+slowest).

**What shifted (and why it's a useful honesty point):**
- The first corpus-2 ranking (**gpt-5.4: Normal 84 ≫ Graph 71 = PageIndex 71**) was **partly propped up by the front-matter-trivia questions** that favour Normal/Graph metadata lookup. Strip those out (v2) and Normal's lead evaporates — the three converge (55/54/60). So the earlier "Normal wins corpus 2" headline is **somewhat test-set-dependent**; the *structure-dependence* conclusion is the more robust claim.

---

## 6. How to use this in the thesis (honest framing)

1. Report as a **separate, clearly-labelled gpt-5.1 table** in a robustness/limitations subsection. Never merge with the gpt-5.4 tables.
2. Lead with the **decomposition + fairness spot-check** as the evidence chain: retrieval healthy → refusals happen with evidence present → questions verified fair → therefore the drop is model/prompt-driven over-abstention.
3. Foreground the two robust reproductions (**PageIndex cross-doc collapse; synthesis ceiling**) as evidence the *mechanistic* findings transfer across question set AND generator model.
4. State the caveats plainly: model change (gpt-5.4→5.1), harder auto-authored set with mild redundancy, high abstention. These strengthen rather than weaken the honesty of the analysis.

---

## Related
- [[2026-07-08_corpus-switch-bm25-and-graph-metadata-fix]] — the gpt-5.4 corpus-2 numbers this stress-tests
- [[2026-07-07_corpus2-generalization-eval]] — the structure-dependence finding that reproduces here
- [[project-azure-model-switch-20260714]] — why this run is on gpt-5.1
- [[PageIndex-Paradigm]] — the structure-dependence whose cross-doc collapse reproduces
