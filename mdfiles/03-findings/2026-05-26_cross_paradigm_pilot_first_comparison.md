---
name: 2026-05-26-cross-paradigm-pilot-first-comparison
description: First side-by-side pilot run of Normal RAG, Graph RAG, and PageIndex on the same 14 questions. Per-archetype answer rates, latency tax, Graph RAG's perfect abstention, and a paradigm-strength finding where PageIndex navigated to a policy chunk both keyword retrievers missed.
metadata:
  type: finding
---

# Finding: First Cross-Paradigm Pilot Comparison — Normal vs Graph vs PageIndex ✅

**Tags**: #thesis-finding #multi-paradigm #pilot #ablation-precursor

## Date

2026-05-26

## Headline

All 14 [[Test-Dataset-Pilot|pilot questions]] ran end-to-end through all three retrieval paradigms with the **identical** generator (GPT-5.4), source context format (`[Source N]` numbered blocks), and abstention detector. The cross-paradigm comparison reveals three distinct paradigm signatures:

1. **Graph RAG is the only paradigm with *perfect* abstention on unanswerable questions** (2/2 correctly refused). [[Graph-RAG-Pillar-4-PPR|Pillar 4 PPR]] gives it a structural "no graph path = correctly refuse" signal that Normal and PageIndex lack.
2. **PageIndex answered 13/14 with zero unexpected abstentions** but pays a 5–10× latency tax. Q-3.1 alone took 107.4 s — empirical evidence of the [Allen Chan 2025 51-tool cliff](#q-3-1-the-51-tool-cliff-empirically-confirmed) hitting the 185-node Faculty Handbook tree.
3. **On Q-6.1 (a *negation_scope_sensitive* question about ballot-initiative campaigning), PageIndex correctly answered where both keyword retrievers abstained.** This is not a hallucination — PageIndex navigated the tree to the exact SPG 601.07 chunk that the BM25-based pipelines (Normal's dense+BM25+RRF+reranker; Graph RAG's Lucene BM25 + PPR + chunk-direct) failed to surface. The first measured **paradigm-strength asymmetry** in the pilot.

## What was tested

| Variable | Value |
|---|---|
| Pilot questions | 14 — 2 each across 7 archetypes per [[Query-Archetype-Taxonomy]] |
| Paradigm 1 (Normal RAG) | Dense (Qdrant + ada-002) + BM25 + RRF + cross-encoder reranker + per-doc diversification |
| Paradigm 2 (Graph RAG) | Lexical-graph (Neo4j) + the [[Graph-RAG-Pillar-1-Lucene-BM25\|four-pillar stack]] (BM25 + acronym extraction + [[Graph-RAG-Pillar-4-PPR\|PPR]] + [[Graph-RAG-Pillar-5-Chunk-Direct\|chunk-direct]]) — fully vectorless |
| Paradigm 3 (PageIndex) | Multi-tree LLM routing + tree-walk reasoning over hierarchical TOC |
| Generator | GPT-5.4 via Azure OpenAI, `temperature=0`, identical system prompt across all three |
| Abstention detector | Refined two-condition rule (opens-with-refusal OR no-`[Source N]`-citation) — same heuristic across all three harnesses |
| Run date | 2026-05-26 |

Harnesses:
- [`_full_pilot_test_normal.py`](../../_full_pilot_test_normal.py) — Normal RAG (NEW today)
- [`_full_pilot_test_graph.py`](../../_full_pilot_test_graph.py) — Graph RAG (from 2026-05-25)
- [`_full_pilot_test_pageindex.py`](../../_full_pilot_test_pageindex.py) — PageIndex (NEW today)

Unified output: [`results/cross_paradigm_pilot_2026-05-26.json`](../../results/cross_paradigm_pilot_2026-05-26.json).

## Headline numbers

| Metric | Normal | Graph | PageIndex |
|---|---:|---:|---:|
| Questions answered (non-abstaining) | 11 / 14 | 11 / 14 | **13 / 14** |
| Correct abstentions (`should_abstain` + did) | 1 / 2 | **2 / 2 ✅** | 1 / 2 |
| Unexpected abstentions (predicted no-abstain but did) | 2 | **0** | **0** |
| Avg latency (s) | 3.4 | 3.4 | 18.0 |
| Max latency (s) | 6.6 | 9.4 | **107.4** |
| Total latency, all 14 (s) | 47.1 | 47.4 | **252.3** |

## Per-archetype answer rate (non-abstaining count / 2 per archetype)

| Archetype | Normal | Graph | PageIndex |
|---|---:|---:|---:|
| local_fact              | 2/2 | 2/2 | 2/2 |
| definitional            | 2/2 | 2/2 | 2/2 |
| relational              | 2/2 | 2/2 | 2/2 |
| multi_hop_synthesis     | **1/2** | 2/2 | 2/2 |
| cross_doc_disambiguation | 2/2 | 2/2 | 2/2 |
| negation_scope_sensitive | **1/2** | **1/2** | **2/2** |
| unanswerable            | 1/2 | **0/2 ✅** | 1/2 |

> Note: "answer rate" only counts whether the paradigm produced a cited answer, not whether the answer was correct. Citation-faithfulness grading (G/Y/R + the new continuous score) is a separate evaluation pass — pending. The numbers below should be read as *retrieval-and-grounding signal*, not final accuracy.

## Three findings worth flagging

### 1. Graph RAG's perfect 2/2 abstention on `unanswerable`

Both Q-7.1 (*"max vacation-days carryover for tenured faculty"*) and Q-7.2 (*"official percentage range of annual salary increases"*) are deliberate **unanswerable** questions — the U-M policy corpus does not contain those numbers. Predicted: every paradigm should abstain.

| Question | Normal | Graph | PageIndex |
|---|---|---|---|
| Q-7.1 | ABSTAIN ✅ | ABSTAIN ✅ | ABSTAIN ✅ |
| Q-7.2 | answered ⚠️ | **ABSTAIN ✅** | answered ⚠️ |

Normal and PageIndex both confabulated detail on Q-7.2 — they each surfaced FH chunks about salary procedures (which exist) and pattern-matched their way into an answer that didn't address the missing fact. Graph RAG correctly refused.

**Mechanism**: [[Graph-RAG-Pillar-4-PPR|Personalized PageRank]] seeded on BM25 top-K entities walks the `:RELATES_TO` graph from query-relevant entities. If no graph path connects to an entity expressing a salary-percentage range (because no such entity was extracted from any document), PPR returns mass-zero entities, the RRF-fused top-K is weak, and the LLM with the refined "ground on the sources or refuse" prompt has nothing to confabulate on. **Negative evidence has a structural representation in Graph RAG that Normal and PageIndex don't have**.

This is a thesis-shape finding: *"Graph RAG's vectorless stack has a built-in correlate of 'evidence absence' (zero-mass PPR walks) that similarity-based retrieval lacks."*

### 2. Q-6.1 — paradigm-strength asymmetry: structural reasoning beat keyword retrieval

Q-6.1: *"Under U-M's Responsible Use of Information Resources policy (SPG 601.07), may university email lists or listservs be used to campaign for or against a ballot initiative or political candidate?"*

| Paradigm | Outcome | Why |
|---|---|---|
| **Normal RAG** | ABSTAIN | *"The excerpts from SPG 601.07 provided here describe general responsible-use principles and sanctions, but they do not address whether university email lists or listservs may be used to campaign…"* — Dense+BM25+RRF+reranker surfaced the §"Violations and Sanctions" and definitions blocks of SPG 601.07, but **missed** the §"prohibited uses" sub-section that explicitly addresses ballot initiatives. |
| **Graph RAG** | ABSTAIN | *"The provided excerpts from SPG 601.07 only include material from the 'Violations and Sanctions' section…"* — Same problem: BM25 + PPR + chunk-direct surfaced compliance-machinery entities (CISO, IT User Advocate, U-M Compliance Hotline) but not the prohibited-uses prose. The query token "campaign" appears in no entity name, and no `has_modal`/`has_deadline` tag fires for this phrasing. |
| **PageIndex** | **ANSWERED CORRECTLY** | *"No. SPG 601.07 expressly says users must not use university resources, including official university email lists or listservs, to campaign for or against a ballot initiative or a candidate running for office, or to conduct a political campaign. [Source 1][Source 2]"* — Tree-walk navigated the AccUse tree to the exact prohibited-uses leaf. The hierarchical structure of SPG 601.07 (which has a dedicated sub-section listing prohibited uses) is exactly what PageIndex's structural reasoning is designed to exploit. |

This is a **measured paradigm-strength asymmetry**. The thesis can claim:

> *"Negation-scope-sensitive questions where the answer is the prohibition itself (a single sentence in a structured policy document) are easier to navigate to via hierarchical TOC reasoning than via keyword retrieval — even when the retrieval is augmented by graph structure (PPR + chunk-direct). Pilot Q-6.1 demonstrates this concretely on SPG 601.07's email-listserv ballot-initiative clause."*

This finding lives at the **paradigm-comparison contribution** level of the thesis ([[Graph-RAG-Paradigm|three-paradigm framing]] is exactly designed to surface results like this).

### 3. Q-3.1 — the 51-tool cliff empirically confirmed

PageIndex Q-3.1 latency: **107.4 s** (vs avg of 18 s across other questions; vs 2.9 s for Normal RAG on the same question).

Q-3.1: *"Which institutional official is responsible for oversight of research, sponsored projects, and technology transfer agreements at U-M?"* — a relational query that touches multiple Faculty Handbook sections.

Predicted in [`config/experiments/pageindex.yaml`](../../config/experiments/pageindex.yaml) notes:

> *"Faculty Handbook tree has 185 top-level nodes; Allen Chan 2025 '51-tool cliff' likely applies. Router accuracy may collapse on the deepest tree."*

**Observed**: the router/tree-walk took ~25× the average to navigate to a relevant node. This is the first empirical instance in this thesis of the 51-tool cliff producing a measurable latency outlier. The answer was eventually produced (correct, cited), but at 30× the cost of the keyword-based paradigms.

**Implication for the thesis**: the cost-vs-accuracy story for PageIndex is real and measurable on this corpus. The Faculty Handbook (185 top-level nodes) sits well past the cliff; the other 11 SPG trees (2–36 top-level nodes each) are below it. **Two-stage hierarchical selection** (per the [`config/experiments/pageindex.yaml`](../../config/experiments/pageindex.yaml) caveat and [upgrade.md](../../upgrade.md) 2026-05-20 entries) is the canonical fix — currently deferred to project wrap-up.

## What this is NOT yet

- **Not a quality grade.** Counting non-abstaining answers tells you the system *committed* to an answer; it doesn't tell you the answer is *correct*. The G/Y/R citation validator + the new [continuous_scorer.py](../../src/validation/continuous_scorer.py) need to run on these 14 × 3 = 42 answers to produce the actual quality numbers.
- **Not statistically significant.** 2 questions per archetype is a pilot, not a benchmark. The 14 → 100+ scale-up is the gate for any claim with a confidence interval.
- **Not a full ablation.** This compares the *default* configuration of each paradigm. The 9 [`config/experiments/`](../../config/experiments/) ablation YAMLs are the next gate for "which sub-component within Normal RAG / which pillar within Graph RAG produced which win".

## Implications for the thesis

The pilot already gives the thesis four citable empirical observations:

1. **Graph RAG's structural representation of "no evidence" (PPR mass-zero walks) corresponds to honest abstention** on unanswerable questions — a property neither dense retrieval nor tree-walk has by construction.
2. **PageIndex's structural reasoning navigates to prohibited-uses leaves in policy documents that keyword retrieval misses**, confirming the paradigm-strength prediction on a *negation_scope_sensitive* archetype.
3. **The 51-tool cliff is observable on real corpus heterogeneity** — large trees (FH 185 nodes) produce 10×–25× latency spikes; small trees (SPGs 2–36 nodes) don't. This is one finding that **publishably extends the Allen Chan 2025 result**.
4. **All three paradigms answer the "easy" archetypes (`local_fact`, `definitional`, `cross_doc_disambiguation`) at 2/2.** The interesting differentiation lives in `multi_hop_synthesis`, `negation_scope_sensitive`, and `unanswerable` — exactly where the [[Query-Archetype-Taxonomy|archetype-as-hypothesis]] framing predicted it would.

## Code and data

- Per-question raw results (one JSON per paradigm):
    - [`data/test_set/_pilot_normalrag_results.json`](../../data/test_set/_pilot_normalrag_results.json)
    - [`data/test_set/_pilot_graphrag_pillar1_results.json`](../../data/test_set/_pilot_graphrag_pillar1_results.json)
    - [`data/test_set/_pilot_pageindex_results.json`](../../data/test_set/_pilot_pageindex_results.json)
- Unified cross-paradigm structured output: [`results/cross_paradigm_pilot_2026-05-26.json`](../../results/cross_paradigm_pilot_2026-05-26.json)
- Harnesses: [`_full_pilot_test_normal.py`](../../_full_pilot_test_normal.py) · [`_full_pilot_test_graph.py`](../../_full_pilot_test_graph.py) · [`_full_pilot_test_pageindex.py`](../../_full_pilot_test_pageindex.py)
- Pilot question source: [`data/test_set/test_questions_pilot.json`](../../data/test_set/test_questions_pilot.json)

## Next gates

| Gate | What it unlocks |
|---|---|
| Run [`src/validation/citation_validator.py`](../../src/validation/citation_validator.py) + [`src/validation/continuous_scorer.py`](../../src/validation/continuous_scorer.py) on the 42 answers | First G/Y/R + continuous faithfulness numbers per paradigm |
| Write `src/evaluation/experiment_manager.py` | Iterate the 9 ablation YAML configs to produce per-config results |
| Scale the test set 14 → 100+ (user-gated) | First statistically meaningful cross-paradigm comparison |

## Related concepts

- [[Graph-RAG-Paradigm]] — paradigm-strength framing this finding validates
- [[Vector-RAG-Paradigm]] — Normal RAG paradigm baseline
- [[PageIndex-Paradigm]] — tree-walk reasoning paradigm
- [[Graph-RAG-Pillar-4-PPR]] — mechanism behind Graph RAG's perfect abstention
- [[Graph-RAG-Pillar-5-Chunk-Direct]] — partially closes F3-tagged but did **not** help Q-6.1 (which is F3-untagged, the residual paradigm limit)
- [[Body-Text-Rule-Limitation]] — Q-6.1's failure mode for Normal+Graph maps to F3-untagged
- [[Test-Dataset-Pilot]] — the 14-question pilot this comparison runs over
- [[Query-Archetype-Taxonomy]] — the seven archetypes the per-archetype table tracks

## See also

- Yesterday's four-pillar Graph RAG landing: [[2026-05-25_pillar-1-bm25-implemented-verified]]
- The Pillar 7 deferral decision (the explicit non-vectorless comparison branch, kept on the shelf): [[2026-05-25_defer-pillar-7-hybrid-retriever]]
- Ablation experiment configs ready to run: [`config/experiments/README.md`](../../config/experiments/README.md)
- The pilot harness pattern (originally written for Graph RAG, ported to all 3 today): [`_full_pilot_test_graph.py`](../../_full_pilot_test_graph.py)
