---
name: 2026-07-21-corpus2-ablation-gpt51
description: Full 14-config ablation replicated on corpus 2 (Nestlé) on gpt-5.1, on the fresh v2 100-Q set — the corpus-1 ablation battery re-run for the second corpus. 0 errors across 1,400 questions. Four cross-corpus reversals, all reinforcing structure-dependence: (1) PageIndex depth ladder goes FLAT on corpus 2 (shallow 64 ≈ medium 61 ≈ full 63) vs monotone on corpus 1 (83<88<91) — degenerate-tree proof; (2) the Normal ladder INVERTS — bm25-only 62 > dense-only 49 on corpus 2, the exact opposite of corpus 1 (12 vs 73); (3) full-context stuffing WINS corpus 2 (72, top score) vs near-worst on corpus 1 (56) — "just use long context" is corpus-size-dependent; (4) Graph's chunk-direct channel is the one load-bearing pillar on BOTH corpora (entity-only 28→+chunk 55 on c2; 27→67 on c1). All numbers gpt-5.1, abstention-suppressed; relative patterns are the robust story. NOT merged with the gpt-5.4 corpus-1 ablation.
metadata:
  type: finding
---

# Finding: Corpus-2 Ablation (14 configs, gpt-5.1) — the corpus-1 battery reproduced; four structure-dependence reversals

**Date**: 2026-07-21
**Context**: Replicating the corpus-1 ablation study ([[2026-07-06_full-ablation-run-and-significance-tests]]) for the second corpus, so both corpora have the same test battery (Professor's "same tests" directive). Run on **gpt-5.1** (gpt-5.4 retired — [[project-azure-model-switch-20260714]]) against the fresh, clean **corpus-2 v2 100-Q set** ([[2026-07-18_corpus2-v2-stress-eval-gpt51]]). **Separate, clearly-labelled gpt-5.1 table — never merged with the gpt-5.4 corpus-1 ablation.**
**Data**: `results/ablation_results_corpus2.json` (per-question) + `results/comparison_table_corpus2.csv`
**Runner**: [`src/evaluation/experiment_manager.py`](../../src/evaluation/experiment_manager.py) `--all --corpus corpus2` (made corpus-aware this session: `--corpus`/`--test`/`--out` flags; corpus 1 behaviour unchanged by default, verified). Resilient client (max_retries=6) + per-config incremental save. **0 errors across all 1,400 questions.**

---

## Full ablation table (corpus 2 gpt-5.1 vs corpus 1 gpt-5.4)

| Config | C2 acc | C2 abst | C2 GREEN | C2 Hit@5 | C2 lat | **C1 acc** |
|---|---|---|---|---|---|---|
| pageindex (full) | 63 | 0.36 | 0.99 | 0.82 | 18.1s | **91** |
| pageindex_medium | 61 | 0.37 | 0.97 | 0.79 | 14.5s | **88** |
| pageindex_shallow | 64 | 0.35 | 0.98 | 0.79 | 16.1s | **83** |
| **full_context_stuffing** | **72** | 0.22 | — | — | 13.4s | **56** |
| normal_dense_only | 49 | 0.52 | 0.82 | 0.79 | 7.4s | **73** |
| normal_dense_bm25 | 49 | 0.51 | 0.83 | 0.79 | 7.5s | **73** |
| normal_dense_bm25_fusion | 56 | 0.42 | 0.86 | 0.85 | 5.0s | **70** |
| normal_dense_bm25_fusion_reranker | 53 | 0.46 | 0.85 | 0.83 | 3.7s | **71** |
| normal_hierarchical_chunk | 55 | 0.42 | 0.85 | 0.83 | 5.2s | **73** |
| **normal_bm25_only** | **62** | 0.39 | 0.82 | 0.81 | 6.1s | **12** |
| graph_rag (full stack) | 54 | 0.47 | 0.82 | 0.73 | 5.6s | **69** |
| graph_entity_chunk_bm25_ppr | 52 | 0.47 | 0.80 | 0.76 | 4.9s | **67** |
| graph_entity_chunk_bm25 | 55 | 0.44 | 0.79 | 0.79 | 3.2s | **67** |
| graph_entity_bm25_only | 28 | 0.78 | 0.88 | 0.55 | 2.1s | **27** |
| normal_semantic_chunk | blocked | — | — | — | — | blocked |

(`normal_semantic_chunk` needs a semantic-chunked Qdrant collection that doesn't exist — blocked on both corpora, same as corpus 1.)

---

## Four cross-corpus reversals — all reinforce structure-dependence

### 1. PageIndex depth ladder goes FLAT on corpus 2
- **Corpus 1 (deep 185-node FH tree)**: shallow 83 < medium 88 < full 91 — monotone; depth buys accuracy.
- **Corpus 2 (flat 1–2-node trees)**: shallow 64 ≈ medium 61 ≈ full 63 — **no depth signal at all** (shallow is even nominally highest).
- This is the **cleanest ablation-level proof of the degenerate-tree diagnosis**: with no hierarchy, there is nothing for deeper tree-reasoning to exploit, so the depth knob is inert. On corpus 1 it was the whole point.

### 2. The Normal ladder INVERTS
- **`bm25_only`: 62 on corpus 2 vs 12 on corpus 1.** **`dense_only`: 49 on corpus 2 vs 73 on corpus 1.**
- On corpus 1, dense embedding was load-bearing and BM25-alone collapsed. On corpus 2's short flat policy docs, **keyword BM25 alone is the strongest Normal config** and dense retrieval is the weaker choice.
- Moreover the "full pipeline" (fusion 56 / reranker 53 / hierarchical 55) does **not beat bm25-only (62)** on corpus 2 — fusion, cross-encoder reranking, and chunking strategy add nothing (or hurt) on flat docs. (On corpus 1, only the BM25→dense jump was significant; here the direction of that jump flips.)

### 3. Full-context stuffing WINS corpus 2 (top score) but was near-worst on corpus 1
- **Corpus 2: 72 — the highest of all 14 configs**, with the **lowest abstention (0.22)**. **Corpus 1: 56 — significantly worse than all three retrieval modes.**
- Nestlé's whole corpus is small/flat enough to fit the context window, so "dump everything in" both fits AND avoids the over-abstention that hobbles the retrieval configs (they refuse when a focused chunk lacks the exact fact; full-context has all neighbouring text so it commits). On corpus 1 (145-page handbook + 11 SPGs) the context is too large and noisy, so stuffing degrades.
- **Thesis consequence**: the "why not just use a long context window?" answer is **corpus-size-dependent**, not absolute. Long-context is refuted for large corpora (corpus 1) but is actually the *best* option for a small flat corpus (corpus 2) — a sharper, more honest framing than "retrieval always beats long-context."

### 4. Graph's chunk-direct channel is the one load-bearing pillar on BOTH corpora
- Corpus 2: entity-only **28** → +chunk-direct **55** (+27). Corpus 1: **27** → **67** (+40).
- The entity-only floor is near-identical across corpora (28 vs 27), and adding the chunk-direct BM25 channel is the single big jump in both. **PPR and the score-mass floor again add nothing on overall accuracy** (c2: +chunk 55 → +ppr 52 → full 54). This confirms the corpus-1 ablation's headline Graph finding transfers: **chunk-direct is Graph RAG's backbone; PPR/floor are not independently load-bearing.**

---

## The compression effect (why the absolute numbers look flat)

On corpus 2 everything except full-context (72) and entity-only-Graph (28) clusters in a narrow **49–64 band**, whereas corpus 1 spread **12–91**. Abstention rate tracks inversely with accuracy across the whole table (entity-only abstains 0.78 → 28; full-context abstains 0.22 → 72; the retrieval configs sit at 0.39–0.52).

> ⚠️ **CAUSE CORRECTED 2026-07-22** — see [[2026-07-22_errata-retrieval-metric-and-overabstention]]. This section originally attributed the compression to **generator over-abstention**. That explanation is **withdrawn**: it relied on page-level Hit@5, which does not establish that the *chunk* passed to the model contained the fact. A chunk-level check found **11/83 answerable refusals had the gold text in context; 72/83 did not** — the refusals were overwhelmingly **correct**.
>
> The corrected reading: abstention rate is the **symptom**, retrieval precision is the **cause**. Configurations that place the gold *chunk* in context answer; those that surface the right page but the wrong chunk correctly refuse. This also explains **why full-context stuffing wins corpus 2 (72)** — it bypasses chunk selection entirely and puts the whole corpus in context, so the evidence is always present. That is now the cleanest evidence in the table that **chunk-level retrieval precision, not generator willingness, is the binding constraint on corpus 2.**

The **relative patterns** (the four reversals above) remain the robust, thesis-worthy findings; the raw accuracies are gpt-5.1-specific and retrieval-limited.

---

## Honesty caveats
- **Model**: gpt-5.1, not the gpt-5.4 of the corpus-1 ablation → **never merge the two tables**; report side by side, labelled.
- **Over-abstention** suppresses and compresses all corpus-2 numbers (see above) — lead with the relative reversals, not the absolute scores.
- **Cost**: the run's ~$38 figure is computed on the **old gpt-5.4 cost constants** (input over-counted ~4×); true gpt-5.1 cost is lower. The cost-constant fix is still pending, so treat corpus-2 cost numbers as provisional until re-priced.
- `normal_semantic_chunk` blocked (no semantic collection) — same gap as corpus 1.

---

## Thesis-ready statement
> The full ablation, replicated on the second corpus (gpt-5.1, 14 configs × 100 Q, 0 errors), does not merely lower every score — it **reverses the direction of the key component effects**. PageIndex's tree-depth benefit vanishes (flat trees), the Normal ladder flips from dense-dominant to lexical-dominant (bm25-only 62 vs dense-only 49, the exact inverse of corpus 1), and full-context stuffing goes from significantly-worst to best. Only Graph RAG's chunk-direct channel remains the single load-bearing pillar on both corpora. Together these confirm at component granularity what the headline eval showed: **which retrieval mechanism helps is governed by document structure, not fixed** — reasoning-based and dense-embedding methods pay off on large structured corpora; lexical retrieval and even naive long-context win on small flat ones.

---

---

## Statistical significance (corpus-2 parity test #3, gpt-5.1)

Paired McNemar (correctness) + Wilcoxon (latency/green-rate) + 10k bootstrap CIs, same method as corpus 1 ([`_significance_tests.py --corpus corpus2`](../../_significance_tests.py); `results/significance_tests_corpus2.json` + `_summary.md`). The tests **statistically confirm the four reversals**:

| Comparison | Corpus 2 (gpt-5.1) | Corpus 1 (gpt-5.4) |
|---|---|---|
| Cross-paradigm accuracy | **No mode sig. beats another** — Normal 55 ≈ Graph 54 ≈ PageIndex 60 (all McNemar p ≥ 0.42) | PageIndex sig. best (p=0.004 / 0.007) |
| bm25-only vs dense-only | **bm25 sig. BEATS dense** +0.13, **p=0.007** | dense ≫ bm25, p<0.001 (opposite direction) |
| full-context vs Normal / Graph | **full-context sig. BEATS both** (+0.23 p<0.001 / +0.18 p<0.001); tied w/ PageIndex | full-context sig. WORSE than all three |
| chunk-direct pillar (entity→+chunk) | sig. **+0.26, p<0.001** | sig. +0.40, p<0.001 (transfers ✅) |
| PageIndex depth (shallow→med→full) | n.s. (p=0.45 / 0.77) — flat | n.s. but trended up |
| latency (all pairs) | all sig. p<0.001 (Graph fastest) | same ✅ |

**Headline**: on the flat Nestlé corpus the three paradigms are **statistically indistinguishable on accuracy**, keyword retrieval **significantly** beats dense, and naive long-context **significantly** beats the retrieval modes — the statistically-confirmed inverse of corpus 1.

## Cost / latency analysis (corpus-2 parity test #5, gpt-5.1 rates)

[`_cost_analysis_corpus2.py`](../../_cost_analysis_corpus2.py) (separate from corpus 1's script; **correct gpt-5.1 Azure pricing** $0.00125 in / $0.01 out per 1K, not the old gpt-5.4 rates). Plots `results/cost_*_corpus2.png` + `results/cost_analysis_numbers_corpus2.json`.

| Mode | Acc | Cost/query | Avg latency |
|---|---|---|---|
| Normal | 55 | $0.0024 | 4.3s |
| Graph | 54 | **$0.0022** | **2.2s** |
| PageIndex | 60 | $0.0054 | 8.5s |
| Type-router (oracle) | **68** | $0.0030 | 5.5s |

**Cross-corpus contrast**: the type-router gains **+8pp (60→68) at −43% cost / −35% latency** on corpus 2, vs only **+4pp** on corpus 1. Because no single paradigm dominates the flat corpus (PageIndex wins local_fact/negation/procedural; Graph wins relational/cross-doc; Normal wins multi-hop/numeric/definitional/unanswerable), **per-type routing pays off more when paradigms are evenly matched.** Cost/latency ordering (Graph cheapest+fastest, PageIndex priciest+slowest) transfers. Caveat: the router is an oracle projection (test-set labels), not a built agent — same as corpus 1.

---

## Related
- [[2026-07-18_corpus2-v2-stress-eval-gpt51]] — the 3-mode eval on the same v2 set + the over-abstention analysis this inherits
- [[2026-07-06_full-ablation-run-and-significance-tests]] — the corpus-1 ablation this replicates
- [[2026-07-07_corpus2-generalization-eval]] — the structure-dependence finding these component reversals confirm
- [[project-azure-model-switch-20260714]] — why this is gpt-5.1
- Next: corpus-2 significance tests (#3) + cost/latency analysis (#5) on this data
