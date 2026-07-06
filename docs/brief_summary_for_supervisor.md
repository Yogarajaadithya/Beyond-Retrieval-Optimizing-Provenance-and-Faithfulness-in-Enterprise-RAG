Beyond Retrieval — Short Project Summary (Two-page)
Author: Yogaraja Adithya Somasundar
Supervisor: Prof. Dr. Iftikhar Ahmed
Date: 2026-06-15

Purpose
-------
This two-page summary highlights progress to date: system goals, implemented components, key empirical findings, current status, and next steps ahead of our meeting on Thursday.

Project overview
----------------
Beyond Retrieval compares three retrieval paradigms for Retrieval-Augmented Generation (RAG) over the same bounded enterprise corpus. The research asks whether answers can be traced to exact source spans (page + section + character offsets), whether citations can be graded for faithfulness, and which retrieval approach produces the most trustworthy answers for different question types.

What we built
-------------
- Three independent retrieval modes implemented and tested end-to-end:
  - Normal RAG (Vector): Qdrant embeddings + BM25 sparse retrieval + Reciprocal Rank Fusion (RRF) + cross-encoder reranker.
  - Graph RAG (Vectorless): Neo4j lexical-graph with Lucene BM25, Personalized PageRank (GDS), and a chunk-direct BM25 channel.
  - PageIndex (Reasoning): VectifyAI PageIndex tree-based retrieval where an LLM reasons over a hierarchical TOC.
- Shared components: GPT-based generator + LLM-as-judge citation validator (Green/Yellow/Red), LlamaParse-derived JSON as the single source of page-level provenance, and a deterministic retrieval@k metric.
- Observability: per-query JSON trace logger for Graph RAG (toggle `GRAPH_RAG_TRACE=1`).
- Test harnesses and evaluation: two verified 100-question benchmarks (every supporting quote validated), ablation YAMLs (in `config/experiments/`), and a continuous faithfulness scorer (0–1) in addition to G/Y/R.

Key empirical findings (headline)
---------------------------------
- **First full 100-question evaluation (baseline):** PageIndex 86 / Normal RAG 74 / Graph RAG 48 — PageIndex won 4 of 5 query categories; Graph RAG won only "unanswerable" (honest abstention).
- **Graph RAG improvement program (Phase A + Phase C, vectorless, no re-ingestion):** correctness rose 48 → 68/100; deterministic retrieval Hit@5 rose 71% → 92%; citation faithfulness GREEN 74% → 87% / RED 7% → 1%; unanswerable detection reached 9/9 (perfect).
- **Fresh second benchmark (100 new questions, 9 router-oriented query types, zero overlap with the first set):** the three paradigms are now close — PageIndex 91 / Graph RAG 78 / Normal RAG 77 — at very different cost/latency (Normal ~$0.0069/query @ 4.1s, Graph ~$0.0066 @ 3.4s, PageIndex ~$0.024 @ 15.4s).
- **Per-type breakdown:** PageIndex dominates multi-hop and cross-document synthesis (e.g. cross-doc 10/10 vs Normal 1/10); Graph RAG and Normal RAG win relational, numeric, and unanswerable questions at roughly 4x lower cost and 4-5x lower latency.
- **Central insight — "retrieval ≠ synthesis":** on cross-document questions, all three paradigms retrieve the correct pages (~10/10 Hit@5), but Normal RAG's LLM synthesizes a correct answer from them only 1/10 times. The bottleneck is generation/synthesis, not retrieval.
- **Implication for Contribution 4 (agentic routing):** a simple query-type router (picking the best paradigm per type) projects to ~95/100 — better than always using PageIndex (91) — at roughly 30% lower cost. Building the router itself is deferred until after the ablation study.

Current system status
---------------------
- Corpus: 12 institutional documents ingested across all modes (Faculty Handbook + 11 SPGs/reports). Page-level provenance preserved from LlamaParse JSON.
- Backend (FastAPI) and frontend (Vite + React) are wired and running locally for demos (API: http://127.0.0.1:8000; UI: http://localhost:5173).
- Graph RAG: four-pillar stack implemented (Lucene BM25, acronym-aware keywords, PPR, chunk-direct retrieval) with Phase A multi-channel retrieval and Phase C abstention hardening in production.
- PageIndex: multi-tree routing implemented with cached trees in `data/pageindex/`.
- Normal RAG: Qdrant collection and BM25 path active; cross-encoder reranker fix applied to avoid meta-device tensor error.
- Evaluation harness: `_run_routing_eval.py` and experiment runner scaffolding present; results saved under `results/`.

Open tasks & risks
------------------
- Human-annotated G/Y/R validation set (50–100 pairs) pending — needed to statistically validate the citation grader.
- Experiment manager runner needs a final run of the 9 ablation configs to produce the ablation report (results pipeline present but runs pending compute/keys).
- Phase B (ingestion enrichment) — claim/compliance tuple extraction — is the remaining, substantive fix to close synthesis failures where retrieval already returns the evidence.
- Dependence on LLM behavior (generation nondeterminism) complicates strict correctness reporting; we rely on deterministic retrieval metrics for reproducible claims.

Next steps (before Thursday)
----------------------------
1. Prepare a 10–12 slide deck summarising the system architecture, four-pillar Graph RAG, key results (per-type table), and proposed agenda for the meeting.
2. Produce a 1-page demo script to run live (three buttons: Normal / Graph / PageIndex) and show one example per archetype (factual, relational, multi-hop, unanswerable).
3. Run the ablation runner on the 9 configs (quick run on a 10–20 question subset for demonstration) and surface the ablation table.
4. Begin human annotation task for citation validation (assign 50 initial pairs for review).

What I’d like from you (supervisor)
----------------------------------
- Confirm if you want the two-page summary emailed or attached to a calendar invite for Thursday.
- Any preferences for the demo examples or a preferred question archetype to highlight.
- Time allocation for the meeting (30 vs 45 vs 60 minutes) and whether to include a short live experiment run.

Suggested short email to send with this summary
-----------------------------------------------
Dear Prof. Ahmed,

My next availability is Thursday. Please find attached a short two-page summary of the thesis progress to date (system goals, implemented components, key findings, and next steps). I can present a 10–12 slide summary and a short live demo — please let me know whether 30 or 45 minutes works better.

Best regards,
Yogaraja

---

Files of interest (quick links):
- [CLAUDE.md](CLAUDE.md) — full project context
- [README.md](README.md) — quick overview & quick-start
- [mdfiles/_MOC.md](mdfiles/_MOC.md) — map of thesis notes and where to find chapter sources

(If you want, I can convert this summary into a PDF and attach it to an email draft.)