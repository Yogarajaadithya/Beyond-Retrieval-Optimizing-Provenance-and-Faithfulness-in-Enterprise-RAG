# Presentation Slide Content (filling in friend's template)

> Source slide deck: friend's thesis-presentation template, University of Applied Sciences Europe.
> Process: user shares each template slide as an image, I provide the replacement text for each placeholder.

---

## Slide 1 — Title

| Placeholder | Replace with |
|---|---|
| `[Thesis Title]` | Beyond Retrieval: Optimizing Provenance and Faithfulness in Enterprise RAG |
| `[Student Name]` | Yogaraja Adithya Somasundar |
| `[Primary Supervisor Name]` | Prof. Dr. Iftikhar Ahmed |
| `[Secondary Supervisor Name]` | Shan Faiz |
| `[Degree Program]` | Master of Science – Data Science |

---

## Slide 2 — Problem Statement (final)

> Matches friend's multi-bullet + citation style. Citations are REAL, pulled from this project's own `mdfiles/06-citations/` (15 citation notes) — friend's papers (Karakurt & Akbulut 2025; Kabir 2026) are about RAG hyperparameter tuning and don't exist in our repo (different project, different angle).

**One-sentence version (if the slide needs to be tighter):**
> Enterprise RAG systems cannot prove where an answer came from, verify whether it is faithful to its source, or indicate which retrieval paradigm gives the best accuracy-cost-latency tradeoff for a given question type — leaving organizations unable to audit, trust, or efficiently deploy AI-generated answers over their own documents.

**Bullets (full version):**
- Retrieval-augmented systems can retrieve the correct supporting passage 77-91% of the time, yet final-answer accuracy is only 35-78% — most errors are reasoning/synthesis failures, not retrieval failures (Zarrinkia et al., 2026).
- Standard pipelines (dense + BM25 + reranking) substantially cut retrieval-failure rates (Anthropic, 2024), but even perfect retrieval does not prove which exact page or sentence supports a generated claim — answers remain unauditable.
- Automated extraction methods used to build provenance/claim structures systematically drop conditional and hypothetical statements (Niklaus et al., 2018), and this gap persists in modern LLM-based extractors (Horner et al., 2025; Chung et al., 2026) — current systems cannot reliably verify whether a citation is faithful to its source.
- Vectorless/graph-based alternatives (Edge et al., 2024 — GraphRAG; Gutiérrez et al. — HippoRAG) and reasoning-based tree retrieval (VectifyAI PageIndex, 98.7% on FinanceBench — vendor-reported, unreplicated) each claim advantages over vector RAG, but no controlled, same-corpus, same-LLM comparison exists across all three paradigms — including their **cost, latency, and robustness (abstention) tradeoffs**, not just accuracy — for enterprise document QA.
- Picking the wrong retrieval paradigm for a given question type risks not just a wrong or unfaithful answer, but also unnecessary latency and API cost in production (e.g. PageIndex's worst-case 126s / 3-4x cost penalty on questions where a cheaper mode already ties it).

**Current Status:** Three retrieval paradigms built end-to-end; two 100-question benchmarks verified; full ablation study + statistical significance testing (accuracy, latency, cost, citation faithfulness) complete; human annotation in progress.

**Next Phase:**
- Second corpus + human annotation completion
- Implementation write-up / Thesis Write-up
- Final Documentation & Submission

**Thesis Scheduled Deadline:** ⚠️ still unknown — fill in your actual date (friend's 18.08.2026 is theirs, not yours).

---

## What the thesis answers — for reference when writing other slides

1. **Provenance:** can every claim be traced to document → page → section → exact text span?
2. **Faithfulness:** can citation accuracy be graded automatically (Green/Yellow/Red), and validated against real human judgment?
3. **Paradigm comparison:** which retrieval method (vector / graph / reasoning-over-structure) wins for which question type, on accuracy, latency, cost, AND robustness (honest abstention) — not accuracy alone?
4. **(Bonus) Routing:** can an agent automatically pick the best paradigm per question, beating any single mode?

**Headline finding:** no single paradigm dominates — PageIndex wins synthesis-heavy questions (multi-hop, cross-document); Normal/Graph RAG win relational/numeric/unanswerable questions at a fraction of the cost and latency; the bottleneck on hard questions is often *synthesis*, not *retrieval* (all three paradigms frequently retrieve the right pages — only some reason across them correctly). A simple type-based router projects to ~95/100 accuracy at ~30% lower cost than always using the most accurate single mode.
