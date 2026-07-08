# Map of Content — Thesis Knowledge Base

This folder is the **curated, thesis-ready knowledge base** for the project:

> **Beyond Retrieval: Optimizing Provenance and Faithfulness in Enterprise RAG**
> Master's Thesis · Yogaraja Adithya Somasundar · Supervisor: Prof. Dr. Iftikhar Ahmed

The goal: every concept, decision, finding, and implementation detail that the thesis will need is captured here as atomic, linkable notes. Designed to be pushed to Obsidian later as a personal knowledge graph.

---

## How to navigate this vault

Start here for any task:

| If you're writing… | Go to… |
|---|---|
| The **Methodology** chapter | [[01-concepts]] + [[02-decisions]] |
| The **Implementation** chapter | [[04-implementation]] |
| The **Findings / Evaluation** chapter | [[03-findings]] |
| The **Related Work** chapter | [[05-research]] + [[06-citations]] |
| The **Limitations** chapter | concept notes tagged with `#limitation` |
| Trying to **debug something** | [[07-log]] for chronological context |
| **Citing a paper** | [[06-citations]] — one file per paper, BibTeX-ready |
| **Recalling a decision** | [[02-decisions]] — dated ADR-style records |

---

## Folder map

### `01-concepts/` — Atomic, reusable knowledge units

The heart of the vault. Every important *thing* in the thesis gets its own note here. These are the most-linked notes — everything else references them via `[[wikilinks]]`.

Examples: [[Vector-RAG-Paradigm]], [[Graph-RAG-Paradigm]], [[PageIndex-Paradigm]], [[Provenance-Collapse]], [[Body-Text-Rule-Limitation]], [[Graph-RAG-Keyword-Brittleness]], [[Test-Dataset-Pilot]], [[Query-Archetype-Taxonomy]], [[Citation-Faithfulness-Grading]], [[Graph-RAG-Pillar-1-Lucene-BM25]], [[Graph-RAG-Pillar-4-PPR]], [[Graph-RAG-Pillar-5-Chunk-Direct]], [[Graph-RAG-Pillar-9-Observability]].

**Write convention**: TitleCase-Hyphenated.md. Each note opens with a 1–2 sentence definition, then "How we use it" (linking to implementation), then "Why it matters" (linking to thesis claims).

### `02-decisions/` — Architectural decision records (ADR-style)

Every significant choice that shaped the project. Dated, chronological. Each captures: context, decision, alternatives considered, consequences, status.

Examples: [[2026-04-14_use-llamaparse-for-provenance]], [[2026-05-11_thesis-multidoc-database]], [[2026-05-13_lexical-graph-rework-option-b]], [[2026-05-18_pageindex-doc-description-routing]], [[2026-05-20_test-dataset-pilot-design-adr]], [[2026-05-25_defer-pillar-7-hybrid-retriever]], [[2026-05-26_defer-frontend-trace-viewer]], [[2026-05-26_pin-recharts-v2]].

**Write convention**: `YYYY-MM-DD_kebab-case.md`.

### `03-findings/` — Empirical results (citable in the thesis)

Concrete experimental observations. Each finding is dated and includes: what was tested, what was observed, what it means.

Examples: [[2026-05-11_six-paradigm-failure-modes]], [[2026-05-13_2-3-vote-query-failure-trace]], [[2026-05-13_doc-3-ingested-across-all-3-modes]], [[2026-05-14_three-paradigm-2-3-vote-comparison]], [[2026-05-14_option-b-lexical-graph-rework-success]], [[2026-05-18_pageindex-four-problems-classified]], [[2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed]], [[2026-05-25_pillar-1-bm25-implemented-verified]], [[2026-05-26_sse-streaming-endpoint-added]], [[2026-05-26_cross-encoder-meta-tensor-fix]], [[2026-06-17_v1-per-type-breakdown]], [[2026-06-17_cost-analysis-pageindex-justified]], [[2026-07-06_full-ablation-run-and-significance-tests]], [[2026-07-06_human-annotation-judge-validation]], [[2026-07-06_corpus2-nestle-ingestion]], [[2026-07-07_corpus2-generalization-eval]], [[2026-07-08_corpus-switch-bm25-and-graph-metadata-fix]].

**Headline result so far**: the corpus is at 12 docs across all 3 modes (2026-05-20); the [[Test-Dataset-Pilot|14-question pilot]] launched and immediately surfaced [[Graph-RAG-Keyword-Brittleness]] — a fixable retrieval bug previously misdiagnosed as a paradigm limitation. Awaiting [[Graph-RAG-Round-3-Research-2026-05-20]] to ground the fix on canonical production patterns.

**Write convention**: `YYYY-MM-DD_kebab-case.md`.

### `04-implementation/` — What was built, code-anchored

One note per major code component, anchored to the actual file paths. The Implementation chapter writes itself from these.

Examples: [[Normal-RAG-Pipeline]], [[Graph-RAG-Pipeline]], [[PageIndex-Pipeline]], [[Citation-Validator-G-Y-R]], [[Entity-Extractor]].

**Write convention**: TitleCase-Hyphenated.md, mirrors naming of the code module it describes.

### `05-research/` — External research summaries

Deep research transcripts + summary notes. Cross-references the raw transcripts in `docs/`.

Examples: [[Graph-RAG-At-Scale-Research-2026-05-13]], [[Body-Text-Rule-Extraction-Research-2026-05-13]], [[PageIndex-At-Scale-Research-2026-05-18]], [[PageIndex-Router-Split-Research-2026-05-20]], [[Graph-RAG-Round-3-Research-2026-05-20]] (pending).

### `06-citations/` — One paper per file, bibliography-ready

Each cited paper has its own note with: BibTeX entry, 1-paragraph summary, what the paper claims, what our thesis cites it for. Assembling the bibliography becomes mechanical.

Examples: [[Edge-2024-GraphRAG]], [[Chung-2026-GraphCompliance]], [[Horner-2025-Legal-Formalization]], [[Niklaus-2018-OpenIE-Survey]].

**Write convention**: `FirstAuthor-Year-ShortTitle.md`.

### `07-log/` — Session diary (chronological)

Process narrative — what happened when, in plain English. Least-linked of the folders, but valuable for reconstructing the work timeline if needed.

Examples: [[2026-05-11_multi-doc-foundation]], [[2026-05-13_failure-discovery]].

**Write convention**: `YYYY-MM-DD_kebab-case.md`.

### `08-thesis-drafts/` — Actual chapter WIP

Skeletons for now. Filled in by synthesizing the other folders.

Convention: `01-Introduction.md`, `02-Related-Work.md`, etc. — numbered for chapter order.

---

## Cross-linking conventions

- **Atomic notes link liberally**: `[[Provenance-Collapse]]`, `[[Edge-2024-GraphRAG]]`, etc.
- **Decisions and findings link to concepts**: each decision references the concepts it affects
- **Implementation notes link to concepts**: "This implements [[Per-Doc-Diversification]]"
- **Citations link from concepts**: "See [[Edge-2024-GraphRAG]] for the canonical Microsoft approach"
- **Findings cite citations**: "This finding aligns with [[Niklaus-2018-OpenIE-Survey]]"

In Obsidian, this produces a rich knowledge graph where everything connects through concepts and citations.

---

## Tags (for cross-cutting concerns)

Use these tags consistently:

| Tag | Use for |
|---|---|
| `#paradigm-limitation` | Concepts that document a fundamental limitation of a paradigm |
| `#engineering-bug` | Concepts/findings that are implementation-specific bugs |
| `#thesis-finding` | Findings that should appear in the thesis Evaluation/Findings chapter |
| `#decision` | Tags on concept notes that reference a decision |
| `#provenance` | Notes related to provenance tracking (a core thesis theme) |
| `#multi-doc` | Notes specific to the multi-doc upgrade |
| `#future-work` | Items deferred to thesis Future Work section |

---

## Source-of-truth relationship to other docs

This `mdfiles/` vault is the **curated synthesis** for thesis writing. Other docs serve different purposes:

| File / folder | Purpose | Relationship to mdfiles |
|---|---|---|
| `CLAUDE.md` | Project context for AI assistants — stable architectural picture | Source for [[Vector-RAG-Paradigm]], [[Graph-RAG-Paradigm]], etc. |
| `upgrade.md` | Granular execution log — every step recorded | Source for `07-log/` and many findings/decisions |
| `memory.md` | Quick-reference infrastructure notes | Source for concrete details (DB names, ports, etc.) |
| `to-do.md` | Open pending tasks | Source for `#future-work` items |
| `docs/data_flow.md` | Architecture diagram | Linked from `04-implementation/` notes |
| `docs/research_*.md` | Raw deep research transcripts | Summarized in `05-research/`, citations split into `06-citations/` |
| `guidelines_claude.md` | Coding behavior rules | Not in mdfiles — operational, not thesis content |

**These source files are kept intact** — the user maintains them manually. `mdfiles/` curates from them.

---

## Evolution Timeline (the change-history arc)

The thesis has one major architectural evolution story so far — the Graph RAG schema. Read [[Graph-RAG-Schema-Evolution]] for the full linear narrative. Compact arc:

| Phase | What | Note |
|---|---|---|
| 0 | Single-doc entity-property schema (`thesis123`) — worked, latent bug invisible | [[2026-04-14_use-llamaparse-for-provenance]] |
| 1 | Multi-doc, same schema (`thesis-multidoc`) — [[Provenance-Collapse]] becomes active | [[2026-05-11_professor-corrections-corpus-and-archetypes]] |
| 2 | The concrete failure: 2/3-vote query returns "I don't have enough information" | [[2026-05-13_2-3-vote-query-failure-trace]] |
| 3 | First decision: skip the rework, document as paradigm finding | [[2026-05-11_skip-graph-rag-schema-rework]] (superseded) |
| 4 | Deep research: failure is HALF engineering bug + HALF paradigm limitation | [[Graph-RAG-At-Scale-Research-2026-05-13]] |
| 5 | Reversal: adopt the canonical lexical-graph schema (Option B) | [[2026-05-13_lexical-graph-rework-option-b]] |
| 6 | Implemented + verified (`thesis-mdv2`) — Graph RAG now succeeds on the 2/3-vote query | [[2026-05-14_option-b-lexical-graph-rework-success]] |
| 7 | What seemed to remain: [[Body-Text-Rule-Limitation]] — the legitimate, citation-backed paradigm finding | [[Body-Text-Rule-Extraction-Research-2026-05-13]] |
| 8 | 12-doc corpus completed (2026-05-20). The [[Test-Dataset-Pilot|14-question pilot]] launches → live-tested → systematic Graph-RAG failures surface on shared-entity / cross-doc questions | [[2026-05-20_test-dataset-pilot-design-adr]] |
| 9 | Cypher diagnostic reclassifies the failures: F1/F2 are **retrieval-rank implementation bugs** under one-dominant-doc conditions (FH = 60 % of all entities), NOT paradigm limitations. Extraction + schema confirmed fine | [[2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed]] · [[Graph-RAG-Keyword-Brittleness]] |
| 10 | Round-3 Deep Research issued (Neo4j-focused, bug-grounded). Implementation deferred until research returns | [[Graph-RAG-Round-3-Research-2026-05-20]] (pending) |
| 11 | **2026-05-25 — Round-3 returned + Pillar 1 (Lucene BM25 on Entity.name + Chunk.text) implemented & verified ✅.** F1 + most of F2 resolved by a single Cypher change. All three previously-failing pilot questions (Q-3.2, Q-5.1, Q-5.2) now produce correct, fully-cited answers. Q-1.1 still abstains as predicted — that question tests F3 (Body-Text-Rule-Limitation, paradigm-level) | [[Graph-RAG-Round-3-Research-2026-05-20]] (filled) · [[2026-05-25_pillar-1-bm25-implemented-verified]] |
| 12 | **2026-05-25 (same session) — Pillar 2 (score-mass per-doc cap) attempted, REGRESSED at 12-doc scale, REVERTED ⚖️.** The 40 % cap forced too much cross-doc diversity at our small-corpus scale, pulling in off-topic Climate Action sources and regressing Q-5.1 back toward abstention. Code preserved for re-enable at 100+ doc scale. Matches the research's own caveat: "likely overkill at 12-doc scale once IDF is doing the heavy lifting." Scale-specific empirical finding worth recording | [[2026-05-25_pillar-1-bm25-implemented-verified]] (Pillar 2 section) |
| 13 | **2026-05-25 (same session, PM) — Pillar 1.5 (acronym-aware keyword extraction) ✅.** Detect uppercase 2–6 char tokens case-sensitively in the original-case query, strip plural-s, prepend to keyword list. Closes the `"ICOIs"` (plural) vs `"ICOI Committee"` (Lucene `StandardAnalyzer` indexes singular) tokenization mismatch. Pilot abstentions 9/14 → 5/14 (Q-2.1, Q-2.2, Q-4.1, Q-5.1 fixed) | [[2026-05-25_pillar-1-bm25-implemented-verified]] (Pillar 1.5 section) |
| 14 | **2026-05-25 (same session, PM) — Pillar 4 (Personalized PageRank) BLOCKED 🚫.** Probed Neo4j: `CALL gds.list() → ProcedureNotFound`. Graph Data Science library not installed in `thesis-mdv2`. Pillar 4 requires manual install via Neo4j Desktop → Plugins → GDS Library → Install → restart. Spec estimate ~3 hrs once unblocked | [[2026-05-25_pillar-1-bm25-implemented-verified]] (Pillar 4 blocker note) |
| 15 | **2026-05-25 (same session, PM) — Pillar 5.2 + 5.3 (chunk tagging + question-class boosting) ✅.** Tagged 63 chunks `has_deadline` and 203 `has_modal` via Python regex. Added `_classify_question(query)` + `search_chunks_by_keywords(... require_any_tag)` chunk-direct retrieval path. **Q-1.1 (the canonical F3 24-hour rule case) now answered correctly** — "must be reported within 24 hours" with exact citation to SPG 601.33 §D. F3 split into two grades: F3-tagged (fixed by Pillar 5) vs F3-untagged (remaining paradigm limitation) | [[2026-05-25_pillar-1-bm25-implemented-verified]] (Pillar 5 section) · [[Body-Text-Rule-Limitation]] |
| 16 | **2026-05-25 (same session, evening) — Pillar 4 (Personalized PageRank, GDS 2.27.0) implemented & verified ✅.** User installed Neo4j GDS plugin → blocker resolved. Added `_ensure_ppr_projection()` + `search_by_ppr(seed_names, …)` to graph_store (lazy projection of `:Entity`-`:RELATES_TO`, 6381 nodes / 6729 edges, UNDIRECTED). Added `_rrf_fuse(bm25, ppr, k=60)` and wired into `retrieve()`: PPR seeded on top-5 BM25 entities, RRF-fused. **Q-3.2 — the long-standing relational failure case — now answers correctly** ("ICOI Committee makes the determination and recommendation..."). Q-7.2 (predicted should_abstain) now correctly abstains. Correct abstentions 1→2, unexpected abstentions 3→2 | [[2026-05-25_pillar-1-bm25-implemented-verified]] (Pillar 4 IMPLEMENTED section) |
| 17 | **2026-05-25 (same session, evening) — Abstention heuristic refined; clean pilot reads ✅.** Replaced substring-match `detect_abstain()` with a 2-condition rule (opens-with-refusal OR no-`[Source N]`-citation). Effect on Pillar-4-active pilot: total abstentions 5/14 → **3/14**; correct abstentions **2/2 perfect**; unexpected abstentions **3 → 0**. True system performance: 11/14 answered, 2/2 unanswerable refused, 1 likely_fail correctly identified | [[2026-05-25_pillar-1-bm25-implemented-verified]] (Refined heuristic section) |
| 18 | **2026-05-25 (same session, evening) — Pillar 9 (Observability + Answer-stage validation) ✅.** Directly addresses the professor's "logging — what the model did, the steps" requirement. Added `GraphRetrievalResult.trace: dict` populated under env var `GRAPH_RAG_TRACE=1` (off by default, zero production overhead) capturing per-pillar intermediates: keywords, chunk_direct_tags/top, bm25_top, ppr_seeds+top, rrf_top, final_sources, per-phase timings_ms. New module `src/graph_rag/trace_logger.py` writes per-query JSON to `logs/graph_rag/` plus `validate_answer_citations()` reporting citations_count, unique_sources_cited, all_citations_valid, uncited_sources, citation_coverage. Verified end-to-end on Q-3.2 (citation_coverage=0.4, PPR=62ms of 71ms total) | [[2026-05-25_pillar-1-bm25-implemented-verified]] (Pillar 9 section) |
| 19 | **2026-05-25 (same session) — Pillar 7 (Hybrid Retriever, Normal + Graph fusion) DEFERRED 📌.** User confirmed Graph RAG must remain vectorless. Audit confirmed no merge happened across all of today's pillars — Lucene BM25, GDS PageRank, regex tagging, RRF are all sparse/structural. Pillar 7 is the only place a Normal+Graph fusion would live and explicitly breaks the vectorless invariant. Decision: defer to end-of-project; revisit only if pilot scale-up reveals a question class where neither paradigm wins alone. Spec preserved; primitives (`_rrf_fuse`) ready for reuse if un-deferred later | [[2026-05-25_defer-pillar-7-hybrid-retriever]] |
| 20 | **2026-05-26 — Autonomous batch: parallel pilot harnesses + continuous faithfulness scorer + 9 ablation YAML configs ✅.** Cross-paradigm Normal/PageIndex pilot harnesses ([`_full_pilot_test_normal.py`](../_full_pilot_test_normal.py), [`_full_pilot_test_pageindex.py`](../_full_pilot_test_pageindex.py)) mirror the Graph RAG pattern with identical JSON schema — once run, they unlock cross-paradigm comparison without scale-up. Continuous faithfulness scorer ([`src/validation/continuous_scorer.py`](../src/validation/continuous_scorer.py)) provides 0-1 score via independent LLM-as-judge with `correlate_with_discrete()` for measured G/Y/R correlation — directly answers the *"why 3 classes not continuous?"* examiner question. Nine ablation YAML configs in [`config/experiments/`](../config/experiments/) with consistent schema (4 Normal RAG variants + 2 chunking variants + Graph RAG four-pillar stack + PageIndex + full-context baseline); 3 deferred entries documented (hybrid Normal+Graph blocked by Pillar 7 deferral, hybrid Normal+PageIndex blocked by no hybrid infrastructure, agentic routing blocked by bonus phase) | upgrade.md §13 2026-05-26 entry |
| 21 | **2026-05-26 — First cross-paradigm pilot comparison ran end-to-end ✅.** All 14 questions × 3 paradigms (Normal, Graph, PageIndex) with identical generator + abstention detector. Three thesis-grade findings: (a) **Graph RAG perfect 2/2 abstention on unanswerable** (Pillar 4 PPR's mass-zero walk = built-in "no evidence" signal Normal & PageIndex lack); (b) **Paradigm-strength asymmetry on Q-6.1** — PageIndex tree-walk navigated to the SPG 601.07 prohibited-uses leaf that *both* keyword retrievers missed (Normal Dense+BM25+RRF+Reranker and Graph BM25+PPR+chunk-direct both correctly abstained; PageIndex correctly answered with cited verbatim policy text); (c) **51-tool cliff empirically confirmed** — Q-3.1 PageIndex latency 107.4 s on the 185-node FH tree (vs avg 18 s) — first measured instance of Allen Chan 2025 collapse on real heterogeneous corpus. Unified comparison JSON saved to `results/`. Per-archetype answer rate: Normal 11/14, Graph 11/14, PageIndex 13/14 | [[2026-05-26_cross_paradigm_pilot_first_comparison]] |
| 22 | **2026-05-26 — Cross-paradigm citation-faithfulness evaluation ✅.** Full G/Y/R discrete grade + 0-1 continuous score run on all 42 (paradigm × question) answers using two independent LLM judges. **Headline rates**: PageIndex green 82.2 % / red 4.4 % · Normal green 75.5 % / red 4.1 % · **Graph red 18.9 %** (clustered on relational + cross_doc_disambiguation — entity-mediated retrieval invites cross-source over-claiming via `:RELATES_TO` graph context). **Continuous vs discrete correlation r = 0.91–0.97 across all paradigms** — empirically answers *"why three classes not continuous?"* Two predictions from [[Query-Archetype-Taxonomy]] falsified by green-rate data: Graph was predicted to win `relational` + `cross_doc_disambiguation`; PageIndex won both. The canonical Graph RAG over-claim pattern (Q-3.2 *"ICOI Committee recommends to the President"* asserted against 3 sources where no source actually says that) is the paradigm-shape failure mode worth documenting | [[2026-05-26_cross_paradigm_faithfulness_evaluation]] |
| 23 | **2026-05-26 — Graph RAG over-claim mitigation experiment ✅.** Two-arm experiment isolating the Q-3.2 failure. **Treatment A** (prompt-side discipline — add rule that Related line is not citable): red rate 18.9 % → **11.7 %** (−7.2pp); but answer count drops 11 → 10 and total claims drop 106 → 60 (LLM cites more conservatively). **Treatment B** (context-side surgery — drop Related line entirely): red rate 18.9 % → **12.8 %** (−6.1pp), answer count unchanged, total claims 106 → 86, **relational RED drops 6/25 → 0/21** ✅, **Q-3.2 RED claims drop 6 → 0** ✅. Recommendation: adopt Treatment B as production. 3 new RED appeared on multi_hop_synthesis (0/18 → 3/14) — small, worth follow-up. Production code change deferred pending user approval | [[2026-05-26_graph_overclaim_mitigation_experiment]] |
| 24 | **2026-05-26 — Treatment B committed to production ✅.** User authorised. [`_build_context()`](../src/graph_rag/graph_retriever.py) now defaults `include_related=False`; old behaviour preserved via parameter for future ablation. Live verification on Q-3.2 through `GraphRAGPipeline.query()`: "recommends to the President" gone, LLM now produces an *honestly-partial* answer naming what it can ground AND explicitly identifying the gap. Downstream `pipeline.sources[*]['relationships']` data preserved for UI consumers — only the LLM prompt context excludes them. Trivially reversible (one parameter flip) | [[2026-05-26_graph_overclaim_mitigation_experiment]] §"Production commit" |
| 25 | **2026-06-01 — 100-question verified test set built + first correctness evaluation ✅.** Mined 225 grounded facts (11-reader workflow) → authored questions (6-agent workflow) → verified every answerable anchor in-doc + every unanswerable absent (8 rejected). Final 100 Q: 30 factual / 30 relational / 20 multi-hop / 10 unanswerable / 10 ambiguous. First eval with **correctness vs ground truth**: **PageIndex 86/100, Normal 74/100, Graph 48/100**. PageIndex wins 4 of 5 categories; Graph wins ONLY unanswerable (8/9 honest abstention). The 'Graph wins relational' hypothesis FALSIFIED (PageIndex 25 vs Graph 10). One erratum (TQ-092 mislabeled unanswerable) surfaced via cross-model agreement + fixed. Graph capped at 48% by [[Body-Text-Rule-Limitation]] (prose-fact ceiling) + 28/100 abstentions | [[2026-06-01_full_100q_evaluation_report]] |
| 26 | **2026-06-02 — Graph RAG Phase A: multi-channel vectorless retrieval → 48→63/100 (+15) ✅.** Re-architected Graph RAG retrieval from the single entity-mediated path into THREE fused vectorless channels — entity-mediated BM25+PPR, **always-on chunk-direct BM25** (generalises Pillar 5.3 from tag-gated), and **chunk-in-PPR** (new hetero `:Entity`+`:Chunk` GDS projection, HippoRAG-2 Tier 1) — chunk-level RRF with **query-routed weights** + query-type-aware diversification + a **direct-channel floor**. NO re-ingestion (`thesis-mdv2` unchanged). Two stages: multi-channel core 48→54, then the floor retune 54→63. Lift concentrated as predicted: factual 15→24, relational 10→17, ambiguous 4→8; **citation faithfulness IMPROVED while answering far more (GREEN 74→81%, RED 7→3%, abstentions 28→6)** — more recall, *less* over-claim, because the model cites the real chunk not `:RELATES_TO`. A **21-agent flip-verification workflow** confirmed 12 genuine gains, isolated 4 real regressions (one root cause: correlated entity+PPR channels out-voting the independent direct channel → fixed by the direct-channel floor) from 3 unanswerable **abstention-measurement artifacts** (honest refusals mislabeled by `detect_abstain`). ⚠️ GPT-5.4 generation is nondeterministic run-to-run (95/100 answers differ between runs, 0/100 regraded on identical text) → cite "low-60s, robustly +12–16"; retrieval is deterministic. Unanswerable 8→3 = the recall/abstention tradeoff (Phase C gate). Phase B (new DB `thesis-mdv3`) + Phase C remain | [[2026-06-02_phaseA-multichannel-retrieval-graphrag]] · [[Graph-RAG-Phase-A-Multi-Channel-Retrieval]] |

| 27 | **2026-06-02 (same session) — Graph RAG Phase C: abstention hardening + a deterministic retrieval metric → 63→68/100, unanswerable 9/9 ✅.** Closed the Phase A recall-vs-abstention tradeoff. **C1**: hardened the system prompt — refuse cleanly with the exact refusal sentence when the *specific* asked-for fact is absent, never narrate adjacent facts. **C2**: robust `detect_abstain` (markdown-strip + whole-answer scan). **C3**: a **deterministic retrieval@k** metric ([`_retrieval_at_k.py`](../_retrieval_at_k.py)) — noise-free (retrieval is BM25+PPR+RRF, only generation is nondeterministic). **Headline rigor result: Phase A lifts Hit@5 71.4→92.3%** (multi_hop 65→100%, ambiguous 40→90%, MRR 0.583→0.761). Correctness 63→68 (unanswerable 3→**9/9 perfect**); of 23 answerable abstentions only 1 was genuine over-abstention (TQ-082), the other 22 converted already-wrong/partial answers into honest refusals → Graph RAG is now the **trustworthy-refusal paradigm** (GREEN 87% / RED 1%). Decomposition (retrieval 92% vs answerable-correctness ~65%) scopes the residual as *synthesis*, not retrieval → Phase B. Forced confidence gate proved unnecessary. ⚠️ correctness still generation-noisy; lead with the deterministic Hit@5 | [[2026-06-02_phaseC-abstention-and-retrieval-metrics]] |

| 28 | **2026-06-02 (same session) — First FAIR cross-paradigm comparison (50 Q, prompt-controlled): Graph RAG reaches parity ✅.** Identical C1-hardened generation prompt for all 3 modes, only retrieval differs (fixes the 100-Q confound where Graph alone had the hardened prompt). Stratified 50. **PageIndex 49/50, Normal 37, Graph 36** — Graph closed from 26 pts behind Normal (48 vs 74 on the 100-Q) to **parity (36 vs 37)** after Phase A+C, **overtook Normal on relational (11 vs 9)**, has the **best faithfulness (RED 0%)** + **lowest latency (3.8s)**. PageIndex still accuracy king but 17.5s avg / 111s max (51-tool cliff). Graph's residual weakness = **multi-hop synthesis (4/10)** — a generation gap (retrieval is 100% on multi_hop), worsened by abstention-hardening suppressing synthesis → the Phase B / synthesis-experiment target. Caveats: 50-Q first-N sample (noisier), generation nondeterminism (lead with deterministic Hit@5), not question-by-question comparable to old 86/74/48 | [[2026-06-02_fair-cross-paradigm-50q-comparison]] |

| 29 | **2026-06-03 — Codebase cleanup + 9-agent quality review ✅.** Pre-routing sanity pass: deleted 7 pure-scratch files; a 9-agent review over *our* `src/`+`api/` (excluding vendored PageIndex) found every group "solid"; applied **10 behavior-preserving fixes** (4 dead imports, 3 stale docs, 2 confirmed-dead functions, 1 full_context G/Y/R bug) — verified identical behavior. Report-only bugs recorded (notably `vector_store.upsert` random-UUID point-id → duplicate-on-reingest, relevant to Phase B). **Same-day RAGAS UI speedup**: judge gpt-5.4→gpt-4.1 (`RAGAS_JUDGE_MODEL`) + a `Semaphore(1)` fixed the Compare-view 3-mode rate-limit collision (4.8s vs ~30-90s); retrieval+generation stay gpt-5.4 (no result change) | [[2026-06-03_codebase-cleanup-quality-review]] |
| 30 | **2026-06-03 — Routing benchmark v2 + per-type matrix (Contribution 4 evidence base) ✅.** Built a FRESH all-new 100-Q benchmark (9 router types, 12-doc, 100/100 quotes verified as exact substrings, 0 overlap with v1, no priors) via a 12-agent authoring workflow; ran a fair 100×3 eval. **PageIndex 91 / Graph 78 / Normal 77.** Decisive per-type signal: **PageIndex owns synthesis/cross-doc** (cross_doc 10 vs Normal **1**), **Graph/Normal win relational/numeric/unanswerable** at ~4× less cost + ~4-5× faster. Headline: *retrieval ≠ synthesis* — Normal retrieves cross-doc 10/10 but answers 1/10. A **type-router → ~95/100 (beats all-PageIndex 91) at ~30% lower cost**. Phase 4 (build the agent) deferred; test on held-out v1 for a clean split | [[2026-06-03_routing-benchmark-v2-per-type-matrix]] |
| 31 | **2026-06-17 — v1 benchmark re-analyzed with 9-category breakdown ✅.** Discovered v1 questions already carry an `archetype` field mapping to 7 of the 9 v2 categories (only rename: `negation_scope_sensitive` → `negation_scope`; missing: `procedural_obligation`, `numeric_enumeration`). No GPT re-labeling needed. Script: `_v1_per_type_breakdown.py`. **Table 1 (baseline all 3 modes):** PageIndex wins 6/7 types; consistent with v2. **Table 2 (Graph improvement arc):** Phase A+C added +21 total (47→68). Gains concentrated in: relational +7, local_fact +6, definitional +4, negation +3. **Zero improvement on multi_hop_synthesis and cross_doc_disambiguation** — the per-type quantification of "retrieval ≠ synthesis": for synthesis-heavy types, retrieval was already near-ceiling, the bottleneck is generation. | [[2026-06-17_v1-per-type-breakdown]] |
| 32 | **2026-06-17 — Cost analysis: does PageIndex justify its latency/cost penalty? ✅.** Answer: **No for 66% of question types; Yes only for cross-doc/synthesis types.** 3 plots produced (`cost_accuracy_pareto.png`, `cost_latency_pareto.png`, `cost_per_type.png`). Key: PageIndex $0.0237/q @ 15.4s vs Normal $0.0069/q @ 4.1s. **Router is the Pareto-optimal point: 95/100, $0.0168/q, 11.4s — +4pp accuracy, -29% cost, -26% latency vs always-PageIndex.** PageIndex justified for cross_doc (10/10 vs Normal 1/10), multi_hop, definitional. Not justified for relational, numeric, negation, unanswerable (cheaper modes match or exceed). 126s worst-case latency occurs on cross-doc — exactly where PageIndex is irreplaceable. Three mitigations: router (fewer PageIndex calls), budget cap (planned ablation), streaming (already shipped). Headline thesis statement drafted. | [[2026-06-17_cost-analysis-pageindex-justified]] |
| 33 | **2026-07-06 — Full ablation re-run + statistical significance (Prof Rec 3 + Rec 5) ✅.** Discovered a data-loss incident: prior session's per-question ablation records were wiped by a single-config overwrite bug (only aggregate CSV survived, manually reconstructed; `results/` gitignored so no git recovery). Re-ran `--all` → **all 15 configs now on disk with genuine per-question data** (verified `len(per_question)==100` each), incl. `pageindex_shallow` 83/100 which had hung before. Ran paired **McNemar (correctness) + Wilcoxon (latency/green-rate) + 10k bootstrap CIs** across cross-paradigm + every ablation ladder ([`_significance_tests.py`](../_significance_tests.py)). Headline surprises: **PageIndex's edge is significant** (vs Normal p=0.004, vs Graph p=0.007); **Normal vs Graph n.s.** (p=1.0); **only BM25→dense is significant in the Normal ladder** (everything after dense — BM25/RRF/reranker/chunking — n.s.); **chunk-direct is the one significant Graph pillar** (+40pp p<0.001, PPR & floor n.s.); PageIndex depth trends up but n.s. at n=100; **full-context significantly worse than all three** real modes (kills "just use long context"). ⚠️ GPT-5.4 nondeterminism shifted some numbers vs 2026-06-17 (pageindex 87→91, full_context 59→56). | [[2026-07-06_full-ablation-run-and-significance-tests]] |
| 36 | **2026-07-07 — Corpus-2 evaluation + generalization + PageIndex diagnosis (Prof Rec 1 COMPLETE) ✅.** Scaled the Nestlé test set to **99 verified Q** (11/cat × 9 types, 11/11 docs) and ran all 3 paradigms (fair, same prompt/grading as corpus 1). **Corpus 2: Normal 77/99 (78%) · PageIndex 72 (73%) · Graph 65 (66%)** vs corpus 1 (PageIndex 91 / Graph 78 / Normal 77). **The paradigm ranking does NOT generalize — Normal RAG WINS corpus 2, the opposite of corpus 1 where PageIndex dominated by 14pp** (the earlier 62-Q run's marginal PageIndex lead was small-sample noise). PageIndex's synthesis dominance INVERTS: cross-doc 10/10→**2/11 (its worst type)**, multi-hop 11/12→tied-last; Normal wins corpus-2 cross-doc (6/11). **Root-cause diagnosed from tree files + failure modes**: Nestlé's short flat docs give PageIndex **degenerate 1–2-node trees** (FH was 185) → its tree-reasoning advantage is absent; cross-doc failures are downstream SYNTHESIS + over-abstention (5/11 needless refusals), NOT retrieval (PageIndex Hit@5 9/11 = Normal's). **Headline conditional finding**: reasoning-based retrieval pays off only for large *structured* docs; on small flat corpora, vector RAG is cheaper AND more accurate. Document structure — not just question type — governs the ranking. **Transfers**: Graph's high-GREEN/high-abstain profile, unanswerable all-strong, cost/latency ordering. Caveat: auto-authored synthesis Qs may depress all modes, but the cross-doc reversal holds across 2 runs + is mechanistically explained. | [[2026-07-07_corpus2-generalization-eval]] |
| 35 | **2026-07-06 — Second corpus (Nestlé) ingested into all 3 modes (Prof Rec 1, Phases 0–2) ✅.** Directly answers the *"add another corpus or it's a case study"* recommendation. **Corpus 2 = 11 Nestlé corporate governance/compliance PDFs** (Code of Business Conduct, Human Rights, Responsible Sourcing, Anti-Bribery, etc.; 114 pp) — a different organization, same policy genre as corpus 1 so the taxonomy + tuning transfer. **Total isolation**: Normal→`nestle_corpus2` Qdrant (376 pts), Graph→`corpus2` Neo4j DB (2,461 entities / 2,631 rels), PageIndex→11 trees in `data/pageindex_corpus2/`; `thesis-mdv2`/`faculty_handbook` untouched. Corpus-awareness added with near-zero code churn (Normal+Graph switch via `QDRANT_COLLECTION`/`NEO4J_DATABASE` env + `load_dotenv(override=False)`; only PageIndex parametrized). **3 real bug fixes landed**: `vector_store.upsert` random-UUID→deterministic `uuid5` (dedup, long-flagged) + auto payload-index creation; vendored `page_index.py` `offset=None` crash. **Smoke test PASS** (5 Q × 3 modes): all answer/cite/abstain correctly, per-paradigm differences already emerging with no tuning (PageIndex answers facilitation-payments where others abstain). **Phases 3–5 remain**: verified ~50-Q Nestlé test set → eval → generalization analysis. | [[2026-07-06_corpus2-nestle-ingestion]] |
| 34 | **2026-07-06 — Human annotation: BOTH judges validated (Prof Rec 2) ✅.** Built a 5-stage BLIND annotation pipeline: Stage 0 regenerated **300 fresh answers** (100Q × 3 modes) with full cited source text (system grades hidden in a separate answer-key); Stage 1+2 independently verified all **882 claims** via full-corpus Normal-RAG retrieval + **3× GPT self-consistency ensemble** (746 GREEN / 104 YELLOW / 31 RED, 38 disagreements 4.3%); Stage 3 built blind correctness (300) + citation (881) queues; Stage 4 = resumable CLI grader; Stage 5 = agreement + Kappa + P/R/F1. **Correctness: 300/300 graded → 94.3% agreement** (F1 CORRECT 0.972 / INCORRECT 0.954 / **PARTIAL 0.429**). **Citation G/Y/R: 135 stratified items graded → 88.9% population-adjusted agreement** (GREEN 97.9% / RED 83.9% / **YELLOW 26.3%**). Both tasks show the SAME pattern — strong on clear classes, weak on the ambiguous PARTIAL/YELLOW boundary (humans collapse the middle into decisive calls). Methodology correction mid-way: refusal-on-*unanswerable* = CORRECT (honest abstention), refusal-on-*answerable* = INCORRECT; full 300 re-done (first pass backed up). Caveat: human graded the *independent verifier's* evidence, so the clean number validates that verifier (the raw "original-judge vs human" 50.4% is confounded — not reported). **Only remaining piece of Rec 2**: a 2nd annotator for Cohen's Kappa. | [[2026-07-06_human-annotation-judge-validation]] |

| 37 | **2026-07-08 — Corpus-switch UI + BM25 per-corpus fix + Graph metadata-boost ✅.** Added a demo **CORPUS toggle** (U-M / Nestlé, above the mode selector) routing all 3 modes to isolated stores per corpus (env-var at construction for Normal/Graph; explicit paths for PageIndex/BM25); all 6 combos verified. Fixed **two retrieval bugs surfaced by corpus-2 testing**: (1) **BM25 per-corpus** — the shared chunks file was overwritten per-doc at ingest, so corpus-2 Normal RAG had been running BM25 over only **12 chunks**; rebuilt per-corpus files from Qdrant (877 + 376), wired `bm25_chunks_path` → **corpus-2 Normal 77→84** (a *correction*, earlier number was artificially low). (2) **Graph metadata-boost** (deep-research-grounded; `metadata_boost` flag, **OFF by default, corpus-2 only**) — rank-based direct-channel floor + image-caption-noise skip surfaces short header/metadata chunks ("Issuing department X") that entity+PPR RRF buried below the score floor → **corpus-2 Graph 65→71** (local_fact 5→7, negation 7→9, cross_doc 4→6). **Corpus 1 byte-for-byte unchanged** (flag off → original code path; verified). Corrected corpus-2 headline: **Normal 84 / Graph 71 / PageIndex 71** — strengthens the "Normal wins corpus 2, ranking doesn't generalize" finding. Noise investigation: only 3% image-caption junk, half mixed with real content → full re-ingest not worth it. | [[2026-07-08_corpus-switch-bm25-and-graph-metadata-fix]] |

A second arc is now opening — the **PageIndex multi-doc evolution**. Compact arc so far:

| Phase | What | Note |
|---|---|---|
| 0 | Vanilla PageIndex: one tree per pipeline, single-doc | [[PageIndex-Paradigm]] |
| 1 | Multi-tree routing extension (first-node-summary router + naive concat) | [[Multi-Tree-Routing]] |
| 2 | Diagnostic re-run surfaces 4 problems (P1 routing, P2 latency, P3 no cross-doc, P4 granularity) | [[2026-05-11_diagnostic-suite-fixes]] |
| 3 | Deep research + code check: P1 bug, P2 re-diagnosed (already one-shot ⇒ collapses into P4), P3 paradigm-inherent, P4 mini-contribution | [[PageIndex-At-Scale-Research-2026-05-18]] · [[2026-05-18_pageindex-four-problems-classified]] |
| 4 | P1 fixed & verified (2-step: description-only insufficient → description + TOC-titles); P2/P3/P4 **deferred to project wrap-up** per user 2026-05-20 (Round 2 research strengthened the case for pipeline split + 2-stage hierarchical selection but blocks on a second Azure model deployment) | [[2026-05-18_pageindex-doc-description-routing]] · [[2026-05-18_pageindex-four-problems-classified]] · [[PageIndex-Router-Split-Research-2026-05-20]] |

When future evolution stories accumulate (extraction-prompt evolution, chunking evolution, etc.), add them here and consider promoting to a dedicated `09-history/` folder.

---

## Last reviewed: 2026-07-08
