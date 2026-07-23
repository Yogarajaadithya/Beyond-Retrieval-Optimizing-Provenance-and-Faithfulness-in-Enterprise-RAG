# File Index — one line per note (quick-reference lookup)

> Companion to [[_MOC]] (which is the folder-map + evolution timeline). This file is a **flat lookup table**: every note → one-line summary, so any assistant can find the right source without opening files. Regenerate by extracting each file's `description:` frontmatter or first content line.
> **Chapter → folder map:** Methodology → 01-concepts + 02-decisions · Implementation → 04-implementation · Evaluation/Findings → 03-findings · Related Work → 05-research + 06-citations · Limitations → notes tagged `#limitation` · Timeline → 07-log.

## 01-concepts — atomic knowledge units
- **Body-Text-Rule-Limitation** — Graph RAG can't lift conditional "if X then Y" body-text rules into triples; the genuine paradigm-level limitation (Niklaus/Chung/Horner-backed). `#limitation`
- **Chunk-Enrichment** — Graph RAG technique: augment retrieved entities with full source-paragraph text from the chunk store.
- **Citation-Faithfulness-Grading** — the three-class (Green/Yellow/Red) citation classifier — Contribution 2. Core concept.
- **Cross-Doc-Conflict-Detection** — deferred mechanism to surface contradictions across docs (the 8th archetype); not built.
- **Cross-Encoder-Reranking** — two-stage rerank in Normal RAG (ms-marco-MiniLM); Reimers-2019 grounding.
- **Graph-RAG-Keyword-Brittleness** — named failure: substring Cypher returns dominant-doc entities; fixed by Pillar 1 BM25.
- **Graph-RAG-Paradigm** — the Graph RAG mode overview: extraction→Neo4j→traverse; strengths/weaknesses + journey.
- **Graph-RAG-Phase-A-Multi-Channel-Retrieval** — the 3 fused vectorless channels (entity BM25+PPR, chunk-direct BM25, chunk-in-PPR); 48→63.
- **Graph-RAG-Pillar-1-Lucene-BM25** — Neo4j Lucene full-text + BM25 replaces CONTAINS; closes keyword brittleness (F1+F2).
- **Graph-RAG-Pillar-4-PPR** — Personalized PageRank seeded on BM25 top-K, RRF-fused; closes relational-but-keyword-missing.
- **Graph-RAG-Pillar-5-Chunk-Direct** — regex-tag chunks (has_deadline/has_modal) + question-class chunk-direct channel; closes F3-tagged.
- **Graph-RAG-Pillar-9-Observability** — per-query JSON trace logger (GRAPH_RAG_TRACE=1); the professor's logging requirement.
- **Graph-RAG-Schema-Evolution** — the linear narrative: entity-property → provenance-collapse → lexical-graph rework (thesis-mdv2).
- **Hierarchical-Chunking** — structure-respecting chunking strategy for Normal RAG (live default).
- **Hybrid-Graph-Vector-Retrieval** — the production graph+vector pattern the thesis DELIBERATELY excludes (vectorless invariant).
- **Lexical-Graph-Schema** — the canonical entity-layer/lexical-layer separation adopted as "Option B" (thesis-mdv2 schema).
- **LlamaParse-As-Provenance-Source** — LlamaParse JSON is the single source of truth for page provenance in Normal+Graph.
- **Multi-Doc-Entity-Disambiguation** — the same-named-entity-across-docs problem (collapse + alias resolution).
- **Multi-Tree-Routing** — the author's extension of PageIndex from single-doc to multi-doc (LLM picks 1-2 trees).
- **PageIndex-Paradigm** — the PageIndex mode overview: vectorless tree-reasoning; strengths/weaknesses + journey.
- **Per-Doc-Diversification** — MMR-variant final step in Normal RAG preventing one doc dominating top-K.
- **Provenance-Collapse** — entity-name-as-key drops per-doc provenance at multi-doc scale; the fixable engineering bug. `#limitation`
- **Query-Archetype-Taxonomy** — categories-as-hypotheses (which paradigm should win which type); the professor's reframing.
- **Reciprocal-Rank-Fusion** — RRF (k=60) score-fusion used in Normal (dense+BM25) AND Graph (BM25+PPR); Cormack-2009.
- **Test-Dataset-Pilot** — the 14-Q hand-authored pilot that validated the schema before the 100-Q scale-up.
- **Vector-RAG-Paradigm** — the Normal RAG mode overview: chunk→embed→dense+BM25+RRF+rerank.

## 02-decisions — ADRs (dated)
- **2026-04-14_skip-deberta-nli-validator** — NLI validator skipped as redundant to G/Y/R + RAGAS (stub only).
- **2026-04-14_three-class-faithfulness-grading** — adopt Green/Yellow/Red (Contribution 2).
- **2026-04-14_use-llamaparse-for-provenance** — LlamaParse JSON as provenance backbone.
- **2026-05-11_bump-token-caps-for-quality** — raised token caps for answer quality.
- **2026-05-11_diagnostic-suite-fixes** — the 4-query diagnostic suite fixes.
- **2026-05-11_doc-aware-extraction-prompt** — doc-context prefix in entity extraction.
- **2026-05-11_professor-corrections-corpus-and-archetypes** — the direction-changing feedback: 5-10 docs + archetypes-as-hypotheses.
- **2026-05-11_skip-graph-rag-schema-rework** — SUPERSEDED (originally skip rework; reversed 05-13).
- **2026-05-11_thesis-multidoc-database** — create thesis-multidoc DB.
- **2026-05-13_documentation-folder-structure** — the mdfiles/ vault structure decision.
- **2026-05-13_lexical-graph-rework-option-b** — the reversal: adopt canonical lexical-graph schema → thesis-mdv2.
- **2026-05-18_pageindex-doc-description-routing** — PageIndex multi-doc router (description + TOC-titles).
- **2026-05-20_test-dataset-pilot-design-adr** — the pilot test-set design.
- **2026-05-25_defer-pillar-7-hybrid-retriever** — defer Normal+Graph fusion (protects vectorless invariant). `#future-work`
- **2026-05-26_defer-frontend-trace-viewer** — built then reverted the UI trace viewer; disk tracing stays.
- **2026-05-26_pin-recharts-v2** — recharts pinned to v2 (Vite 8 + es-toolkit bug).
- **2026-06-02_phase-b-enriched-ingestion-design** — Phase B ADR: additive Claim/Compliance nodes in new DB thesis-mdv3. `#future-work`

## 03-findings — empirical results (citable)
- **2026-05-11_graph-rag-doc-1-reingested** — Doc 1 re-ingested to Graph.
- **2026-05-11_six-paradigm-failure-modes** — the original 6 multi-doc paradigm failure modes.
- **2026-05-13_2-3-vote-query-failure-trace** — the canonical provenance-collapse failure trace.
- **2026-05-13_doc-3-ingested-across-all-3-modes** — Doc 3 ingested to all modes.
- **2026-05-14_option-b-lexical-graph-rework-success** — lexical-graph rework verified (2/3-vote query now succeeds).
- **2026-05-14_three-paradigm-2-3-vote-comparison** — 3-mode comparison on the 2/3-vote query.
- **2026-05-18_pageindex-four-problems-classified** — PageIndex's 4 multi-doc problems (P1 routing bug; P2-4 refinements).
- **2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed** — pilot surfaces keyword-brittleness as a bug, not paradigm limit.
- **2026-05-25_pillar-1-bm25-implemented-verified** — the day Pillars 1/1.5/4/5/9 landed (four-pillar Graph stack).
- **2026-05-26_cross-encoder-meta-tensor-fix** — reranker HTTP 500 meta-tensor fix (torch 2.11/transformers 5.x).
- **2026-05-26_cross_paradigm_faithfulness_evaluation** — first per-paradigm G/Y/R + continuous score (r=0.91-0.97).
- **2026-05-26_cross_paradigm_pilot_first_comparison** — first 3-mode pilot; Graph perfect abstention; 51-tool cliff first measured.
- **2026-05-26_diagnostic_60q_failure_mode_report** — 60-Q stress test + failure taxonomy.
- **2026-05-26_graph_overclaim_mitigation_experiment** — Treatment A/B for Graph's 18.9% RED (drop Related line → adopted).
- **2026-05-26_sse-streaming-endpoint-added** — POST /query/stream SSE endpoint.
- **2026-06-01_full_100q_evaluation_report** — first 100-Q correctness eval: PageIndex 86 / Normal 74 / Graph 48.
- **2026-06-02_fair-cross-paradigm-50q-comparison** — first FAIR (identical-prompt) 50-Q; Graph reaches parity after Phase A+C.
- **2026-06-02_phaseA-multichannel-retrieval-graphrag** — Phase A multi-channel retrieval 48→63.
- **2026-06-02_phaseC-abstention-and-retrieval-metrics** — Phase C abstention hardening 63→68 + deterministic Hit@5 71→92%.
- **2026-06-03_codebase-cleanup-quality-review** — 9-agent quality review + RAGAS judge→gpt-4.1.
- **2026-06-03_routing-benchmark-v2-per-type-matrix** — the v2 100-Q + per-type matrix: PageIndex 91/Graph 78/Normal 77; "retrieval≠synthesis".
- **2026-06-17_cost-analysis-pageindex-justified** — cost/latency: router 95/100 Pareto-optimal; PageIndex justified only for synthesis.
- **2026-06-17_v1-per-type-breakdown** — v1 9-category breakdown; Phase A+C gains zero on synthesis types.
- **2026-07-06_corpus2-nestle-ingestion** — corpus 2 (Nestlé, 11 docs) ingested into all 3 modes (Rec 1).
- **2026-07-06_full-ablation-run-and-significance-tests** — Rec 3+5: all 15 configs n=100 + McNemar/Wilcoxon/bootstrap.
- **2026-07-06_human-annotation-judge-validation** — Rec 2: correctness judge 94.3%, citation 88.9% pop-adjusted.
- **2026-07-07_corpus2-generalization-eval** — corpus-2 3-mode eval (gpt-5.4); ranking does NOT generalize; PageIndex degenerate-tree diagnosis.
- **2026-07-08_corpus-switch-bm25-and-graph-metadata-fix** — corpus toggle + BM25 per-corpus fix (Normal 77→84) + Graph metadata-boost (65→71).
- **2026-07-18_corpus2-v2-stress-eval-gpt51** — ⚠️ PARTIALLY RETRACTED: fresh 100-Q corpus-2 on gpt-5.1 (PageIndex 60/Normal 55/Graph 54 — valid); the over-abstention explanation is withdrawn (see errata). Structure-dependence reproduces (PageIndex cross-doc 1/11).
- **2026-07-22_errata-retrieval-metric-and-overabstention** — **ERRATUM + methodological finding**: page-level Hit@k ≠ evidence availability. Only 11/83 refusals had the gold text in context (72/83 were correct refusals) → bottleneck is retrieval precision, not abstention. Scope: every Hit@k figure in the thesis is page-level and overstates usable-evidence recall.
- **2026-07-21_corpus2-ablation-gpt51** — 14-config ablation on corpus 2 (gpt-5.1, 0 errors): four structure-dependence reversals — PageIndex depth flat, Normal bm25>dense (inverts C1), full-context wins, Graph chunk-direct load-bearing on both. Also holds the corpus-2 significance + cost/latency sections.
- **2026-07-22_corpus2-human-annotation-gpt51** — Rec 2 for corpus 2: gpt-5.1 judge human-validated at **93.7% correctness / 85.8% citation (pop-adjusted)**, ~= corpus 1's 94.3%/88.9% → closes the model-retirement gap. RED 100% (22/22). PARTIAL/YELLOW still the weak middle (two-corpus pattern).
- **2026-07-23_corpus2-ingestion-bug-and-retrieval-fix** — ROOT CAUSE of corpus-2's low scores: chunker read only `item.value`, dropped `md`-only list/table content (12-16% of items). Fixed → coverage 76%→97%; new stores; k=15. Fair table: Normal 55→72 / PageIndex 60→66 / Graph 54→58; **ranking flips, Normal wins corpus 2**. Multi-hop ceiling = genuine synthesis limit.
- **2026-07-23_corpus1-gpt51-model-controlled-eval** — corpus-1 v2 on gpt-5.1, only model changed: 77→79 / 78→77 / 91→84 (barely moves). Same-model cross-corpus: PageIndex tops corpus 1, Normal tops corpus 2 → **structure-dependence survives the model confound** (strongest thesis result).
- **2026-07-23_two-ingestion-and-pageindex-bugs** — the two code bugs: chunker md-drop (both corpora's indexes; PageIndex unaffected) + PageIndexPipeline docs_root default (data/documents→data/document1).

## 04-implementation — code-anchored (write Implementation chapter from these + the code)
- **Normal-RAG-Pipeline** — the 6-stage Normal pipeline (embed→dense→BM25→RRF→rerank→diversify).
- **Graph-RAG-Pipeline** — Graph mode wiring (extraction→Neo4j→multi-channel retrieve→generate). NOTE: doc lags code (pre-Phase-A).
- **PageIndex-Pipeline** — PageIndex wiring (tree select→tree walk→page fetch→generate).
- **Vector-Store-Qdrant** — Qdrant ops (NOTE: says ~702 pts/3 docs — stale; now 877 corpus1 / 376 corpus2).
- **Graph-Store-Neo4j** — Neo4j ops (NOTE: says thesis-multidoc/3 docs — stale; now thesis-mdv2 12 docs / corpus2 11 docs).
- **Entity-Extractor** — GPT entity/relationship extraction from LlamaParse JSON.
- **Tree-Builder** — offline PageIndex tree construction (cached JSON).
- **Citation-Validator-G-Y-R** — the G/Y/R judge implementation (background task).
- **Diagnostic-Suite** — the 4-query diagnostic harness (superseded by the 100-Q sets).
> ⚠️ 04-implementation notes lag the current code (esp. Graph RAG, store sizes). For Implementation chapter, WRITE FROM THE CODE — the store counts and Graph retrieval details here are pre-2026-06 snapshots.

## 05-research — deep-research summaries (Related Work + design grounding)
- **Graph-RAG-At-Scale-Research-2026-05-13** — is our Graph RAG naive? Verdict: half engineering-bug (provenance) + half paradigm-limit (rules). Introduced 7 citations.
- **Body-Text-Rule-Extraction-Research-2026-05-13** — is the body-text rule limit solved? No — "graveyard of partial solutions"; accept + cite.
- **PageIndex-At-Scale-Research-2026-05-18** — PageIndex's 4 problems; only cross-doc is paradigm-inherent; one-tree-per-doc+router is SOTA-vectorless.
- **PageIndex-Router-Split-Research-2026-05-20** — small-router/big-answerer split fixes latency variance; 51-tool cliff; deferred.
- **Graph-RAG-Round-3-Research-2026-05-20** — Neo4j-focused fix grounding: BM25/IDF, PPR; F3 unsolved; no production Graph RAG is fully vectorless (→ our contribution).
- **2026-06-01_graphrag-attribute-fact-fixes** — the 48/100 prose-fact fix: it's an ingestion problem; Tier1 chunk-in-PPR (do now), Tier2 claim extraction (Phase B), Tier3 routing.

## 06-citations — one paper per file (BibTeX-ready). See warm-up related-work synthesis for the paper→decision map.
- Vector/hybrid: **Reimers-2019-Sentence-BERT** (rerank), **Cormack-2009-RRF** (fusion), **Anthropic-2024-Contextual-Retrieval** (hybrid), **Sarmah-2024-HybridRAG** (graph underperforms chunk retrieval).
- Graph RAG/KG: **Edge-2024-GraphRAG** (canonical), **Guo-2025-LightRAG** (closest framework), **Gutierrez-2024-HippoRAG** (PPR + mention/entity separation), **Hogan-2021-Knowledge-Graphs-Survey**, **Zhong-2024-KG-Construction-Survey** (provenance-collapse textbook statement).
- Reasoning retrieval: **VectifyAI-PageIndex** (the third paradigm).
- Legal/compliance/rule-extraction: **Niklaus-2018-OpenIE-Survey** (conditionals dropped — foundational), **BijldeVroe-2021-MONTEE** (modality), **Chung-2026-GraphCompliance** (SOTA, +4-7pp only), **Horner-2025-Legal-Formalization** (~74 F1 ceiling), **Guha-2023-LegalBench** (eval gap).
> Gap-list (referenced but not yet filed): Lewis-2020-RAG, Robertson-2009-BM25, Sarthi-2024-RAPTOR, Lee-2024-ReadAgent, Chen-2023-MemWalker (PageIndex peer-reviewed backbone); Zarrinkia-Reasoning-Bottleneck + RAGAS (eval backbone). Add these for a complete Related Work bib.

## 07-log — session diary (chronological)
- **2026-04-14_initial-system-build** · **2026-05-11_multi-doc-foundation** · **2026-05-13_failure-discovery-and-research** · **2026-05-14_documentation-folder-setup**

## 08-thesis-drafts — chapter WIP
- **05-Evaluation** — the ONLY drafted chapter (numbers final; prose to tighten). NOTE: §5.7 corpus-2 numbers predate the BM25/metadata fixes (shows 72/77/65; corrected gpt-5.4 = Normal 84/Graph 71/PageIndex 71) + needs the model-switch note.

## Last generated: 2026-07-18
