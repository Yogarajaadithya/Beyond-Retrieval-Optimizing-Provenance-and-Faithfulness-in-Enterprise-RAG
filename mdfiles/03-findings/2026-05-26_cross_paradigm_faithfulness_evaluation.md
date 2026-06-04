---
name: 2026-05-26-cross-paradigm-faithfulness-evaluation
description: First per-paradigm G/Y/R citation faithfulness + continuous 0-1 score evaluation across Normal RAG, Graph RAG, and PageIndex on the 14-question pilot. Reports green rate, red rate, continuous mean, Pearson r between continuous and discrete scales, and a paradigm-shape failure mode in Graph RAG where four-pillar entity-mediated retrieval invites cross-source over-claiming.
metadata:
  type: finding
---

# Finding: Cross-Paradigm Citation Faithfulness — G/Y/R + Continuous Scoring ✅

**Tags**: #thesis-finding #multi-paradigm #faithfulness #green-yellow-red #continuous-score

## Date

2026-05-26

## Headline

42 (paradigm × question) pairs ran end-to-end through retrieve → generate → discrete G/Y/R judge ([`citation_validator.py`](../../src/validation/citation_validator.py)) → continuous 0-1 scorer ([`continuous_scorer.py`](../../src/validation/continuous_scorer.py), independent LLM call with a separate 5-band rubric). Three thesis-grade findings:

1. **PageIndex has the highest green rate (82.2 %)** — structural reasoning navigates to chunks whose text directly supports the answer's claims.
2. **Graph RAG has the highest red rate (18.9 %)** — clustered specifically on `relational` and `cross_doc_disambiguation` archetypes. The four-pillar stack surfaces *more* sources per answer (106 claims across 11 answers vs Normal 49/12 and PageIndex 90/13) and that breadth invites the LLM to make multi-source claims that don't trace cleanly to any single cited source.
3. **Continuous 0-1 score and discrete G/Y/R are strongly correlated** across all three paradigms (mean per-question Pearson r = 0.91–0.97) — the empirical answer to the examiner question *"Why three classes and not a continuous score?"* The discrete rubric captures the same signal the continuous rubric does; the three-class system loses very little information.

## Method

| Variable | Value |
|---|---|
| Pilot size | 14 questions (7 archetypes × 2 each — see [[Test-Dataset-Pilot]]) |
| Paradigms | Normal RAG (Dense + BM25 + RRF + Reranker), Graph RAG (four-pillar vectorless stack), PageIndex (multi-tree LLM walk) |
| Generator | GPT-5.4 via Azure OpenAI, `temperature=0`, identical system prompt across all three |
| Discrete grader | [`validate_citations`](../../src/validation/citation_validator.py) — LLM-as-judge, returns GREEN/YELLOW/RED per cited claim with a reason |
| Continuous grader | [`score_citations`](../../src/validation/continuous_scorer.py) — *independent* LLM call with a 5-band 0-1 rubric. Independence preserved so the Pearson r is meaningful and not bin-derived |
| Total LLM calls | 42 generations + 35 discrete-grader calls + 35 continuous-grader calls (skip when abstained) |
| Script | [`_run_full_eval_pilot.py`](../../_run_full_eval_pilot.py) — comprehensive pass; incremental save so crash-resume works |
| Raw per-question results | [`data/test_set/_pilot_full_eval_results.json`](../../data/test_set/_pilot_full_eval_results.json) — full answers, sources, both grader outputs, per-pair correlation |
| Aggregate analysis | [`results/full_eval_pilot_2026-05-26.json`](../../results/full_eval_pilot_2026-05-26.json) |

## Headline numbers

| Metric | Normal | Graph | PageIndex |
|---|---:|---:|---:|
| Questions answered (non-abstaining) | 12 / 14 | 11 / 14 | 13 / 14 |
| Total cited claims | 49 | **106** | 90 |
| GREEN | 37 | 64 | **74** |
| YELLOW | 10 | 22 | 12 |
| RED | 2 | **20** | 4 |
| **Green rate** | 0.755 | 0.604 | **0.822** |
| Yellow rate | 0.204 | 0.208 | 0.133 |
| **Red rate** | 0.041 | **0.189** | 0.044 |
| Continuous mean | **0.913** | 0.757 | 0.906 |
| Continuous min | 0.380 | **0.000** | 0.050 |
| Continuous max | 1.000 | 1.000 | 1.000 |
| Avg per-question Pearson r (continuous vs discrete) | **0.973** | 0.909 | 0.960 |

> Reading note: "rates" are computed across *cited claims*, not questions. Graph RAG having more total cited claims means each answer carries more `[Source N]` markers — a property of the four-pillar stack surfacing more entities + chunks per query.

## Three findings worth flagging

### 1. PageIndex's structural-reasoning advantage shows up in faithfulness too

PageIndex doesn't just *answer* more questions (13/14 — see the [[2026-05-26_cross_paradigm_pilot_first_comparison|prior abstention finding]]). When it answers, it answers *with the most-supported claims*. Green rate **82.2 %**, red rate **4.4 %** — both best in class.

Mechanism hypothesis: PageIndex's tree-walk surfaces *whole sections* (typically `start_page` → `end_page`, often a coherent ~2-page chunk) rather than fragmentary chunks. Whole sections give the LLM more context per source, so claims it makes tend to be directly grounded in the cited section.

The Q-6.1 case from yesterday's finding ([[2026-05-26_cross_paradigm_pilot_first_comparison]]) is the canonical example: PageIndex returned the SPG 601.07 §"prohibited uses" leaf as a single source, the LLM grounded its "no" answer directly in that text, and the validator marked both cited claims GREEN.

### 2. Graph RAG's four-pillar stack — high recall, lower per-source precision

This is the surprise of the day. Graph RAG's red rate is **4–5× higher** than Normal or PageIndex (18.9 % vs 4.1 % / 4.4 %). The cause is not equal across archetypes:

| Archetype | Graph RED / total | Comment |
|---|---:|---|
| local_fact | 0 / 17 | clean |
| definitional | 1 / 14 | clean |
| relational | **6 / 25** | 24 % red |
| multi_hop_synthesis | 0 / 18 | clean |
| cross_doc_disambiguation | **11 / 27** | **41 % red** |
| negation_scope_sensitive | 2 / 5 | small sample |
| unanswerable | 0 / 0 | perfectly abstained |

So Graph RAG's red rate is fine on the archetypes where keyword/relational matches stand alone, but inflates sharply on **`relational`** and **`cross_doc_disambiguation`** archetypes — exactly the archetypes where the four-pillar stack contributes *more* entities + chunks per query.

#### The signature failure: Q-3.2 "recommends to the President"

Q-3.2 asks *"Which committee makes final recommendations on Institutional Conflicts of Interest (ICOIs) at U-M, and to whom does it report those recommendations?"* The four-pillar stack correctly surfaced `ICOI Committee` and its surrounding `:RELATES_TO` neighbours (including `Office of the President`, `President`, `Office of the Provost`, `UMOR COI offices`). The LLM then asserted:

> *"The provided sources also indicate that the ICOI Committee recommends to the President. [Source 1][Source 2][Source 3]"*

Validator marked this RED against all three cited sources because **none of the cited chunks actually states "recommends to the President"** — the President is in the surrounding graph context (an entity related to the ICOI Committee) but not in the chunk text the LLM cited. The LLM appears to have **conflated graph-adjacency with chunk-text-stated content**.

This is a paradigm-shape failure mode worth documenting in its own right:

> *"Entity-mediated retrieval surfaces graph-adjacent entities alongside the query-relevant ones. When the LLM sees both the chunk text AND the related-entities context in its prompt, it can make inferential claims based on the graph structure that the cited chunk doesn't actually support."*

The fix is **not** more pillars; it's **prompt-side** — explicitly tell the LLM that `[Source N]` is the chunk text only and that surrounding related-entity context is not citable evidence. Or **representation-side** — drop the related-entities block from the context (the answer in the Q-3.2 case can still be reached from the ICOI Committee chunk itself).

This is the kind of cross-archetype failure mode the thesis ablation table is designed to surface.

### 3. Continuous score ≈ discrete G/Y/R (Pearson r = 0.91–0.97)

The continuous scorer is a *separate* LLM judge with its own rubric (5 score bands from 1.0 verbatim restatement to 0.00–0.24 unsupported/contradicted). It is **not** derived from the discrete grade — both judges score the same claims independently. The correlation is therefore an empirical answer to *"do these two rubrics agree?"*.

| Paradigm | Mean per-question Pearson r | N questions with ≥2 cited claims |
|---|---:|---:|
| Normal | **0.973** | 4 |
| Graph | 0.909 | 8 |
| PageIndex | 0.960 | 3 |

**Interpretation for the thesis**: when the examiner asks *"why 3 classes and not a continuous score?"*, the answer is now empirical:

> *"We measured both — the discrete G/Y/R rubric and an independent 0-1 continuous rubric — on the same claims. The two judges agreed at r = 0.91–0.97 across all three paradigms. The discrete three-class system loses very little information; it gains interpretability (a developer can tell at a glance whether a citation is supported) and trivially derived aggregate metrics (green rate / red rate). The continuous score remains useful for edge-case ranking; we report both."*

Specifically for Graph RAG (lowest r at 0.909): the slightly-lower agreement is consistent with the larger spread of claims (more total citations across more archetypes) and a few edge cases where the continuous scorer was more generous than the discrete grader (or vice-versa) on borderline support — exactly the kind of cases the thesis can call out as "the boundary between Y and R is sometimes contested between rubrics, but agreement is still very high".

## Per-archetype × paradigm GREEN rate

| Archetype | Normal | Graph | PageIndex |
|---|---|---|---|
| local_fact | 5 / 5 | **17 / 17** | 5 / 8 |
| definitional | 9 / 9 | 13 / 14 | **15 / 15** |
| relational | 4 / 8 | 13 / 25 | **7 / 10** |
| multi_hop_synthesis | 3 / 5 | 10 / 18 | **18 / 21** |
| cross_doc_disambiguation | 12 / 17 | 10 / 27 | **22 / 26** |
| negation_scope_sensitive | 2 / 3 | 1 / 5 | **4 / 5** |
| unanswerable | 2 / 2 | 0 / 0 (abstained) | 3 / 5 |

Predicted paradigm winners by archetype (from [[Query-Archetype-Taxonomy]]) vs measured GREEN rate winners:

| Archetype | Predicted winner | Measured GREEN rate winner |
|---|---|---|
| local_fact | Normal RAG (Vector) | tied — Normal 100 % / Graph 100 % |
| definitional | Normal/PageIndex | PageIndex 100 % (Normal 100 % also) |
| relational | Graph RAG | **PageIndex 70 % (!)** — Graph 52 %, Normal 50 % |
| multi_hop_synthesis | PageIndex | **PageIndex 86 %** ✓ |
| cross_doc_disambiguation | Graph RAG | **PageIndex 85 % (!)** — Graph 37 %, Normal 71 % |
| negation_scope_sensitive | PageIndex | **PageIndex 80 %** ✓ |
| unanswerable | tie (all should abstain) | n/a (no claims when abstained) |

**Two predictions falsified by this data**:

1. **`relational` was predicted to favour Graph RAG**; PageIndex actually had the highest *green rate* on relational claims (7/10 vs Graph 13/25). Graph still *answered* both relational questions (Q-3.1, Q-3.2) without abstaining, but the Q-3.2 over-claim (see §2) dragged its green rate down. Re-prediction: *"Graph RAG wins on relational **answer rate** but PageIndex wins on relational **claim faithfulness**."*

2. **`cross_doc_disambiguation` was predicted to favour Graph RAG**; PageIndex again has the highest green rate. Graph's lexical-graph schema preserves per-doc mentions cleanly, which helps it *find* the right docs, but the LLM then conflates surface-level cross-doc context into incorrect cross-cited claims (see Q-5.2's "Information Security Policy SPG 601.27 cross-references SPG 601.12" — claimed but not directly stated in the cited chunks).

These two falsifications are *exactly the value* of running the pilot before scaling to 100+. The predictions in [[Query-Archetype-Taxonomy]] were hypotheses, and they were partly wrong — the thesis can report that honestly.

## Sample size caveat

14 questions × 7 archetypes = 2 per archetype. The numbers above are *signal*, not statistically robust comparisons. Some specific cells (e.g. Graph 25 claims on relational, Graph 27 claims on cross_doc_disambiguation) have decent within-cell sample sizes (multiple claims per question makes the claim-level sample larger than 2-per-cell). Others (Normal 3/5 on negation, PageIndex 4/5) are sparse. The 14 → 100+ scale-up gate will tighten these.

## Implications for the thesis

Four citable observations land from this pass:

1. **The discrete-vs-continuous correlation is high (r ≈ 0.95) across all paradigms.** Empirical answer to a predictable examiner question; preserves the three-class rubric's interpretability defense.
2. **PageIndex's structural advantage extends from *answer rate* to *citation faithfulness*.** Yesterday's finding showed PageIndex answered 13/14; today shows its answered claims have the highest green rate (82 %) and the lowest red rate (4 %). The 5–10× latency tax is the price; the citation quality is the prize.
3. **Graph RAG's four-pillar stack has a documented paradigm-shape side effect**: higher source recall invites the LLM to over-claim across multi-source contexts on relational and cross-doc archetypes. The fix is prompt- or context-side, not pillar-side. Worth a thesis-chapter section.
4. **Two predictions from [[Query-Archetype-Taxonomy]] were falsified** (Graph as the relational + cross_doc_disambiguation winner — by green rate). This is *honest data*: the thesis frames archetype predictions as hypotheses precisely to allow this kind of falsification.

## Next gates

| Gate | Effort | What it unlocks |
|---|---|---|
| Examine the Q-3.2 / Q-5.2 RED claims, decide on prompt-side or context-side mitigation | ~1 hr | A Graph RAG citation-precision improvement worth measuring as a follow-up experiment |
| Write `src/evaluation/experiment_manager.py` runner | ~2 hrs | Iterate the 9 ablation YAMLs — produces per-config G/Y/R + continuous scores for the full ablation table |
| Pilot scale-up 14 → 100+ (user-gated) | 4–6 hrs total | Statistically robust per-archetype winners |

## Related concepts

- [[2026-05-26_cross_paradigm_pilot_first_comparison]] — yesterday's abstention-rate / latency / per-archetype answer-rate finding; this finding is its quality-grade companion
- [[Graph-RAG-Pillar-4-PPR]] — the mechanism whose surfacing of `:RELATES_TO`-adjacent entities produces the Q-3.2 over-claim
- [[Graph-RAG-Pillar-5-Chunk-Direct]] — Pillar 5.2/5.3 closes F3-tagged but does not address the over-claim on relational queries
- [[Citation-Faithfulness-Grading]] — the discrete G/Y/R framework
- [[PageIndex-Paradigm]] — the structural reasoning paradigm whose hierarchical chunks produced the highest green rate
- [[Vector-RAG-Paradigm]] — Normal RAG's behaviour was the cleanest (lowest red rate at 4 %) but it answered the fewest questions; the *abstention-rate vs faithfulness* tradeoff is now measurable
- [[Test-Dataset-Pilot]] — the 14-question pilot this evaluation runs over
- [[Query-Archetype-Taxonomy]] — two of its archetype predictions (relational + cross_doc_disambiguation) were falsified by this data

## See also

- Run script: [`_run_full_eval_pilot.py`](../../_run_full_eval_pilot.py) (incremental save, crash-resume)
- Per-question raw: [`data/test_set/_pilot_full_eval_results.json`](../../data/test_set/_pilot_full_eval_results.json)
- Aggregate analysis: [`results/full_eval_pilot_2026-05-26.json`](../../results/full_eval_pilot_2026-05-26.json)
- Yesterday's abstention finding: [[2026-05-26_cross_paradigm_pilot_first_comparison]]
- Continuous scorer source: [`src/validation/continuous_scorer.py`](../../src/validation/continuous_scorer.py)
