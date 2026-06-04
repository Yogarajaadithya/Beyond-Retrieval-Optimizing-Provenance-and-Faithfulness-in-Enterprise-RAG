---
name: 2026-06-03-routing-benchmark-v2-per-type-matrix
description: Fresh all-new 100-question v2 benchmark (9 query types) + a fair prompt-controlled 100×3-mode eval, built to design the agentic-routing layer (Contribution 4). Per-type winner matrix is decisive — PageIndex owns synthesis/cross-doc, Graph/Normal win relational/numeric/unanswerable at ~4× less cost. A type-router would hit ~95/100 (beats all-PageIndex 91) at ~30% lower cost. No priors — the data decides.
metadata:
  type: finding
---

# Finding: Routing Benchmark v2 — Per-Type Performance Matrix (the agent's evidence base) ✅

**Date**: 2026-06-03
**Why**: The agentic router (Contribution 4) picks a mode *from the query alone*, so it needs an empirical answer to "which mode wins which question type." This required a **fresh, unbiased** benchmark (no leakage from the v1 set the system was tuned on) + a **fair** per-type evaluation. Explicit user instruction: *"don't judge anything in advance — let the results decide."*
**Benchmark**: [`data/test_set/test_questions_v2.json`](../../data/test_set/test_questions_v2.json) — 100 all-new questions, 9 types. **Method**: fair (identical hardened prompt, only retrieval differs). **Runner**: [`_run_routing_eval.py`](../../_run_routing_eval.py) → [`data/test_set/_routing_eval_v2_results.json`](../../data/test_set/_routing_eval_v2_results.json).

---

## Phase 1 — the fresh v2 test set (all-new, verified)

100 questions across **9 query types** (the routing taxonomy), authored by **12 doc-reading agents** (a two-pass [`Workflow`]; 6 of 12 failed to finalize on pass 1, re-run on pass 2 with a lighter load) reading the real corpus text, then **deterministically verified**:

- **100/100 answerable quotes confirmed as exact in-document substrings** (0 failures — a notably clean authoring pass).
- **Zero overlap with the v1 set** (max question+answer Jaccard 0.46 — topical, not duplicate).
- All 12 docs covered (Faculty Handbook 23, Compliance-ICOI 10, Export Control 9, Access Control 9, Conflict-of-Interest 8, Procurement 7, Sustainability 6, Data Privacy 6, Harassment 4, InfoSec 4, Policy Hierarchy 2, Acceptable Use 2, + 10 unanswerable). Difficulty 20 easy / 61 medium / 19 hard.
- **No routing predictions stored** — purely typed + grounded (per the no-priors instruction).

The 9 types: `local_fact`, `definitional`, `relational`, `procedural_obligation`, `negation_scope`, `numeric_enumeration`, `multi_hop_synthesis`, `cross_doc_disambiguation`, `unanswerable`. Extends [[Query-Archetype-Taxonomy]] with a router-oriented, query-surface-detectable type set.

## Phase 2 — fair 100×3 eval (only retrieval differs)

| Mode | ✅ Correct | Abstain | GREEN/RED | Avg latency | Cost/100 |
|---|---:|---:|---:|---:|---:|
| **PageIndex** | **91** | 10 | 89% / 0% | 15.4s (max 126) | $2.37 |
| **Graph** | 78 | 23 | 86% / 1% | **3.4s** | **$0.66** |
| **Normal** | 77 | 24 | 87% / 0% | 4.1s | $0.69 |

On these *fresh* questions the modes are **closer than on v1** (91/78/77 vs the v1 86/74/48) — and crucially they **diverge by type**, which is the precondition for routing to add value.

## Phase 3 — the per-type matrix (THE routing signal)

| Question type | Normal | Graph | PageIndex | Winner |
|---|---:|---:|---:|---|
| local_fact (11) | 7 | 8 | **9** | PageIndex |
| definitional (12) | 10 | 6 | **12** | PageIndex |
| **relational (12)** | **12** | **12** | 11 | Normal/Graph |
| procedural_obligation (13) | 11 | 11 | **12** | PageIndex |
| negation_scope (10) | 9 | 9 | 9 | tie |
| **numeric_enumeration (10)** | **10** | **10** | 9 | Normal/Graph |
| multi_hop_synthesis (12) | 7 | 8 | **11** | PageIndex |
| **cross_doc_disambiguation (10)** | 1 | 4 | **10** | PageIndex (essential) |
| **unanswerable (10)** | **10** | **10** | 8 | Normal/Graph |

### Key findings (empirical, no priors)

1. **PageIndex owns synthesis.** It dominates multi_hop (11), definitional (12), and especially **cross_doc_disambiguation (10 vs Normal's 1)**. The harder the reasoning, the more its tree-walk wins.
2. **The cheap/fast modes win "lookup + judgment" types** — relational (12/12), numeric (10/10), **unanswerable (10/10 vs PageIndex 8)** — at **~4× less cost and ~4–5× faster**.
3. **Retrieval ≠ synthesis (the headline).** On cross_doc, *all three retrieve the right pages* (deterministic Hit@5: Normal **10/10**) but Normal only **answers 1/10**. It *finds* the evidence and cannot *combine* it. This is the cleanest demonstration yet that the residual gap is **generation/synthesis, not retrieval** (cf. [[2026-06-02_phaseC-abstention-and-retrieval-metrics]]).
4. **Graph's definitional weakness** (6/12, worst) — definitions are prose, not entity-relations.
5. **Unanswerables clean: 0 mislabels** — no question answered by all 3. PageIndex confabulated 2 (it abstains least); Graph/Normal abstained correctly on all 10. (No v1-style erratum this time.)

## Why a router clearly wins here

Routing each type to its winner (preferring the cheaper mode on ties) gives a **type-routed oracle of ~95/100 — beating all-PageIndex (91)** — while sending **~42%** of questions (relational, numeric, negation, unanswerable) to the cheap/fast modes:
- **Cost**: ~$1.65 vs $2.37 all-PageIndex (**~30% cheaper**)
- **Latency**: those 42 questions answered in ~3.4s instead of ~15s

So routing is **more accurate AND cheaper AND faster** than always using the best single mode — the strongest possible case for Contribution 4.

### The routing table (derived, cheap-preferred on ties)
`local_fact→PageIndex · definitional→PageIndex · relational→Graph · procedural_obligation→PageIndex · negation_scope→Graph · numeric_enumeration→Graph · multi_hop_synthesis→PageIndex · cross_doc_disambiguation→PageIndex · unanswerable→Graph`

## Phase 4 — deferred (build the agent later, per user)

The matrix tells the classifier exactly what to distinguish: **synthesis / cross-doc / definitional → PageIndex; relational / numeric / abstention-likely → Graph (or Normal).** Planned design: an LLM question-type classifier → this routing table → optional RED-triggered self-correction (re-route on a hallucinated citation); evaluate the built agent on the **held-out v1 100** (clean train/test split, since routing is derived from v2).

## Honest caveats
- Correctness is **generation-noisy** (GPT-5.4 nondeterminism — see [[2026-06-02_phaseA-multichannel-retrieval-graphrag]]); the deterministic retrieval Hit@5 is the noise-free anchor.
- 100-question sample; the per-type counts (10–13 each) are small, so a 1–2 question swing per type is within noise. The *direction* (PageIndex on synthesis, cheap modes on lookup/abstention) is robust.
- The "oracle ~95" is the routing ceiling assuming a perfect classifier; the real agent's score depends on classifier accuracy.

## Related
- [[2026-06-01_full_100q_evaluation_report]] — the v1 benchmark (86/74/48) this complements
- [[2026-06-02_fair-cross-paradigm-50q-comparison]] — the first prompt-controlled comparison this scales to 100 + per-type
- [[2026-06-02_phaseC-abstention-and-retrieval-metrics]] — the retrieval-vs-synthesis decomposition this reconfirms
- [[Query-Archetype-Taxonomy]] — the type taxonomy this operationalizes for routing

## Artifacts
- Test set: [`data/test_set/test_questions_v2.json`](../../data/test_set/test_questions_v2.json) (100 fresh, verified)
- Results: [`data/test_set/_routing_eval_v2_results.json`](../../data/test_set/_routing_eval_v2_results.json) (300 graded)
- Runner: [`_run_routing_eval.py`](../../_run_routing_eval.py) · Authoring corpus dumps: `data/test_set/_corpus_build/`
