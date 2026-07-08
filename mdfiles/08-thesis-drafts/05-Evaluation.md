# Chapter 5 — Evaluation

> **Draft.** Assembled from the empirical findings in `mdfiles/03-findings/`. Every
> number here traces to a results file in `results/` or `data/test_set/`. Figures
> referenced (`results/*.png`) already exist. Prose to be tightened during thesis
> editing; tables and numbers are final.

This chapter answers the thesis's central questions empirically: (1) can citation
faithfulness be graded automatically and *trusted*; (2) which retrieval paradigm
produces the most trustworthy answers, and does the answer depend on the question
type; (3) which components of each paradigm actually matter; (4) what is the
accuracy–cost–latency trade-off; and (5) do the findings generalise beyond a single
corpus.

---

## 5.1 Experimental Setup

### 5.1.1 Corpora

Two independent, bounded enterprise corpora, each ingested identically into all
three retrieval modes:

- **Corpus 1 — University of Michigan:** 12 institutional policy/governance
  documents (Faculty Handbook + 11 SPGs and reports), 145 pages.
- **Corpus 2 — Nestlé:** 11 corporate governance/compliance documents (Code of
  Business Conduct, Human Rights, Responsible Sourcing, Anti-Bribery, etc.), 114
  pages. A different organisation in the same policy genre, added specifically to
  test generalisation (§5.7).

### 5.1.2 Benchmarks

Three hand-verified question sets, each with the same construction discipline:
every answerable question's expected answer is anchored to a verbatim substring
confirmed present in the source document, and every *unanswerable* question is
confirmed absent from the entire corpus.

| Benchmark | Corpus | N | Categories |
|---|---|---|---|
| v1 | 1 | 100 | factual, relational, multi-hop, unanswerable, ambiguous |
| v2 | 1 | 100 | 9 router-oriented types (local_fact, definitional, relational, procedural_obligation, negation_scope, numeric_enumeration, multi_hop_synthesis, cross_doc_disambiguation, unanswerable) |
| corpus-2 | 2 | 62 | same 9 types as v2 |

The v2 set was built fresh with zero overlap with v1 (max Jaccard 0.46) and no
stored routing predictions, so it functions as a clean held-out benchmark.

### 5.1.3 Fair-comparison controls

All three retrieval modes share: the same corpus, the same generation model
(GPT-5.4), the same hardened answer prompt, and the same grading. **The only
independent variable is the retrieval method.** The hardened prompt instructs the
model to first decide whether the sources contain the *specific* fact asked and to
refuse cleanly otherwise — applied identically to all modes so abstention is a fair
axis of comparison.

### 5.1.4 Metrics

- **Correctness** vs ground truth: CORRECT / PARTIAL / INCORRECT (LLM-as-judge,
  validated in §5.2).
- **Citation faithfulness:** Green / Yellow / Red per cited claim, plus a
  continuous 0–1 score.
- **Retrieval Hit@5 / MRR:** deterministic, noise-free (retrieval is not subject
  to generation non-determinism).
- **Abstention rate:** fraction of questions refused.
- **Latency** (wall-clock retrieval + generation) and **cost** (USD per query,
  from token usage).

A methodological note recurs throughout: **GPT-5.4 generation is not deterministic
run-to-run even at temperature 0** (measured directly: ~95/100 answers differ in
wording between runs, but 0/100 flip grade on identical text — the judge is
consistent, the generator is not). Correctness figures therefore carry
±several-question noise; the deterministic retrieval@k metric is reported alongside
as the noise-free anchor.

---

## 5.2 Validating the Judge (answering "how do you validate the validator?")

All correctness and faithfulness grades are produced by an LLM judge. To rule out
circularity, a human annotator graded a blind sample and the judge was scored
against the human labels (`results/human_annotation_agreement.json`).

**Correctness judge — 300 items, 94.3% agreement:**

| Class | Precision | Recall | F1 |
|---|---|---|---|
| CORRECT | 0.957 | 0.987 | 0.972 |
| INCORRECT | 0.945 | 0.963 | 0.954 |
| PARTIAL | 0.600 | 0.333 | 0.429 |

**Citation (G/Y/R) judge — 135 stratified items, 88.9% population-adjusted:**
GREEN 97.9%, RED 83.9%, **YELLOW 26.3%**.

Both judges show the same pattern: near-perfect on the clear classes, weak on the
ambiguous middle (PARTIAL / YELLOW), where human annotators tend to collapse the
boundary into a decisive call rather than hedge. This is a documented limitation,
not a hidden one: **the automated grading is reliable for the clear-cut cases that
dominate, and its uncertainty is concentrated exactly where human judgement is also
least consistent.** (Inter-annotator Cohen's Kappa with a second annotator remains
future work.)

---

## 5.3 Cross-Paradigm Comparison (headline result)

On the v2 benchmark (100 questions, fair comparison):

| Mode | Correct/100 | Abstain | GREEN | RED | Latency | Cost/100 |
|---|---|---|---|---|---|---|
| **PageIndex** | **91** | 10% | 89% | 0% | 15.4s | $2.37 |
| Graph RAG | 78 | 23% | 86% | 1% | 3.4s | $0.66 |
| Normal RAG | 77 | 24% | 87% | 0% | 4.1s | $0.69 |

**Statistical significance** (paired McNemar's exact test,
`results/significance_tests.json`): PageIndex's advantage over Normal (p = 0.004)
and Graph (p = 0.007) is significant; **Normal vs Graph is not distinguishable
(p = 1.0)**. Latency differences are all highly significant (p < 0.001) — Graph is
significantly the fastest.

So the accuracy ranking is **PageIndex ≫ (Graph ≈ Normal)**, and PageIndex pays for
it: ~3.4× the cost and ~4× the latency of the other two.

---

## 5.4 Per-Question-Type Analysis — "retrieval ≠ synthesis"

Breaking the v2 result down by question type (correct out of n):

| Type | n | Normal | Graph | PageIndex |
|---|---|---|---|---|
| local_fact | 11 | 7 | 8 | **9** |
| definitional | 12 | 10 | 6 | **12** |
| relational | 12 | **12** | **12** | 11 |
| procedural_obligation | 13 | 11 | 11 | **12** |
| negation_scope | 10 | 9 | 9 | 9 |
| numeric_enumeration | 10 | **10** | **10** | 9 |
| multi_hop_synthesis | 12 | 7 | 8 | **11** |
| cross_doc_disambiguation | 10 | 1 | 4 | **10** |
| unanswerable | 10 | **10** | **10** | 8 |

The **central finding** is the cross-document row. On these questions, all three
paradigms *retrieve* the correct pages ~10/10 times (deterministic Hit@5), yet
Normal RAG *synthesises* a correct answer only **1 time in 10**, while PageIndex
gets **10/10**. The bottleneck is not finding the evidence — it is reasoning across
it. PageIndex's tree-structured navigation is what lets the generator combine
information spanning documents; flat similarity retrieval delivers the same
evidence but the generator fails to integrate it. This **retrieval ≠ synthesis**
gap is the thesis's sharpest empirical result.

Conversely, Graph RAG and Normal RAG win or tie on relational, numeric, and
unanswerable questions — at ~4× lower cost and latency — because those types need
precise lexical/entity retrieval, not cross-context synthesis. **No single paradigm
dominates every type.**

---

## 5.5 Ablation Study — which components matter

15 configurations run to n = 100 on the v1 benchmark, with paired significance
tests (`results/comparison_table.csv`, `results/significance_tests.json`).

**Normal RAG ladder:**

| Configuration | Accuracy |
|---|---|
| BM25 only | 12 |
| Dense only | 73 |
| Dense + BM25 | 73 |
| Dense + BM25 + RRF fusion | 70 |
| Dense + BM25 + RRF + reranker | 71 |
| + hierarchical chunking | 73 |

Only the **BM25→dense** jump is statistically significant (p < 0.001, +61pp).
Every component added on top of dense retrieval — sparse fusion, RRF, cross-encoder
reranking, chunking strategy — is **not statistically distinguishable from
dense-only** at n = 100. The "full pipeline" is not proven better than dense
retrieval alone on this corpus: an honest and somewhat deflationary finding.

**Graph RAG ladder:**

| Configuration | Accuracy |
|---|---|
| Entity-BM25 only | 27 |
| + chunk-direct BM25 | 67 |
| + Personalised PageRank | 67 |
| + score-mass floor (full stack) | 69 |

The **chunk-direct channel** is the single significant component (+40pp,
p < 0.001) — it is Graph RAG's backbone. PPR and the floor do not move *overall*
accuracy significantly (though PPR contributes to specific relational cases a single
aggregate metric cannot isolate).

**PageIndex depth:** shallow (83) < medium (88) < full (91). The accuracy trend is
monotone but neither depth step is significant at n = 100; the **latency cost of
each depth increase is highly significant**, so depth trades latency for a
statistically-unconfirmed accuracy gain.

**Full-context baseline:** dumping the whole corpus into the context window scores
56/100 — **significantly worse than all three retrieval modes** (p = 0.003 / 0.035
/ < 0.001) *and* costs $48.34 per 100 questions (vs < $2.40 for the most expensive
retrieval method). This directly refutes the "just use a long context window"
alternative.

---

## 5.6 Cost–Latency Trade-off and the Routing Case

| Strategy | Correct/100 | Cost/query | Avg latency | Worst-case latency |
|---|---|---|---|---|
| Normal RAG | 77 | $0.0069 | 4.1s | ~15s |
| Graph RAG | 78 | $0.0066 | 3.4s | ~12s |
| PageIndex | 91 | $0.0237 | 15.4s | **126s** |
| **Type-aware router** | **95** | **$0.0168** | 11.4s | ~50s |

(Figures: `results/cost_accuracy_pareto.png`, `cost_latency_pareto.png`,
`cost_per_type.png`.)

PageIndex is justified *only* for the synthesis-heavy types where no cheaper mode
competes (cross-doc 10/10 vs Normal 1/10; multi-hop; definitional). For the other
~66% of question types, cheaper modes match or beat it. Routing each question to
the best paradigm for its type projects to **95/100 at 29% lower cost and 26% lower
latency than always-PageIndex** — the Pareto-optimal operating point, and the
data-driven motivation for the agentic-routing contribution. PageIndex's 126s
worst case occurs precisely on cross-doc questions (the "51-tool cliff" on the
185-node Faculty Handbook tree), which the router also mitigates by calling
PageIndex less often.

---

## 5.7 Generalisation — Second Corpus (Nestlé)

The same 3-mode evaluation on the Nestlé benchmark, scaled to 99 verified questions
(11 per category × 9 types, 11/11 docs; `results/corpus2_eval.json`):

| Mode | Corpus 1 (v2, /100) | Corpus 2 (Nestlé, /99) |
|---|---|---|
| PageIndex | **91** | 72 (73%) |
| Normal | 77 | **77 (78%)** |
| Graph | 78 | 65 (66%) |

**The paradigm ranking does not transfer.** PageIndex dominates corpus 1 by 14
points; on corpus 2 it is *beaten by plain vector RAG* (Normal 78% > PageIndex 73%
> Graph 66%). PageIndex's decisive corpus-1 advantage on the synthesis types
**inverts**: cross-doc goes from 10/10 (corpus 1) to **2/11, its worst type** on
corpus 2; multi-hop from 11/12 to tied-last. Normal RAG wins corpus-2 cross-doc
(6/11).

**Root-cause diagnosis (from the tree files + per-question failure modes).**
PageIndex's mechanism is LLM reasoning over a hierarchical table-of-contents tree.
Corpus 1's Faculty Handbook yields a **185-node** tree; Nestlé's short, flat policy
documents yield **1–2-node trees** (e.g. the Anti-Bribery guidance is a single
node). With no hierarchy to navigate, PageIndex's core advantage is absent and it
degrades to whole-document context at 3× the cost. Its cross-doc failures are
**not** retrieval misses — its deterministic Hit@5 (9/11) equals Normal RAG's — but
downstream: of the cross-doc questions it got wrong, every one had retrieved the
correct page, and it needlessly *abstained* on 5/11 (its section-level context is
broader and noisier than Normal's focused chunks, so under the refuse-if-uncertain
prompt the generator bails rather than synthesises across two flat docs).

**The generalisable finding is therefore conditional, not a fixed ranking:**
*reasoning-based retrieval (PageIndex) is worth its cost only for large,
hierarchically-structured documents; on small, flat corpora, vector retrieval is
both cheaper and more accurate.* Document structure — not merely question type —
governs which paradigm wins.

**What does transfer** across both corpora: Graph RAG's high-GREEN /
high-abstention trustworthy-refusal profile; all three modes solving unanswerable
questions; Normal's strength on local-fact/procedural/numeric; and the cost/latency
ordering (Graph cheapest and fastest, PageIndex most expensive and slowest). Also
notable: **no 100s latency cliff on corpus 2** (max 24.7s vs corpus 1's 126s) —
small documents never build a tree large enough to trigger the 51-tool cliff,
confirming the same structure-dependence in the latency axis.

**Honest caveat:** the corpus-2 synthesis questions were programmatically authored
with looser anchoring than corpus 1's hand-built set, which may depress *all* modes'
synthesis scores; but the PageIndex cross-doc reversal is consistent across two
independent runs and is mechanistically explained by the degenerate trees, so it is
not merely a test-set artefact. A hand-curated harder synthesis subset and
corpus-2 significance tests remain optional follow-ups.

This is precisely the answer to "is this just a case study?": the study identifies
which findings are robust across corpora (faithfulness profiles, abstention,
cost/latency, and the *structure-dependence* of the reasoning-based paradigm) and
which are corpus-specific (the absolute ranking) — and explains *why* the
corpus-specific ones shift.

---

## 5.8 Summary of Findings

1. The automated judge agrees with human grading at 94.3% (correctness) and 88.9%
   (citation faithfulness); uncertainty is concentrated on the PARTIAL/YELLOW
   boundary.
2. PageIndex is the most accurate paradigm (statistically significant), but Normal
   and Graph are statistically indistinguishable from each other and ~4× cheaper.
3. **Retrieval ≠ synthesis:** on cross-document questions all paradigms retrieve
   the right evidence; only PageIndex reliably reasons across it (10/10 vs 1/10).
4. Ablation: only dense retrieval (Normal) and the chunk-direct channel (Graph) are
   statistically load-bearing; sparse fusion, reranking, and PPR are not
   independently significant at n = 100.
5. Full-context stuffing is significantly worse *and* ~20–70× more expensive than
   retrieval — the long-context alternative is refuted.
6. A type-aware router is Pareto-optimal (95/100 at −29% cost vs always-PageIndex).
7. The **paradigm ranking does not generalise** to a second corpus: PageIndex
   dominates the U-M corpus (91) but is beaten by Normal RAG on the flat Nestlé
   corpus (73 vs 78). Diagnosis: PageIndex's tree-reasoning advantage is
   document-structure-dependent — Nestlé's small flat docs give degenerate 1–2-node
   trees, and its cross-doc failures are downstream synthesis/abstention, not
   retrieval (Hit@5 equals Normal's). What *does* transfer: faithfulness profiles,
   abstention behaviour, cost/latency ordering, and — as a conditional rule —
   reasoning-based retrieval paying off only for large structured documents.

---

## Related notes
- [[2026-07-06_human-annotation-judge-validation]] · [[2026-07-06_full-ablation-run-and-significance-tests]] · [[2026-06-03_routing-benchmark-v2-per-type-matrix]] · [[2026-06-17_cost-analysis-pageindex-justified]] · [[2026-07-07_corpus2-generalization-eval]] · [[2026-06-02_phaseC-abstention-and-retrieval-metrics]]
