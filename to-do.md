# To-Do — Deferred Tasks

> Things we decided to skip for now and come back to later.
> Cross off (~~strike~~) when done, add date completed.
> **Note:** multi-doc work has its own running log in [upgrade.md §13](upgrade.md) — this file is for thesis-level pending items, not the granular multi-doc execution trail.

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
