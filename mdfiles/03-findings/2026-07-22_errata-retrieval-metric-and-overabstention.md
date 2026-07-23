---
name: 2026-07-22-errata-retrieval-metric-and-overabstention
description: "ERRATUM + methodological finding. The 2026-07-18 claim that corpus-2's low gpt-5.1 scores were caused by generator OVER-ABSTENTION is RETRACTED. It rested on page-level Hit@5, which counts a hit when the right PAGE is retrieved — but the chunk actually passed to the LLM often did not contain the fact. A chunk-level 'gold-anchor-in-retrieved-context' check shows only 11 of 83 answerable refusals had the evidence in context; 72 of 83 were CORRECT refusals. The real bottleneck is RETRIEVAL PRECISION (right page, wrong chunk), not abstention. The corollary claim 'prompt-based abstention control is not model-portable' is withdrawn. Project-wide scope: every Hit@k figure in the thesis measures page-retrieval, not evidence-retrieval, and overstates usable-evidence recall."
metadata:
  type: finding
---

# Erratum: page-level Hit@k ≠ evidence availability — the corpus-2 "over-abstention" diagnosis was wrong

**Date**: 2026-07-22
**Status**: **Retracts the central causal claim of [[2026-07-18_corpus2-v2-stress-eval-gpt51]].** The *numbers* in that finding stand; the *explanation* does not.
**Trigger**: preparing a fix for corpus-2's low scores, a check was run on whether refused questions actually had the answer in the model's context. They mostly did not.

---

## 1. What was claimed (and is now withdrawn)

The 2026-07-18 finding stated:

> *"Most refusals happened WITH the correct page retrieved (Normal 25/31, PageIndex 16/24), so the accuracy drop is a genuine gpt-5.1 over-abstention under the gpt-5.4-tuned prompt — prompt-based abstention control is not model-portable."*

**Both the causal claim and its corollary are retracted.**

## 2. Why it was wrong — the measurement error

The decomposition used **`hit_rank`**, derived from `_hit_rank()`, which scores a retrieval as a hit when a retrieved source matches the ground-truth `(doc_name, page_number)` **within ±1 page**. That is a **page-level** metric.

But a page contains **multiple chunks**, and only one of them holds the fact. The system passes *chunks*, not pages, to the LLM. So "the correct page was retrieved" is fully compatible with **"the fact was never in the model's context."** The inference from page-hit → evidence-present is invalid, and that is the inference the finding rested on.

Compounding it: the supporting "12-question manual fairness read" displayed each question's **`verbatim_source_text` from the test set** — i.e. proof the anchor exists *in the document* — and never checked the **retrieved context**. It therefore could not have detected the error it was meant to guard against.

## 3. The correct measurement

Chunk-level check: does the gold anchor text actually appear in the concatenated retrieved sources the model saw?

| Of the 83 answerable refusals (300 answers, corpus-2 v2, gpt-5.1) | Count |
|---|---|
| Gold anchor **was** in retrieved context → genuine over-abstention | **11** |
| Gold anchor **NOT** in retrieved context → **correct refusal** | **72** |

**Control**: 75% of *answered* questions did have the anchor in context — so the check discriminates properly rather than trivially failing.

**The system was refusing correctly in ~87% of cases.** Its abstention discipline is working as designed (and unanswerable remains 11/11).

### The decisive natural experiment — NV2-010

*"Who can use Nestlé's Speak Up system?"* — one question, three modes:

| Mode | Gold anchor in retrieved context? | Behaviour |
|---|---|---|
| Normal | ✗ | refused |
| Graph | ✗ | refused |
| PageIndex | ✓ | **answered** |

Abstention tracked evidence availability **exactly**. This single case was previously cited as the clearest proof of over-abstention; it is in fact the clearest proof of correct behaviour.

## 4. What is now believed

**The bottleneck is retrieval precision, not generation.** The system retrieves the right *page* but frequently not the right *chunk*, so the answer never reaches the model. Candidate causes, to be tested next: insufficient `top_k`/`candidate_k` depth; corpus-2 chunk granularity (~3.3 chunks/page vs corpus 1's ~6); or ranking placing the gold chunk below the cut.

**This changes the fix, and the change matters.** The previously-planned remedy — softening the abstention prompt — would have been **actively harmful**: it would have pushed the model to answer *without evidence in context*, converting correct refusals into hallucinations. It would have raised the accuracy score while destroying the citation-faithfulness results that Contribution 2 depends on. Improving retrieval raises accuracy and faithfulness **together**.

## 5. Scope — this is not confined to corpus 2

**Every Hit@k figure in the thesis is a page-level metric** and therefore overstates *usable-evidence* recall. This includes the headline Phase-C result "Graph RAG retrieval Hit@5 71% → 92%" ([[2026-06-02_phaseC-abstention-and-retrieval-metrics]]) and the per-corpus Hit@5 values (82–93%). Those numbers are not *wrong*, but they answer **"was the right page surfaced?"**, not **"did the model receive the fact?"** — and the two diverge substantially.

Consequences to carry into the thesis:
- Report Hit@k explicitly as **page-level retrieval**, and add an **anchor-in-context (evidence-level) recall** metric alongside it.
- Re-examine the "retrieval is near-ceiling; the residual gap is synthesis" conclusion — part of what was attributed to synthesis may in fact be evidence never reaching the generator.

## 6. Methodological lesson (thesis-worthy in its own right)

> A retrieval metric defined at the wrong granularity can invert a system diagnosis. Page-level Hit@k made a *retrieval* failure look like a *generation* failure, and pointed at a "fix" that would have degraded faithfulness while improving the headline score. Evidence-level verification — *is the gold text in the context window the model actually saw?* — is the metric that supports causal claims about generator behaviour.

Process failure worth recording honestly: the wrong conclusion was written into five tracker files **before** the chunk-level check was run. The corrective discipline is to **verify the causal claim at the granularity of the claim itself** before documenting it.

---

## 7. What still stands from 2026-07-18

Unaffected — these were measured directly, not inferred from Hit@5:
- The scores: **PageIndex 60 / Normal 55 / Graph 54** (gpt-5.1, v2 set).
- **PageIndex cross-doc collapse (1/11)** and the **multi-hop synthesis ceiling (2/1/2)**.
- The test set's fairness (quotes are verified exact substrings) and the **structure-dependence** conclusion.
- All ablation, significance, cost/latency and human-annotation results, none of which used this inference.

**Withdrawn**: "over-abstention dominates"; "most refusals happened with evidence retrieved"; "prompt-based abstention control is not model-portable."

## Related
- [[2026-07-18_corpus2-v2-stress-eval-gpt51]] — the finding this corrects
- [[2026-06-02_phaseC-abstention-and-retrieval-metrics]] — where the page-level Hit@k metric originates
- [[2026-07-21_corpus2-ablation-gpt51]] — its "compression effect" section inherits the same misattribution
