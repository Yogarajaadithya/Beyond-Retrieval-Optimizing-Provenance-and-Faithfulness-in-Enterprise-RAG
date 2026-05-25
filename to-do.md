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

---

## High Priority (needed before evaluation)

- [ ] **ENABLE_RAGAS switch** — add `ENABLE_RAGAS=true/false` to `.env`, read in `api/routes/query.py` to skip RAGAS evaluation when off. Reduces latency from ~100s to ~40s for Normal RAG.

- [x] ~~**Fix output structure**~~ — Done 2026-04-14
  - Markdown rendering (italic, headings, bullets) — Done
  - Clickable `[Source N]` citations with scroll-to-source — Done

- [ ] **Build test dataset** — 100+ categorized questions with ground truth answers and exact source locations
  - Per professor's 2026-05-11 correction: categories should be paradigm-strength **hypotheses** (e.g. "local fact → Vector wins", "relational → Graph wins"), not just metadata labels
  - Original split (revisit before authoring): 30 factual / 30 relational / 20 multi-hop / 10 unanswerable / 10 ambiguous
  - File: `data/test_set/test_questions.json`

- [ ] **Human annotations** — 50-100 manually labeled G/Y/R pairs for validating the citation validator
  - File: `data/test_set/human_annotations.json`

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

- [ ] **Run ablation experiments** — 12 configs in `config/experiments/`
  1. Normal RAG — dense only
  2. Normal RAG — dense + BM25
  3. Normal RAG — dense + BM25 + fusion
  4. Normal RAG — full pipeline (dense + BM25 + RRF + reranker)
  5. Normal RAG — semantic chunking
  6. Normal RAG — hierarchical chunking
  7. Graph RAG
  8. PageIndex
  9. Full context stuffing baseline
  10. Hybrid: Normal + Graph
  11. Hybrid: Normal + PageIndex
  12. Agentic routing (bonus)

- [ ] **Collect evaluation metrics per experiment**
  - Faithfulness, answer relevancy (RAGAS)
  - Green/Yellow/Red rates
  - Latency (ms), token count, API cost
  - Hit Rate @k, MRR, NDCG @k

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

- [ ] **Ablation dashboard** — `AblationDashboard.tsx` to visualize experiment results side by side

---

## Bonus (after core system is complete)

- [ ] **Agentic routing** — `src/agentic/` — agent automatically picks best retrieval mode based on query type
- [ ] **Self-correction** — if Citation Validator returns RED, re-retrieve and regenerate
