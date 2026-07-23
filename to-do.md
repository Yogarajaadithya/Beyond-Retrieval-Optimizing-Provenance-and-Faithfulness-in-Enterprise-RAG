# To-Do — Deferred Tasks

> Things we decided to skip for now and come back to later.
> Cross off (~~strike~~) when done, add date completed.
> **Note:** multi-doc work has its own running log in [upgrade.md §13](upgrade.md) — this file is for thesis-level pending items, not the granular multi-doc execution trail.

> **Recently completed in the multi-doc track** (full detail in upgrade.md §13): Doc 2 + Doc 3 ingested across all 3 modes; doc-aware Level-2 extraction prompt; diagnostic suite + 6 failure-mode characterization (2 fixed); **lexical-graph rework / Option B done 2026-05-14** (DB `thesis-mdv2`, Graph RAG now matches neo4j-graphrag-python canonical pattern, provenance-collapse engineering bug fixed). The body-text-rule limitation remains as the legitimate paradigm-level Graph RAG finding.

> **🆕 2026-05-25 — Four-pillar Graph RAG stack landed** (centrepiece: [[2026-05-25_pillar-1-bm25-implemented-verified]] / [mdfiles/03-findings/2026-05-25_pillar-1-bm25-implemented-verified.md](mdfiles/03-findings/2026-05-25_pillar-1-bm25-implemented-verified.md)):
> - **Pillar 1** (Lucene BM25 on `Entity.name` + `Chunk.text`) — closes F1 + F2 keyword brittleness ✅
> - **Pillar 1.5** (acronym-aware keyword extraction, plural-s strip) — closes ICOI/VPRI tokenization mismatch ✅
> - **Pillar 2** (score-mass per-doc cap) — tested, REVERTED at 12-doc scale; scale-specific finding ⚖️
> - **Pillar 4** (Personalized PageRank seeded on BM25 top-5, RRF-fused) — closes relational-but-keyword-missing failure ✅
> - **Pillar 5.2 + 5.3** (chunk regex-tagging + question-class-aware chunk-direct retrieval) — closes F3-tagged subset ✅
> - **Pillar 9** (per-query JSON trace + answer-citation validation) — closes Trace Logger row in CLAUDE.md ✅
> - **Pillar 7** (Hybrid Retriever — Normal + Graph fusion) — DEFERRED to end-of-project per [[2026-05-25_defer-pillar-7-hybrid-retriever]] 📌
> - **Abstention heuristic** refined → pilot reads clean **11/14 answered, 2/2 unanswerable refused, 0 unexpected** through Graph RAG
> - **Remaining paradigm-level limit**: F3-untagged (deep body prose without modal/temporal patterns) — see [[Body-Text-Rule-Limitation]]

> **🆕 2026-05-26 — Autonomous batch:**
> - **Parallel pilot harnesses** ([`_full_pilot_test_normal.py`](_full_pilot_test_normal.py), [`_full_pilot_test_pageindex.py`](_full_pilot_test_pageindex.py)) — same schema as the Graph RAG one; ready to produce the first cross-paradigm comparison ✅
> - **Continuous faithfulness scorer** ([`src/validation/continuous_scorer.py`](src/validation/continuous_scorer.py)) — 0-1 score + `correlate_with_discrete()` (Pearson r). Answers *"why 3 classes not continuous?"* ✅
> - **9 ablation experiment YAML configs** in [`config/experiments/`](config/experiments/) — Normal RAG (4 variants), chunking axis (2), Graph RAG (four-pillar flags), PageIndex, full-context baseline. README documents schema + 3 deferred configs ✅
> - **Remaining bottlenecks**: write `experiment_manager.py` runner; scale-up test set 14 → 100+ (user-gated)

> **🆕 2026-06-02 — Graph RAG quality program, Phase A landed** (centrepiece: [[2026-06-02_phaseA-multichannel-retrieval-graphrag]] / [mdfiles/03-findings/2026-06-02_phaseA-multichannel-retrieval-graphrag.md](mdfiles/03-findings/2026-06-02_phaseA-multichannel-retrieval-graphrag.md)):
> - **Phase A — multi-channel vectorless retrieval** ([`src/graph_rag/graph_retriever.py`](src/graph_rag/graph_retriever.py), [`src/graph_rag/graph_store.py`](src/graph_rag/graph_store.py)): entity-mediated BM25+PPR + always-on chunk-direct BM25 + chunk-in-PPR (hetero `:Entity`+`:Chunk` GDS projection), chunk-level RRF with query-routed weights, query-type-aware diversification, direct-channel floor. **Graph RAG 48→63/100 (+15)** (two stages: core 48→54, floor retune 54→63); factual 15→24, relational 10→17, ambiguous 4→8; **GREEN 74→81%, RED 7→3%, abstentions 28→6**. NO re-ingestion. ✅ ⚠️ GPT-5.4 nondeterministic run-to-run → "low-60s, robustly +12–16"; retrieval deterministic.
> - **21-agent flip-verification workflow**: 12 genuine gains confirmed, 4 real regressions (one root cause, fixed by the floor), 3 unanswerable "losses" shown to be abstention-detector artifacts (not confabulations). ✅
> - **Phase C — abstention hardening + deterministic retrieval metric** ✅ ([[2026-06-02_phaseC-abstention-and-retrieval-metrics]]): C1 prompt hardening (clean refusal, no adjacent-fact narration) + C2 robust `detect_abstain` restored **unanswerable 3→9/9 (perfect)**, correctness **63→68**, GREEN 81→87% / RED 3→1%. C3 added a **deterministic retrieval@k** metric ([`_retrieval_at_k.py`](_retrieval_at_k.py)) — noise-free headline: **Hit@5 71→92%** (multi_hop 65→100%). Forced confidence gate proved unnecessary. **Full arc: 48→54→63→68.**
> - **Decomposition scopes what's left**: retrieval near-ceiling (92%), residual gap is SYNTHESIS (multi_hop 100% retrieved / 55% correct).
> - **Phase B — 📌 DEFERRED to project wrap-up** (user decision 2026-06-02): enriched re-ingestion (new DB `thesis-mdv3`, additive `:Claim` + GraphCompliance `:ComplianceUnit` nodes). Design/ADR is **execute-ready**: [[2026-06-02_phase-b-enriched-ingestion-design]]. Honest framing: contribution-first, correctness-modest. Revisit at the end if time allows; re-entry = create `thesis-mdv3` + run Gate 1. Same discipline as Pillar 7 / PageIndex-latency deferrals.
> - **Methodology TODO**: cross-paradigm re-benchmark must apply the C1 abstention prompt to Normal/PageIndex too (or declare Graph's abstention discipline a deliberate paradigm-specific enhancement); lead with deterministic retrieval@k given GPT-5.4 generation noise.
> - **First FAIR cross-paradigm comparison** ✅ ([[2026-06-02_fair-cross-paradigm-50q-comparison]]): 50 Q, identical hardened prompt for all 3 modes (only retrieval differs). **PageIndex 49/50, Normal 37, Graph 36** — Graph reached parity with Normal after Phase A+C (was 48 vs 74), overtook it on relational, best faithfulness (RED 0%) + fastest. Graph residual weakness = multi-hop synthesis (4/10). Result: [`_eval_50_3modes.json`](_eval_50_3modes.json). **Next**: optional full-100 fair re-run (less noisy) when API spend is OK.

> **🆕 2026-06-03 — Cleanup + RAGAS fix + Agentic-routing evidence base** (findings: [[2026-06-03_codebase-cleanup-quality-review]], [[2026-06-03_routing-benchmark-v2-per-type-matrix]]):
> - **Codebase cleanup + 9-agent quality review** ✅: deleted 7 scratch files; 10 behavior-preserving fixes applied (verified identical). **Report-only bugs to fix opportunistically**: `vector_store.upsert` uses a random UUID as point-id → re-ingest creates duplicates (**fix before Phase B re-ingestion**); `chunker` infinite-loop guard if overlap≥size; `continuous_scorer.correlate_with_discrete` int-coercion crash; `document_loader` bbox parsed as list (never populated); API non-streaming `/query` None-content 500 + unbounded `_eval_store`.
> - **RAGAS UI speedup** ✅: judge gpt-5.4→gpt-4.1 + `Semaphore(1)` fixed the Compare-view collision (4.8s vs ~30-90s). Retrieval+generation stay gpt-5.4.
> - **Routing benchmark v2 + per-type matrix** ✅ (Contribution 4 evidence): fresh 100-Q v2 set ([`test_questions_v2.json`](data/test_set/test_questions_v2.json), 9 types, verified, 0 overlap, no priors) + fair 100×3 eval → **PageIndex 91 / Graph 78 / Normal 77**; per-type winners derived. **Type-router → ~95/100, beats all-PageIndex (91) at ~30% lower cost.**

#### NEW — Contribution 4 (Agentic Routing) — Phase 4, scoped + ready to build
- [ ] **Build the routing agent** (`src/agentic/`): LLM question-type classifier (query → one of 9 types) → routing table from [[2026-06-03_routing-benchmark-v2-per-type-matrix]] (synthesis/cross-doc/definitional→PageIndex; relational/numeric/abstention→Graph) → optional RED-triggered self-correction (re-route on hallucinated citation).
- [ ] **Evaluate the agent** on the **held-out v1 100** (`test_questions.json`) — clean train/test split since routing is derived from v2. Compare vs each single mode + the type-routed oracle (~95).
> - **Phase B (DEFERRED, needs new DB `thesis-mdv3`)**: ingestion-time claim/compliance-tuple extraction for prose rules neither chunk channel reaches. Phase C (abstention/confidence gate) recovers the unanswerable tradeoff.
> - **Remaining genuine limit**: hard cross-document multi-hop synthesis (TQ-073-style) at this corpus scale.

---

## High Priority (needed before evaluation)

- [x] ~~**Second corpus** (Prof Rec 1)~~ ✅ **DONE END-TO-END 2026-07-07**
  - Corpus 2 = **Nestlé, 11 docs** ingested + isolated across all 3 stores (Normal `nestle_corpus2` · Graph `corpus2` DB · PageIndex `data/pageindex_corpus2/`). Orchestrator `_ingest_corpus2.py`.
  - **Verified 62-Q test set** (`test_questions_corpus2.json`, 11/11 docs, 9 categories; `_build_corpus2_testset.py` + `_topup_corpus2.py`).
  - **Test set scaled to 99 Q** (`_scale_corpus2_to_100.py`, 11/cat × 9 types). **Eval**: **Normal 78% · PageIndex 73% · Graph 66%** — **Normal WINS; ranking does NOT generalize** (opposite of corpus 1). `results/corpus2_eval.json`.
  - **PageIndex diagnosis**: degenerate 1–2-node trees on Nestlé's flat docs → tree advantage gone; cross-doc failure is synthesis+over-abstention not retrieval (Hit@5 = Normal's). **Conditional finding**: reasoning retrieval only pays off for large structured docs. See [[2026-07-07_corpus2-generalization-eval]].
  - **Optional follow-ups**: corpus-2 significance run (cheap); hand-curated harder synthesis subset.

- [x] ~~**Corpus-switch UI + retrieval fixes**~~ ✅ **DONE 2026-07-08**
  - Demo **CORPUS toggle** (U-M / Nestlé) above modes; per-corpus routing across all 3 stores; all 6 combos verified.
  - **BM25 per-corpus fix** (bug: shared chunks file overwritten per-doc → corpus-2 Normal ran BM25 on 12 chunks). Rebuilt per-corpus files; corpus-2 Normal 77→84.
  - **Graph metadata-boost** (corpus-2 only, deep-research-grounded): rank-based floor + image-caption-noise skip; corpus-2 Graph 65→71. Corpus 1 unchanged (verified).
  - **Corrected corpus-2: Normal 84 / Graph 71 / PageIndex 71.** See [[2026-07-08_corpus-switch-bm25-and-graph-metadata-fix]].
  - **Remaining idea (deferred)**: test-set rebalance toward substantive (vs metadata-trivia) questions — the higher-integrity improvement; noise-clean re-ingest judged not worth it (only 3%).

- [x] ~~**Corpus-2 v2 stress eval (fresh 100-Q, gpt-5.1)**~~ ✅ **DONE 2026-07-18**
  - Built a SECOND fully-independent corpus-2 benchmark (`_build_corpus2_v2.py` → `test_questions_corpus2_v2.json`, 100 Q, 0 overlap, no trivia, all verified) + re-ran 3 modes (`_run_corpus2_eval.py --test … --out …`).
  - **PageIndex 60 / Normal 55 / Graph 54**. ⚠️ **The over-abstention explanation is RETRACTED** ([[2026-07-22_errata-retrieval-metric-and-overabstention]]) — it came from page-level Hit@5; chunk-level check shows **11/83 refusals had evidence in context, 72/83 were CORRECT refusals** → real bottleneck is **retrieval precision (right page, wrong chunk)**. Questions remain fair. PageIndex cross-doc collapse (1/11) + synthesis ceiling reproduce. Labelled gpt-5.1, never merged with gpt-5.4. See [[2026-07-18_corpus2-v2-stress-eval-gpt51]].
  - **Optional follow-up**: hand-curate the v2 set to remove mild fact-redundancy (4 Qs probe the same training-obligation fact); re-run once for a cleaner table if time allows.

- [~] **Corpus-2 test-battery PARITY (replicate all corpus-1 tests on gpt-5.1)** — Professor "same tests for corpus 2" directive; ultimate goal = both corpora on gpt-5.1
  - [x] ~~**#2 Ablation (14 configs × 100Q)**~~ ✅ **DONE 2026-07-18** — `experiment_manager.py` made corpus-aware (`--corpus`/`--test`/`--out`; corpus 1 unchanged by default); ran `--all --corpus corpus2` on v2 set, gpt-5.1, 0 errors. `results/ablation_results_corpus2.json` + `comparison_table_corpus2.csv`. Four structure-dependence reversals (PageIndex depth flat / Normal bm25>dense / full-context wins / Graph chunk-direct load-bearing). See [[2026-07-21_corpus2-ablation-gpt51]].
  - [x] ~~**#3 Significance tests**~~ ✅ **DONE 2026-07-18** — `_significance_tests.py --corpus corpus2` (made corpus-aware; corpus 1 unchanged) → `results/significance_tests_corpus2.json`. Confirms the reversals: no paradigm sig. beats another; bm25>dense sig (p=0.007); full-context sig. beats Normal/Graph (p<0.001); chunk-direct the one sig. Graph pillar; PageIndex depth n.s.
  - [x] ~~**#5 Cost/latency analysis + Pareto plots**~~ ✅ **DONE 2026-07-18** — `_cost_analysis_corpus2.py` (new script, gpt-5.1 rates $0.00125/$0.01) → `results/cost_*_corpus2.png` + `cost_analysis_numbers_corpus2.json`. Router (oracle) 68 at −43% cost/−35% latency vs always-PageIndex (+8pp vs corpus-1's +4pp). Both documented in [[2026-07-21_corpus2-ablation-gpt51]].
  - [x] ~~**#9 Continuous faithfulness score**~~ SKIPPED — corpus 1 never had a real continuous-score analysis (only synthetic functional-test), so no parity target.
  - [x] ~~**Human annotation** for corpus 2~~ ✅ **DONE 2026-07-22** — 6 scripts made corpus-aware; 300 correctness + 119 stratified citations graded blind. **Correctness 93.7% · citation 85.8% pop-adjusted** (vs corpus 1's 94.3%/88.9%) → **closes the model-retirement gap**; RED 100% (22/22). See [[2026-07-22_corpus2-human-annotation-gpt51]].
  - ✅ **CORPUS-2 PARITY COMPLETE** — eval, ablation, significance, cost/latency, per-type, Hit@5, G/Y/R, abstention, human validation.
  - [x] ~~**THEN: re-run corpus 1 on gpt-5.1 (3-mode)**~~ ✅ **DONE 2026-07-23** — corpus-1 v2 on gpt-5.1, model-controlled (orig index, k=5). Normal 77→79, Graph 78→77, PageIndex 91→84 (barely moves). Same-model cross-corpus: PageIndex tops corpus 1, Normal tops corpus 2 → structure-dependence survives the model confound. See [[2026-07-23_corpus1-gpt51-model-controlled-eval]]. **Full 14-config corpus-1 ablation on gpt-5.1 = NOT done** (deferred; gpt-5.4 ablation kept as historical).
  - [ ] **2nd annotator for Cohen's Kappa** — outstanding on BOTH corpora (tooling ready via `--annotator`; ~50–100 overlapping items suffice).

- [x] ~~**🔴 RETRIEVAL PRECISION FIX (corpus 2)**~~ ✅ **DONE 2026-07-23 — was a CHUNKER INGESTION BUG, not retrieval tuning**
  - Root cause: `chunker.py` read only LlamaParse `item.value`, silently dropping `md`-only list/table items (12% corpus-2 / 16% corpus-1 of items; bulleted obligations). Fixed with `item_text()`/`strip_markdown()` md-fallback. Coverage 76%→97%. Re-ingested corpus 2 into NEW stores (`nestle_corpus2_fixed`, Neo4j `corpus2fixed`); published untouched.
  - top_k sweep → **k=15** operating point. **Fair fixed/k=15 corpus-2: Normal 55→72, PageIndex 60→66, Graph 54→58** (accuracy+faithfulness together, RED ≤0.7%). Ranking flips → Normal wins corpus 2. See [[2026-07-23_corpus2-ingestion-bug-and-retrieval-fix]] + [[2026-07-23_two-ingestion-and-pageindex-bugs]].
  - [ ] **OPTIONAL follow-ups** (deferred, decide at write-up): (a) re-ingest corpus 1 on the fixed chunker + eval at k=15 for a perfectly identical-config cross-corpus table (corpus-1 coverage already 100%, so low expected change); (b) multi-hop synthesis ceiling — try query-decomposition/Self-Ask/IRCoT (deep-research "compositionality gap"; no fine-tuning, +up to 15pp multi-hop, citation-preserving); (c) test `reasoning_effort` on/off for the synthesis types.

- [ ] **⚠️ MODEL-SWITCH follow-ups (gpt-5.4 retired → gpt-5.1, 2026-07-14)** — see [[project-azure-model-switch-20260714]]
  - [ ] **Cost constants** — 4 files hardcode gpt-5.4 rates ($0.005/$0.015 per 1K; true gpt-5.1 = $0.00125/$0.01): `api/routes/query.py:64-65`, `src/evaluation/experiment_manager.py:59-60`, `_run_routing_eval.py:29`, `_cost_analysis.py:56-57`. Fixing + re-deriving `_cost_analysis.py` costs $0 (uses stored token counts) but may shift Rec 6 "router −29%" numbers. DECISION PENDING.
  - [ ] **Reasoning on/off** — gpt-5.1 runs with reasoning effectively OFF by default (reasoning_tokens=0). `reasoning_effort` is supported. Optional A/B before committing. DECISION PENDING.
  - [ ] **Limitations prose** — document the gpt-5.4 retirement (numbers unreproducible) + PageIndex cost under-reporting (internal tree-walk LLM calls untracked).

- [ ] **🔴 RETRIEVAL PRECISION FIX (corpus 2) — the real performance lever** — see [[2026-07-22_errata-retrieval-metric-and-overabstention]]
  - **Root cause (verified 2026-07-22)**: the system retrieves the right *page* but often the wrong *chunk*, so the fact never reaches the model. Only **11/83** answerable refusals had the gold text in context; **72/83 were CORRECT refusals**. Abstention is a *symptom*, not the cause.
  - **DO NOT "fix" this by softening the abstention prompt** — that converts correct refusals into hallucinations and destroys the Contribution-2 faithfulness results. Fix retrieval; accuracy and faithfulness then improve together.
  - [ ] **Diagnostic**: anchor-recall@k — does the gold text appear in retrieved chunks at k=5/10/15/20? (retrieval-only, deterministic, cheap)
  - [ ] Test hypotheses: (a) depth (`top_k`/`candidate_k` too small), (b) chunk granularity (corpus 2 ~3.3 chunks/page vs corpus 1 ~6), (c) ranking (gold chunk retrieved but below cut), (d) embedding/BM25 quality on short flat docs
  - [ ] Apply the winning fix, re-run the corpus-2 3-mode eval, report before/after
  - [ ] **Add an evidence-level recall metric** alongside page-level Hit@k, project-wide (see below)

- [ ] **Metric correction (project-wide)** — every `Hit@k` figure in the thesis is **page-level** (±1 page) and overstates usable-evidence recall, including Phase C's headline "Graph Hit@5 71→92%". Report it explicitly as page-level retrieval and add **anchor-in-context (evidence-level) recall**. Re-examine the "retrieval near-ceiling, residual gap is synthesis" conclusion — some of that gap may be evidence never reaching the generator.

- [ ] **ENABLE_RAGAS switch** — add `ENABLE_RAGAS=true/false` to `.env`, read in `api/routes/query.py` to skip RAGAS evaluation when off. Reduces latency from ~100s to ~40s for Normal RAG.

- [x] ~~**Fix output structure**~~ — Done 2026-04-14
  - Markdown rendering (italic, headings, bullets) — Done
  - Clickable `[Source N]` citations with scroll-to-source — Done

- [x] ~~**Build test dataset** — 100+ categorized questions~~ ✅ **DONE 2026-06-01** — 100 verified questions in `data/test_set/test_questions.json` (30 factual / 30 relational / 20 multi-hop / 10 unanswerable / 10 ambiguous; every answerable anchor verified in-source, every unanswerable verified absent). First correctness eval run: PageIndex 86 / Normal 74 / Graph 48 out of 100. See [[2026-06-01_full_100q_evaluation_report]].
  - **Remaining**: human spot-check ~15 graded answers; paired McNemar's significance tests; the "categories-as-hypotheses" framing is now empirically validated (and the 'Graph wins relational' hypothesis falsified).

- [~] **Human annotations** (Prof Rec 2) — ⏳ **BOTH JUDGES VALIDATED 2026-07-06**; only 2nd annotator (Kappa) left
  - 5-stage blind pipeline built (`_build_human_annotation_sample.py` → `_verify_citations_independently.py` → `_build_review_queues.py` → `_annotate.py` → `_compute_annotation_agreement.py`)
  - **Correctness: 300/300 → 94.3% agreement** (F1 CORRECT 0.972 / INCORRECT 0.954 / PARTIAL 0.429)
  - **Citation G/Y/R: 135 stratified (`_build_citation_subset.py`) → 88.9% population-adjusted** (GREEN 97.9% / RED 83.9% / YELLOW 26.3%). Both judges weak on the PARTIAL/YELLOW boundary — humans collapse the middle into decisive calls.
  - Report: `results/human_annotation_agreement.json`
  - **Remaining**: recruit a 2nd annotator for Cohen's Kappa (~50-100 overlapping items; tooling ready via `--annotator`). See [[2026-07-06_human-annotation-judge-validation]]

- [ ] **Cross-doc conflict detection** (Decision B from [upgrade.md §6](upgrade.md)) — ~3 hrs
  - Extra LLM call after generation: when sources span ≥2 docs, detect contradictions and surface in answer
  - The thesis differentiator — no published RAG comparison surfaces conflicts explicitly
  - Q4 of the diagnostic suite is the test that proves it works

- [ ] **Doc catalog** (Change #1 from [upgrade.md §2](upgrade.md)) — needed once at 5+ docs
  - YAML/SQLite registry of all docs with summaries + topic tags
  - Used by Normal RAG stage-1 routing and improves PageIndex doc selection
  - First-summary heuristic currently in pipeline is OK at 2 docs, breaks down at 5+

---

## Medium Priority (evaluation & thesis)

- [x] ~~**Run ablation experiments**~~ ✅ **DONE 2026-07-06** (Prof Rec 3) — all 15 configs run to full n=100 via `experiment_manager.py --all`. Results in `results/ablation_results.json` + `comparison_table.csv`. Only `normal_semantic_chunk` BLOCKED (needs re-ingested Qdrant collection). Hybrid + agentic configs deferred. Authoritative accuracy: pageindex 91 / medium 88 / shallow 83 / normal_dense 73 / graph_rag 69 / full_context 56 / graph_entity_only 27 / normal_bm25_only 12. See [[2026-07-06_full-ablation-run-and-significance-tests]]
  - **+ Statistical significance ✅ DONE 2026-07-06** (Prof Rec 5) — paired McNemar/Wilcoxon + 10k bootstrap CIs (`_significance_tests.py`). PageIndex sig > Normal/Graph; Normal vs Graph n.s.; only BM25→dense sig in Normal ladder; chunk-direct the one sig Graph pillar; full-context sig worse than all three.

- [~] **Collect evaluation metrics per experiment** — ⏳ mostly done
  - Green/Yellow/Red rates ✅ (in ablation_results.json per config)
  - Latency, token count, API cost ✅ (in comparison_table.csv)
  - Hit Rate @k, MRR ✅ (deterministic retrieval@k per config)
  - RAGAS faithfulness/relevancy — not wired into the ablation runner (UI-only metric)

- [ ] **Continuous faithfulness score** — `src/validation/continuous_scorer.py` — 0-1 score alongside G/Y/R, show correlation between the two

- [ ] **PageIndex latency polish — DEFERRED to project wrap-up phase (user decision 2026-05-20)**
  - Context: PageIndex's 4 multi-doc problems were classified on 2026-05-18 ([finding](mdfiles/03-findings/2026-05-18_pageindex-four-problems-classified.md), [Round 1 research](mdfiles/05-research/PageIndex-At-Scale-Research-2026-05-18.md), [Round 2 research](mdfiles/05-research/PageIndex-Router-Split-Research-2026-05-20.md)). **P1 (doc-selection routing) is FIXED & verified.** P2/P3/P4 are refinements/polish — system answers correctly today, only the 99s Q2-style outlier is bothersome. **User decision (2026-05-20): keep deferred, revisit at end-of-project / wrap-up phase as part of "making things better".**
  - **HIGHEST-LEVERAGE option (per 2026-05-20 Round 2 research) — Pipeline split: small router + big answerer (~6 hrs).** Tree-walk node-selection on a fast non-reasoning model (`gpt-5-mini`, `gpt-4.1-mini`, Claude Haiku 3.5, Gemini Flash-Lite, or Qwen2.5-7B); strong reasoning model only for final answer synthesis. Practitioner-tested: Crespo measured "Haiku ≈ Sonnet at retrieval, 3.5× cheaper"; HiFi-RAG NeurIPS 2025 Competition winner uses exactly this pattern (Gemini Flash → Pro). Stays vectorless. **Implementation gate**: requires a second model deployment on the Azure OpenAI resource (e.g. deploy `gpt-5-mini` alongside `gpt-5.4`) OR adding Anthropic/Google as a second provider. Expected outcome on Q2 99s → ~5–10 s.
  - **CAVEAT — the 51-tool cliff (Allen Chan 2025)**: LangChain ReAct selection accuracy collapses 43 % → 2 % from 4 → 51 candidates. Our Faculty Handbook tree is **185 top-level nodes** — well past the cliff. Combine the pipeline split with **2-stage hierarchical selection** (chapter → section) to stay under the cliff. The 2-stage pattern is community-silent for PageIndex specifically → publishable thesis side-contribution.
  - **P4 — tree-granularity ablation** (~1 day): `max_page_num_each_node` ∈ {5,10,25,50} × node count × latency × answer-F1. Publishable mini-contribution; *also* attacks the over-flat 185-node FH tree at the source. No published ablation exists.
  - **P3 — map-reduce cross-doc synthesis** (~6 hrs): per-doc partial answer + reducer LLM, modelled on Microsoft GraphRAG global search; keep naive concat as the baseline for the delta. Stays vectorless. Trigger: if Q3/Q4-style cross-doc synthesis answers are judged too weak during evaluation.
  - **P2 — paradigm-cost latency write-up** (~30 min, thesis prose only, no code): honest framing — "vectorless reasoning retrieval pays a 10–50× latency tax over vector RAG" (cite Tao An 2025; VectifyAI "tree search prioritizes accuracy over speed"; Round 2 cross-provider variance evidence). Do this when drafting the Evaluation/Limitations chapter.
  - Full rationale + observable-difference analysis: [upgrade.md §13](upgrade.md) 2026-05-18 + 2026-05-20 entries.

---

## Low Priority / Nice to Have

- [ ] **Notion MCP setup** — connect Notion integration so CLAUDE.md updates can sync to Notion
  - Set up via `claude mcp add notion` or create `.mcp.json` with Notion token
  - Target page: "Concepts & Explanation" page in thesis Notion workspace

- [ ] **Trace log viewer in UI** — `TraceLogViewer.tsx` component to show step-by-step log per query in the frontend
  - **2026-05-26 — implemented end-to-end then immediately deferred** at user request. Built `GET /trace/{query_id}` + in-memory `_trace_store` + `GraphRAGResult.trace` field + React `TraceViewer.tsx` + sidebar toggle, then reverted via inverse of every edit. The underlying disk-write tracing ([`src/graph_rag/trace_logger.py`](src/graph_rag/trace_logger.py) under `GRAPH_RAG_TRACE=1`) is unchanged. See [[2026-05-26_defer-frontend-trace-viewer]] for full rationale + revisit criteria. Restorable from git history (~30 min of work) if revisited.

- [ ] **Ablation dashboard** — `AblationDashboard.tsx` to visualize experiment results side by side

---

## Bonus (after core system is complete)

- [ ] **Agentic routing** — `src/agentic/` — agent automatically picks best retrieval mode based on query type
- [ ] **Self-correction** — if Citation Validator returns RED, re-retrieve and regenerate
