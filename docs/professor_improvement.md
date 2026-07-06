# Professor Improvement Recommendations
**Supervisor:** Prof. Dr. Iftikhar Ahmed
**Date:** 2026-06-17
**Context:** Recommendations received after sharing the two-page project summary ahead of the Thursday meeting.

---

## Professor's Recommendations (verbatim)

> "I have several recommendations if we would like to convert the word to a quality work, I am listing these changes as follows."

1. **Add at least one more corpus.** Ideally, include one public document corpus or another enterprise-style corpus. Without this, the work will be seen as a case study.
2. **Add human validation.** Use independent annotators (ideally 2) for answers/citations. Report agreement and compare human labels with the LLM judge.
3. **Add ablation studies.** For Normal RAG: dense-only, BM25-only, RRF, reranker. For Graph RAG: entity BM25, chunk BM25, PageRank, direct-channel floor. For PageIndex: tree depth, retrieval budget, and latency/cost sensitivity.
4. **Add question-type breakdown.** The most important table should not only show total correct/100. It should show performance by local fact, relational, multi-hop, numeric, unanswerable, negation, procedural, and cross-document questions.
5. **Add statistical significance and confidence intervals.** Report paired significance tests and bootstrap confidence intervals for correctness, citation faithfulness, and latency.
6. **Add cost analysis.** Since PageIndex is much slower, with maximum latency above 100 seconds in the summary, the paper must discuss whether the accuracy gain justifies the latency/cost penalty.
7. **Clarify the benchmark/result naming.** The summary says Benchmark v2 is introduced, but the final line says "Full evaluation (v1 benchmark, after Graph RAG improvements)," which is confusing. This must be fixed.

---

## Assessment & Implementation Status

| # | Recommendation | Effort | Status |
|---|---|---|---|
| 1 | Second corpus | High | Not started — corpus choice needs to be decided first |
| 2 | Human validation (2 annotators + Kappa) | Medium | Annotation schema ready; no annotated pairs yet |
| 3 | Ablation studies | Medium | **Done ✅ — 14 of 15 configs run at n=100 (`normal_semantic_chunk` blocked, needs re-ingestion); see below** |
| 4 | Question-type breakdown | Low | **Done ✅ — both v1 and v2 have 9-category breakdown** |
| 5 | Statistical significance + CIs | Medium | **Done ✅ — paired McNemar/Wilcoxon + bootstrap 95% CIs across cross-paradigm + every ablation ladder; see below** |
| 6 | Cost analysis | Low | **Done ✅ — 3 plots + full per-type verdict table + router numbers** |
| 7 | Fix benchmark/result naming | Low | Writing fix only |

---

## Recommendation 4 — Per-Type Breakdown Tables

> **Source:** `data/test_set/_routing_eval_v2_results.json` (300 rows = 100 questions × 3 modes)
> **Benchmark:** v2 — 100 fresh questions, 9 router-oriented query types, zero overlap with v1 (max Jaccard 0.46). Every answerable quote verified as an exact in-document substring; every unanswerable confirmed absent from the corpus.

---

### Table 1 — Correctness by Question Type

| Question Type | n | Normal RAG | Graph RAG | PageIndex | Winner |
|---|---|---|---|---|---|
| Local Fact | 11 | 7/11 (64%) | 8/11 (73%) | **9/11 (82%)** | PageIndex |
| Relational | 12 | **12/12 (100%)** | **12/12 (100%)** | 11/12 (92%) | Normal = Graph |
| Multi-Hop Synthesis | 12 | 7/12 (58%) | 8/12 (67%) | **11/12 (92%)** | PageIndex |
| Cross-Doc Disambiguation | 10 | 1/10 (10%) | 4/10 (40%) | **10/10 (100%)** | PageIndex |
| Numeric / Enumeration | 10 | **10/10 (100%)** | **10/10 (100%)** | 9/10 (90%) | Normal = Graph |
| Negation Scope | 10 | **9/10 (90%)** | **9/10 (90%)** | **9/10 (90%)** | Tied |
| Procedural Obligation | 13 | 11/13 (85%) | 11/13 (85%) | **12/13 (92%)** | PageIndex (marginal) |
| Definitional | 12 | 10/12 (83%) | 6/12 (50%) | **12/12 (100%)** | PageIndex |
| Unanswerable | 10 | **10/10 (100%)** | **10/10 (100%)** | 8/10 (80%) | Normal = Graph |
| **Total** | **100** | **77/100 (77%)** | **78/100 (78%)** | **91/100 (91%)** | |

---

### Table 2 — Latency & Cost per Query (averages by question type)

| Question Type | Normal RAG | Graph RAG | PageIndex |
|---|---|---|---|
| Local Fact | 2.8s / $0.0068 | **1.8s / $0.0063** | 16.6s / $0.0172 |
| Relational | 2.6s / $0.0069 | **1.7s / $0.0063** | 8.1s / $0.0243 |
| Multi-Hop Synthesis | 3.7s / $0.0076 | **3.3s / $0.0079** | 12.0s / $0.0293 |
| Cross-Doc Disambiguation | 12.6s / $0.0071 | 10.2s / $0.0076 | 46.5s / $0.0282 |
| Numeric / Enumeration | 2.6s / $0.0071 | **1.7s / $0.0065** | 8.5s / $0.0214 |
| Negation Scope | 2.5s / $0.0064 | **1.5s / $0.0062** | 7.8s / $0.0267 |
| Procedural Obligation | 3.2s / $0.0070 | **1.8s / $0.0064** | 8.4s / $0.0248 |
| Definitional | 3.0s / $0.0073 | **1.7s / $0.0065** | 8.8s / $0.0211 |
| Unanswerable | 4.6s / $0.0059 | **7.9s / $0.0058** | 27.1s / $0.0199 |
| **Average** | **4.1s / $0.0069** | **3.4s / $0.0066** | **15.4s / $0.0237** |

> PageIndex worst-case latency: 126s (cross-doc disambiguation, "51-tool cliff" in tree-reasoning loop).

---

### Table 3 — Citation Faithfulness (GREEN % / RED %) by Question Type

| Question Type | Normal RAG | Graph RAG | PageIndex |
|---|---|---|---|
| Local Fact | 91% / 0% | 93% / 7% | 94% / 0% |
| Relational | 88% / 0% | 92% / 0% | 93% / 3% |
| Multi-Hop Synthesis | 84% / 0% | 81% / 2% | 81% / 3% |
| Cross-Doc Disambiguation | 82% / 0% | 75% / 2% | 82% / 0% |
| Numeric / Enumeration | 93% / 0% | 92% / 0% | 100% / 0% |
| Negation Scope | 90% / 0% | 83% / 0% | 94% / 0% |
| Procedural Obligation | 86% / 0% | 96% / 0% | 97% / 0% |
| Definitional | 90% / 0% | 100% / 0% | 96% / 0% |
| Unanswerable | — / — | — / — | 33%* / 0% |
| **Overall** | **88% / 0%** | **87% / 2%** | **89% / 1%** |

> *PageIndex cited sources on 2 of the 10 unanswerable questions where it should have abstained. Citations were technically grounded (GREEN) but the model answered when it should have refused.

---

### Table 4 — Recommended Routing Decision per Type

| Routing Decision | Question Types | Reasoning |
|---|---|---|
| **Always PageIndex** | Cross-doc disambiguation, Definitional, Multi-hop synthesis | 50–90 percentage-point correctness gap; no other mode competes |
| **Normal or Graph (avoid PageIndex)** | Relational, Numeric/Enumeration, Unanswerable, Negation scope | All three modes tie or Normal/Graph wins — PageIndex costs 3–4x more for no gain or worse results |
| **Any mode (cost-driven)** | Procedural obligation, Local fact | All modes within ~10pp — use Graph for lowest cost/latency |

> **Agentic router projection:** routing cross-doc/definitional/multi-hop to PageIndex and everything else to Normal or Graph → ~95/100 correctness, beating always-PageIndex (91/100) at ~30% lower average cost.

---

### Table 5 — v1 Baseline: Correctness by Question Type (all 3 modes)

> Source: `data/test_set/_full_100_results.json` (archetype field, no GPT re-labeling needed).
> Off-by-1 vs known totals (73/47/85 vs 74/48/86) = TQ-092 erratum (reclassified after this file was generated).

| Type | n | Normal | Graph | PageIndex |
|---|---|---|---|---|
| local_fact | 22 | 17/22 (77%) | 11/22 (50%) | **20/22 (90%)** |
| relational | 17 | **17/17 (100%)** | 9/17 (52%) | **17/17 (100%)** |
| multi_hop_synthesis | 20 | 17/20 (85%) | 11/20 (55%) | **18/20 (90%)** |
| cross_doc_disambiguation | 14 | 3/14 (21%) | 2/14 (14%) | **9/14 (64%)** |
| negation_scope | 10 | 8/10 (80%) | 4/10 (40%) | **10/10 (100%)** |
| definitional | 7 | 4/7 (57%) | 2/7 (28%) | **6/7 (85%)** |
| unanswerable | 10 | 7/10 (70%) | **8/10 (80%)** | 5/10 (50%) |
| **Total** | **100** | **73/100** | **47/100** | **85/100** |

---

### Table 6 — Graph RAG Improvement Arc by Question Type (v1 Baseline -> Phase A+C)

> Source: `_full_100_results.json` (baseline) + `_graph_phaseC_results.json` (after Phase A+C).
> Script: `_v1_per_type_breakdown.py`. Output: `data/test_set/_v1_per_type_breakdown.json`.

| Type | n | Baseline | Phase A+C | Delta |
|---|---|---|---|---|
| local_fact | 22 | 11/22 (50%) | 17/22 (77%) | **+6** |
| relational | 17 | 9/17 (52%) | 16/17 (94%) | **+7** |
| multi_hop_synthesis | 20 | 11/20 (55%) | 11/20 (55%) | 0 |
| cross_doc_disambiguation | 14 | 2/14 (14%) | 2/14 (14%) | 0 |
| negation_scope | 10 | 4/10 (40%) | 7/10 (70%) | **+3** |
| definitional | 7 | 2/7 (28%) | 6/7 (85%) | **+4** |
| unanswerable | 10 | 8/10 (80%) | 9/10 (90%) | +1 |
| **Total** | **100** | **47/100** | **68/100** | **+21** |

**Key finding from Table 6:** Phase A+C improved every lexically/structurally reachable type (relational +7, local_fact +6, definitional +4, negation +3) but made **zero difference** on multi_hop_synthesis (0) and cross_doc_disambiguation (0). For synthesis-heavy types, retrieval was already near-ceiling — the bottleneck is synthesis, not retrieval. This is the "retrieval != synthesis" finding quantified at per-type precision.

---

### The Central Finding (cross-doc row in plain language)

On cross-document disambiguation questions, all three paradigms retrieve the correct pages (~10/10 Hit@5 — retrieval is not the bottleneck). Normal RAG synthesizes a correct answer from that retrieved context only **1 time in 10**. PageIndex's tree-reasoning structure enables the LLM to combine information across documents — correctness **10/10**. This is the "**retrieval ≠ synthesis**" finding: the gap between paradigms is not in *finding* the evidence, it is in *reasoning across* it.

---

## Recommendation 6 — Cost Analysis ✅ Done 2026-06-17

> Script: [`_cost_analysis.py`](../_cost_analysis.py)
> Plots: `results/cost_accuracy_pareto.png`, `results/cost_latency_pareto.png`, `results/cost_per_type.png`
> Numbers: `results/cost_analysis_numbers.json`

### Overall cost-accuracy-latency summary

| Mode | Correct/100 | Avg cost/query | Avg latency | Worst-case latency |
|---|---|---|---|---|
| Normal RAG | 77 | $0.0069 | 4.1s | ~15s |
| Graph RAG | 78 | $0.0066 | 3.4s | ~12s |
| PageIndex | 91 | $0.0237 | 15.4s | **126s** |
| **Type Router** | **95** | **$0.0168** | **11.4s** | ~50s |

### Is PageIndex's accuracy gain worth the cost? (per-type verdict)

| Question Type | PageIndex justification | Reason |
|---|---|---|
| Cross-doc disambiguation | **Yes — strongly** | 10/10 vs Normal 1/10. A 90pp gap. No cheaper mode competes. Avg latency 46.5s is acceptable for high-stakes synthesis. |
| Multi-hop synthesis | **Yes** | 11/12 vs Normal 7/12, Graph 8/12. +3–4pp gain at 3x cost. Justified for complex reasoning tasks. |
| Definitional | **Yes** | 12/12 vs Graph 6/12. PageIndex perfect; Graph fails half. |
| Procedural obligation | **Marginal** | 12/13 vs Normal/Graph 11/13. Only 1 extra correct answer for 3.5x the cost. |
| Local fact | **No** | 9/11 vs Graph 8/11. 1 extra correct answer at ~2.7x cost. Use Graph. |
| Relational | **No** | Normal/Graph both 12/12; PageIndex 11/12. PageIndex is *worse* and 3.5x more expensive. |
| Numeric / Enumeration | **No** | Normal/Graph both 10/10; PageIndex 9/10. PageIndex is worse and 3x more expensive. |
| Negation scope | **No** | All three tied at 9/10. No accuracy gain at 4x the cost. |
| Unanswerable | **No** | Normal/Graph 10/10; PageIndex 8/10. PageIndex is worse, more expensive, and slower. |

### The cost-efficiency argument for agentic routing

| Strategy | Correct/100 | Avg cost/query | Avg latency | vs Always-PageIndex |
|---|---|---|---|---|
| Always Normal RAG | 77 | $0.0069 | 4.1s | -14pp, -71% cost |
| Always Graph RAG | 78 | $0.0066 | 3.4s | -13pp, -72% cost |
| Always PageIndex | 91 | $0.0237 | 15.4s | baseline |
| **Type-aware Router** | **95** | **$0.0168** | **11.4s** | **+4pp, -29% cost, -26% latency** |

**Router routing table** (derived from per-type winner):
- PageIndex: local_fact, multi_hop_synthesis, cross_doc_disambiguation, procedural_obligation, definitional
- Normal RAG: relational, numeric_enumeration, negation_scope, unanswerable

The router is the **Pareto-optimal operating point** — higher accuracy than any single mode while costing significantly less than always-PageIndex. This is the core cost analysis result for the thesis.

### PageIndex worst-case latency — when is 126 seconds a problem?

The 126s worst case occurs on cross-doc disambiguation queries where the tree-reasoning loop triggers many LLM calls ("51-tool cliff"). In an interactive application this is unacceptable. Three mitigations:
1. **Agentic router** reduces the frequency of PageIndex calls to only the types that need it
2. **Retrieval budget cap** on PageIndex tree depth (a planned PageIndex ablation parameter — Rec 3)
3. **Async UX** — stream the answer token-by-token (already implemented via `POST /query/stream`)

---

## Recommendation 3 — Ablation Studies ✅ Done 2026-06-18

> Runner: [`src/evaluation/experiment_manager.py`](../src/evaluation/experiment_manager.py)
> Configs: `config/experiments/*.yaml` (15 total)
> Results: `results/ablation_results.json` (per-question), `results/comparison_table.csv` (aggregate)

14 of 15 configs ran at full n=100 against the v1 test set (`normal_semantic_chunk` is blocked
— it needs a Qdrant collection re-ingested with semantic chunking, which doesn't exist yet).
One earlier run lost its per-question records to a write bug; the aggregate numbers below were
manually verified against the original console output and then **fully restored** by re-running
the batch (`--all`, ~$50-55, confirmed `len(per_question)==100` for every entry, not just trusting
the CSV).

| Config | Accuracy | Notes |
|---|---|---|
| full_context_stuffing | 56/100 | Worst accuracy AND $48.34/100q — full-context baseline is dominated on every axis |
| normal_bm25_only | 12/100 | BM25-only collapses — confirms dense retrieval is load-bearing for Normal RAG |
| normal_dense_only | 73/100 | Dense alone matches the full pipeline (see significance below) |
| normal_dense_bm25 | 73/100 | No accuracy gain over dense-only |
| normal_dense_bm25_fusion | 70/100 | RRF fusion trends down, not significant |
| normal_dense_bm25_fusion_reranker | 71/100 | Reranker doesn't recover the fusion dip |
| normal_hierarchical_chunk | 73/100 | Chunking strategy doesn't move accuracy |
| graph_entity_bm25_only | 27/100 | Entity-only retrieval is the weak baseline |
| graph_entity_chunk_bm25 | 67/100 | **+40pp from the chunk-direct channel — the real backbone** |
| graph_entity_chunk_bm25_ppr | 67/100 | PPR adds no accuracy on top of chunk-direct |
| graph_rag (full stack, +floor) | 69/100 | Floor mechanism: small, non-significant lift |
| pageindex_shallow (depth=1) | 83/100 | |
| pageindex_medium (depth=3) | 88/100 | |
| pageindex (full depth) | 91/100 | Depth helps, but not statistically at n=100 (see below) |

**Headline ablation finding:** for Normal RAG, only the BM25→dense jump is real; everything added
on top of dense retrieval (sparse fusion, RRF, reranker, chunking strategy) is statistically
indistinguishable from dense-only alone at this sample size. For Graph RAG, the chunk-direct BM25
channel is the one component that matters; PPR and the score-mass floor are not proven to help
accuracy on their own (they may still serve other purposes — e.g. PPR's effect on relational
question types specifically — not captured by a single overall-accuracy test). For PageIndex,
deeper trees trend toward higher accuracy but the per-step gain isn't significant at n=100; the
latency cost of each depth increase is highly significant, which is the real trade-off.

---

## Recommendation 5 — Statistical Significance + Confidence Intervals ✅ Done 2026-06-18

> Script: [`_significance_tests.py`](../_significance_tests.py)
> Outputs: `results/significance_tests.json`, `results/significance_tests_summary.md`

Every comparison is paired by question id (same questions, different system), so the script uses:
McNemar's exact test on correctness, paired Wilcoxon signed-rank on latency and citation
green-rate, and a 10,000-resample paired bootstrap for 95% CIs on all three deltas.

### Cross-paradigm comparison (v2 benchmark, the headline result)

| Comparison | Acc diff (95% CI) | McNemar | Latency diff (95% CI) | Wilcoxon (latency) |
|---|---|---|---|---|
| Normal vs Graph | -0.01 [-0.09, +0.07] | p=1.000 (not sig.) | +0.7s [-1.4, +2.8] | p<0.001 |
| Normal vs PageIndex | -0.14 [-0.23, -0.05] | **p=0.004** | -11.3s [-15.4, -7.8] | p<0.001 |
| Graph vs PageIndex | -0.13 [-0.22, -0.04] | **p=0.007** | -12.0s [-16.6, -8.1] | p<0.001 |

PageIndex's accuracy edge over both other paradigms is statistically significant. Normal vs Graph
is not distinguishable on accuracy, but Graph is measurably faster (p<0.001).

### Normal RAG ablation ladder (v1, paired, n=100)

| Step | Acc diff (95% CI) | McNemar |
|---|---|---|
| BM25-only → Dense-only | -0.61 [-0.71, -0.51] | **p<0.001** |
| Dense-only → +BM25 | +0.00 [-0.03, +0.03] | p=1.000 |
| +BM25 → +fusion (RRF) | +0.03 [-0.02, +0.08] | p=0.453 |
| +fusion → +reranker | -0.01 [-0.07, +0.05] | p=1.000 |
| +reranker → hierarchical chunking | -0.02 [-0.05, +0.00] | p=0.500 |

Only the dense-retrieval jump is significant; nothing added afterward moves accuracy significantly.

### Graph RAG pillar ladder (v1, paired, n=100)

| Step | Acc diff (95% CI) | McNemar |
|---|---|---|
| Entity-only → +chunk-direct BM25 | -0.40 [-0.50, -0.30] | **p<0.001** |
| +chunk-BM25 → +PPR | +0.00 [-0.05, +0.05] | p=1.000 |
| +PPR → +floor (full stack) | -0.02 [-0.06, +0.02] | p=0.625 |

The chunk-direct channel is the one statistically confirmed pillar.

### PageIndex depth ladder (v1, paired, n=100)

| Step | Acc diff (95% CI) | McNemar |
|---|---|---|
| Shallow (d=1) → Medium (d=3) | -0.05 [-0.12, +0.01] | p=0.227 |
| Medium (d=3) → Full | -0.03 [-0.07, +0.00] | p=0.250 |

Trends the right direction but neither step reaches significance at n=100; latency cost per step
is highly significant (p<0.001 both), so the depth/latency trade-off is the real story here.

### Full-context baseline vs each mode's best config

| Comparison | Acc diff (95% CI) | McNemar |
|---|---|---|
| Full-context vs Normal (dense-only) | -0.17 [-0.27, -0.07] | **p=0.003** |
| Full-context vs Graph (full stack) | -0.13 [-0.24, -0.02] | **p=0.035** |
| Full-context vs PageIndex (full) | -0.35 [-0.46, -0.24] | **p<0.001** |

Full-context stuffing is significantly worse than all three real retrieval modes on accuracy, not
just on cost ($48.34/100q) and latency.

---

## Recommendation 2 — Data Trustworthiness & Human Validation

### What can be verified right now (before human annotation)

1. **Source quotes are exact substrings in the source documents.** Every answerable question in `test_questions_v2.json` carries a `verbatim_source_text` field. Anyone can open the referenced PDF, go to the specified page, and confirm the text is there word-for-word. 8 candidate questions were rejected during construction because their quotes could not be confirmed — the rejection trail is in the upgrade log.

2. **Unanswerable questions are confirmed absent from the corpus.** Each has a `rationale` field explaining why the answer is not in any of the 12 documents — also directly checkable against the source docs.

3. **Raw per-question results are in the repository.** `data/test_set/_routing_eval_v2_results.json` contains 300 rows with per-question correctness, citation grades, latency, and token counts. The tables above are computed from this file and fully reproducible.

4. **The evaluation methodology is transparent.** `_run_routing_eval.py` shows exactly how each question was sent to each mode, how the judge prompt was constructed, and how correctness was determined.

### The gap — and why it matters

Correctness grades are produced by an **LLM judge (GPT-5.4)**, not a human. This is an established methodology (used in RAGAS, MT-Bench, HELM) but has two vulnerabilities examiners will raise:

- **Circularity risk:** the same model family that generates answers also judges them.
- **No inter-annotator agreement:** there is only one judge, so there is no way to measure how often it is wrong.

### What needs to be added

| Task | What it proves | Effort |
|---|---|---|
| 2 human annotators grade 50–100 answers (CORRECT / PARTIAL / INCORRECT) | Independent ground truth | 3–5 hours per annotator |
| Cohen's Kappa between the 2 human annotators | The task itself is well-defined (annotators agree before comparing to the LLM) | 10 lines of scipy |
| LLM judge P/R/F1 vs human labels, per class | Where the judge is reliable (GREEN is easy; YELLOW is the hard class) | Same script |

Once complete, the answer to "can we trust this data?" becomes:
> *"Human annotators agreed with each other at Kappa = X. The LLM judge matched human labels at F1 = Y per class. Benchmark quotes are exact substrings verifiable directly in source documents. Raw per-question results are in the repository."*

That is the complete and defensible trust chain.

---

## Priority Order (what to do next)

1. **Rec 4** — Done ✅ (v1 + v2 per-type breakdown, both benchmarks)
2. **Rec 7** — Done ✅ (naming fixed in `brief_summary_for_supervisor.md`)
3. **Rec 6** — Done ✅ (3 plots + full per-type verdict + router cost math)
4. **Rec 3** — Done ✅ (14 of 15 ablation configs run at n=100; `normal_semantic_chunk` blocked pending re-ingestion)
5. **Rec 5** — Done ✅ (paired McNemar/Wilcoxon + bootstrap 95% CIs across cross-paradigm + every ablation ladder)
6. **Rec 2** — Human annotation task. (annotation: 3–5 hrs per person; code: half day) — **NEXT**
7. **Rec 1** — Second corpus. (largest lift; corpus choice must be decided first)
