# Beyond Retrieval: Optimizing Provenance and Faithfulness in Enterprise RAG

> Master's thesis · A multi-paradigm RAG framework comparing **Vector**, **Graph**, and **PageIndex** retrieval side-by-side on the same enterprise corpus — with character-level provenance, three-class citation grading, and a fully vectorless Graph RAG stack built on Lucene BM25 + Personalized PageRank + chunk-direct retrieval.

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Neo4j](https://img.shields.io/badge/Neo4j-GDS_2.27-008CC1?logo=neo4j&logoColor=white)](https://neo4j.com/)
[![Qdrant](https://img.shields.io/badge/Qdrant-Cloud-DC382D)](https://qdrant.tech/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-Frontend-61DAFB?logo=react&logoColor=black)](https://react.dev/)

---

## The question this project asks

When an AI system answers a question from documents:

1. Can we **trace every claim** to an exact page, section, and character offset in the source — not "this came from document X" but "page 5, section 4.2, characters 450–543"?
2. Can we **grade citations** as fully supported (🟢 Green), partially supported (🟡 Yellow), or hallucinated (🔴 Red), and validate that grading against human judgement?
3. Which **retrieval paradigm** — dense vector search, knowledge graph traversal, or LLM tree-reasoning — produces the most trustworthy results, and for which question types?

Each paradigm is built independently over the same document corpus, generates with the same LLM, runs under the same token budget, and writes to the same provenance schema. The only thing that changes is the retrieval method. This makes the head-to-head comparison clean.

---

## The three retrieval paradigms

| Paradigm | How retrieval works | Where it wins | Documented limits |
|---|---|---|---|
| **Vector RAG** | Qdrant dense embeddings + BM25 sparse + Reciprocal Rank Fusion + cross-encoder reranker + per-doc diversification | Local fact lookups, definitional queries, broad semantic match | Reranker can over-focus on doc-specific keywords without a diversity guard |
| **Graph RAG** *(fully vectorless)* | Neo4j lexical-graph schema + Lucene BM25 + Personalized PageRank + question-class chunk-direct retrieval, fused via Reciprocal Rank Fusion | Relational queries, entity-anchored reasoning, multi-doc disambiguation | F3-untagged body-text rules (deep prose without modal/temporal patterns) — paradigm-level limit confirmed in the literature |
| **PageIndex** *(reasoning-based)* | LLM builds a hierarchical TOC tree per document, then reasons over tree structure to navigate pages | Multi-hop synthesis, structure-aware retrieval, no embeddings needed | Tree-walk scales with tree size; doc-level routing can miss tangential content |

All three generate with the same GPT-5.4 (Azure OpenAI) deployment and share the same provenance schema and citation faithfulness validator.

---

## Graph RAG's four-pillar vectorless stack

The Graph RAG implementation closes three orthogonal failure modes through four pillars, all sparse/structural — **zero embeddings**, **zero similarity search**:

| Pillar | Mechanism | What it closes |
|---|---|---|
| **1 — Lucene BM25** | Neo4j full-text indexes on `Entity.name` and `Chunk.text`; IDF auto-downweights terms saturated by a dominant document | Keyword brittleness (substring false-positives + one-dominant-doc storage-order saturation) |
| **4 — Personalized PageRank** | GDS 2.27 `gds.pageRank.stream` seeded on the top-5 BM25 entities, fused with BM25 ranks via Reciprocal Rank Fusion (k=60) | Relational entities with no query-token overlap — surfaced via graph walks from BM25 seeds |
| **5 — Chunk-direct retrieval** | Regex-tag every chunk (`has_deadline`, `has_modal`); question-class detector routes deadline/modal queries through a parallel BM25-on-chunk-text channel | F3-tagged body-text rules (e.g., *"must report within 24 hours"*) the entity-mediated path can't reach |
| **9 — Observability** | Per-query JSON trace logger: keywords, BM25 top, PPR seeds + top, RRF fused, final sources, per-phase timings, answer-citation validation. Toggle via `GRAPH_RAG_TRACE=1`. Off by default — zero production overhead | The "what did the model do, step by step" question — the trace file is the answer |

Pillar 7 (hybrid Normal+Graph fusion) was explicitly **deferred** because it would break the vectorless invariant. It's recorded with revisit criteria for end-of-project reconsideration.

**Phase A** later extended this into a **multi-channel retriever** — the entity-mediated path is fused (chunk-level Reciprocal Rank Fusion) with an *always-on* chunk-direct BM25 channel and a *chunk-in-PPR* channel (Personalized PageRank over a heterogeneous Entity+Chunk graph, HippoRAG-2 style), with query-routed channel weights. **Phase C** hardened abstention (clean refusal when the specific fact is absent) and added a deterministic retrieval metric. Both remain fully vectorless.

---

## Results — what the evaluation found

Two **verified 100-question benchmarks** (every answer's supporting quote confirmed as an exact in-document substring; every unanswerable confirmed absent from the corpus) drive a **fair, prompt-controlled** comparison: identical generation prompt and token budget across all three modes — *only the retrieval method differs.*

**Graph RAG, improved vectorlessly (Phase A + C):** the multi-channel redesign + abstention hardening lifted Graph RAG from **48 → 68 / 100** correctness and **deterministic retrieval Hit@5 from 71% → 92%**, while cutting hallucinated citations from **7% → 1%** — with **no re-ingestion** and staying **fully vectorless**.

**Per-paradigm strengths (fresh 100-question routing benchmark, 9 query types):**

| Paradigm | Overall | Wins on | Cost / latency |
|---|---:|---|---|
| **PageIndex** | **91 / 100** | multi-hop & cross-doc synthesis (cross-doc **10/10** vs Vector's **1/10**), definitional | slowest (~15s avg), ~3.6× cost |
| **Graph RAG** | 78 / 100 | relational, numeric, unanswerable (abstention) | **fastest (~3.4s), lowest cost, best faithfulness** |
| **Vector RAG** | 77 / 100 | local facts, broad semantic lookup | balanced middle |

**Headline finding — *retrieval ≠ synthesis*:** on cross-document questions all three paradigms *retrieve* the right pages (Hit@5 ≈ 100%), yet Vector RAG only *answers* **1/10** correctly — it finds the evidence and cannot combine it. The residual gap is **generation/synthesis, not retrieval.**

**The routing case:** because no single paradigm wins every question type, a query-type **router** (each type → its best paradigm) reaches **~95/100 — beating the best single mode (91) at ~30% lower cost and far lower latency.** This is the empirical basis for the agentic routing layer.

> ⚠️ Correctness figures carry LLM-generation noise (the judge and generator are non-deterministic run-to-run); the **deterministic retrieval Hit@5** is the reproducible anchor. See [`mdfiles/03-findings/`](mdfiles/03-findings/) for the full per-type matrices and methodology.

---

## What's delivered

| Contribution | What it means |
|---|---|
| **Exact provenance** | Every claim traceable to `doc_name → page_number → section → char_start:char_end`. Page numbers come from LlamaParse-extracted JSON, treated as the byte-verifiable source of truth. |
| **Three-class citation grading** | Each `[Source N]` citation graded GREEN / YELLOW / RED by an LLM judge. Coverage + valid-index checks add a quantitative side-channel. |
| **Vectorless Graph RAG** | Four-pillar stack closes three orthogonal multi-doc failure modes without any embeddings — preserves the three-paradigm comparison cleanly. |
| **Per-paradigm failure-mode catalogue** | Each paradigm has documented multi-doc failure patterns, treated as empirical findings rather than hidden behind a "we built a system" framing. |
| **Per-query trace observability** | Pillar 9's trace JSON captures every retrieval decision per question — addresses the supervisor's "step-by-step logging" requirement directly. |

---

## Architecture

```
LlamaParse JSON          PDF
      │                   │
      ▼                   ▼
 Document Loader     PageIndex Tree Builder (PyMuPDF + GPT)
      │                   │
      ├─→ Chunker (fixed / section / hierarchical / semantic)
      │
      ▼
 ┌────────────────────────────────────────────────────────────┐
 │   Qdrant  ●  BM25  ●  Neo4j (lexical-graph)  ●  Tree JSON  │
 └────────────────────────────────────────────────────────────┘
      │                   │                  │
      ▼                   ▼                  ▼
  Vector RAG          Graph RAG          PageIndex
                      (4 pillars,
                       vectorless)
      │                   │                  │
      └───────────────────┴──────────────────┘
                          │
                          ▼
              GPT-5.4 generates answer with [Source N] citations
                          │
                          ├─→ Provenance Mapper (page, section, char offsets)
                          ├─→ Citation Validator (G/Y/R grading)
                          ├─→ RAGAS faithfulness + answer relevancy
                          └─→ Per-query JSON trace (when GRAPH_RAG_TRACE=1)
```

Full ASCII data flow: [`docs/data_flow.md`](docs/data_flow.md).

---

## Current status

| Component | State |
|---|---|
| Vector RAG end-to-end | ✅ Working, multi-doc aware, per-doc diversification |
| Graph RAG end-to-end | ✅ Working — four-pillar stack **+ Phase A multi-channel retrieval + Phase C abstention** (vectorless); **48 → 68 / 100**, Hit@5 71 → 92% |
| PageIndex end-to-end | ✅ Working, multi-tree LLM routing for multi-doc |
| Citation Validator (G/Y/R) | ✅ Working (GPT-5.4 as judge) |
| RAGAS evaluation | ✅ Async background task (fast **gpt-4.1** judge; 120 s timeout; serialized to avoid Compare-view rate-limit collisions) |
| React comparison UI | ✅ Three-mode side-by-side, faithfulness panel, clickable provenance |
| Document corpus | ✅ **12 docs ingested across all 3 modes** (Faculty Handbook 145p + 11 SPGs and reports) |
| Verified test sets | ✅ **Two 100-question benchmarks** (v1 + a fresh v2 across 9 query types) — every answer source-verified, every unanswerable confirmed absent |
| Cross-paradigm + ablation eval | ✅ Fair prompt-controlled 3-mode comparison + an **automated ablation runner** (`experiment_manager.py`) with 9 experiment configs |
| Continuous faithfulness scorer (0–1 alongside G/Y/R) | ✅ Done (0–1 score + Pearson correlation with the discrete classes) |
| Agentic routing layer (bonus) | ⏳ **Routing analysis complete** (per-type performance matrix → routing table); agent build is the next step |
| Human-annotated G/Y/R pairs (50–100) | ⏳ Pending |

---

## Quick start

### Prerequisites

- Python 3.12+
- Node.js 18+ (for the React UI)
- A [Qdrant Cloud](https://cloud.qdrant.io) account (free tier works)
- A local [Neo4j](https://neo4j.com/download/) instance with the **Graph Data Science** plugin installed (required for Graph RAG Pillar 4)
- Azure OpenAI access with deployments for an embedding model (`text-embedding-ada-002`) and a chat model (GPT-5.4 or equivalent)

### Setup

```bash
git clone <your-repo-url>
cd thesis-rag

# Python environment
python -m venv .venv
.venv\Scripts\activate           # Windows
# source .venv/bin/activate      # macOS / Linux
pip install -r requirements.txt

# Environment variables
cp .env.example .env
# Fill in Qdrant URL/API key, Azure OpenAI keys, Neo4j password — all keys are listed in .env.example
```

### Ingest a document

Documents are pre-processed by [LlamaParse](https://www.llamaindex.ai/llamaparse) into JSON, placed alongside the original PDF under `data/documents/Doc_N/`.

```bash
# Vector RAG (Qdrant chunks + BM25)
python ingest.py --input "data/documents/Doc_1/Your Document.json"

# Graph RAG (Neo4j entities + relationships, then run the chunk tagger once)
python ingest_graph.py \
  --input "data/documents/Doc_1/Your Document.json" \
  --doc-context "Short description of this document's domain" \
  --yes
python _tag_chunks_pillar52.py    # tags chunks with has_deadline / has_modal (one-time)

# PageIndex (build hierarchical tree from PDF directly)
python -m src.pageindex_rag.tree_builder \
  --pdf "data/documents/Doc_1/Your Document.pdf"
```

### Ask questions

Each paradigm has a standalone CLI:

```bash
python ask.py            # Vector RAG
python ask_graph.py      # Graph RAG
python ask_pageindex.py  # PageIndex
```

Or run the API + frontend for the three-way comparison UI:

```bash
# Backend (FastAPI)
.venv\Scripts\uvicorn api.main:app --reload --port 8000 --reload-dir api --reload-dir src

# Frontend (Vite + React)
cd frontend
npm install
npm run dev
# → http://localhost:5173
```

### Observability — Graph RAG trace logging

For per-query step-by-step logs (Pillar 9):

```bash
# Linux / macOS
GRAPH_RAG_TRACE=1 python ask_graph.py

# Windows PowerShell
$env:GRAPH_RAG_TRACE='1'; python ask_graph.py
```

Trace JSONs are written to `logs/graph_rag/<timestamp>_<query-slug>.json` capturing every retrieval pillar's intermediates plus answer-citation validation. Off by default — zero overhead in normal use.

### Evaluation

Run the fair cross-paradigm comparison or the component ablation:

```bash
# Fair 3-mode comparison on the 100-question benchmark (identical prompt — only retrieval differs)
python _run_routing_eval.py

# Automated ablation runner — per-component + per-paradigm across the experiment configs
python -m src.evaluation.experiment_manager --all
# or a single config:  --config config/experiments/graph_rag.yaml   (add --limit N for a quick smoke)
```

Each run grades **correctness** vs ground truth (CORRECT / PARTIAL / INCORRECT), **abstention**, **Green/Yellow/Red** citation faithfulness, **deterministic retrieval Hit@5**, latency, and token cost — aggregated **per query type**. Results land in `data/test_set/` and `results/`. The abstention detector uses a two-condition rule (opens-with-refusal OR no `[Source N]` citation) to avoid false positives on partial-answer phrasing.

---

## Project structure

```
.
├── README.md               This file
├── CLAUDE.md               Long-term project context — design decisions, tech stack, pending tasks
├── guidelines_claude.md    Coding behaviour rules (think before coding, simplicity first, surgical changes)
├── upgrade.md              Detailed execution log of multi-doc + four-pillar work
├── to-do.md                Open task list
│
├── .env.example            Template for required environment variables
├── requirements.txt        Python dependencies
│
├── src/
│   ├── ingestion/          Document loader (LlamaParse JSON), text cleaner, chunker (4 strategies)
│   ├── embedding/          Azure OpenAI ada-002 wrapper
│   ├── storage/            Qdrant vector store
│   ├── normal_rag/         Dense + BM25 + RRF + reranker + per-doc diversification
│   ├── graph_rag/          Entity extractor, lexical-graph Neo4j store, BM25 + PPR retriever, trace logger
│   ├── pageindex_rag/      Hierarchical tree builder, LLM tree-walk retriever, multi-tree router
│   └── validation/         Citation validator (G/Y/R), RAGAS evaluator
│
├── api/                    FastAPI backend exposing all three paradigms
├── frontend/               Vite + React UI for side-by-side comparison
├── config/                 YAML configs (ablation experiment definitions)
├── data/
│   ├── documents/          PDFs + LlamaParse JSON outputs (gitignored)
│   ├── pageindex/          Cached hierarchical trees (gitignored)
│   ├── processed/          Chunk inspection artifacts (gitignored)
│   └── test_set/           Benchmark questions + pilot results
├── docs/                   Architecture diagrams, design docs, research transcripts
├── mdfiles/                Atomic knowledge-base notes (Obsidian-compatible)
│   ├── 01-concepts/        Concept notes (Graph-RAG-Paradigm, Pillar-1-BM25, etc.)
│   ├── 02-decisions/       ADR-style records (Pillar 7 deferral, schema rework, etc.)
│   ├── 03-findings/        Empirical write-ups citable in the thesis
│   ├── 05-research/        Deep-research transcripts
│   └── _MOC.md             Map of content — entry point for navigation
│
├── ask.py / ask_graph.py / ask_pageindex.py   Per-paradigm interactive CLIs
├── ingest.py / ingest_graph.py                Per-paradigm ingestion CLIs
├── _run_routing_eval.py                       Fair 3-mode eval over the 100-question benchmark
└── _retrieval_at_k.py / _tag_chunks_pillar52.py   Deterministic retrieval@k metric · chunk tagger
```

---

## Tech stack

| Layer | Technology |
|---|---|
| LLM (generation, citation judge, entity extraction, PageIndex reasoning) | GPT-5.4 via Azure OpenAI |
| Embeddings | `text-embedding-ada-002` via Azure OpenAI |
| Vector store | Qdrant Cloud (free tier) |
| Knowledge graph | Neo4j Community Edition + Graph Data Science 2.27 plugin |
| Hierarchical retrieval | [PageIndex](https://github.com/VectifyAI/PageIndex) by VectifyAI |
| Sparse retrieval | BM25 — both `rank_bm25` (Vector RAG) and Apache Lucene fulltext indexes (Graph RAG) |
| Reranker | Cross-encoder `ms-marco-MiniLM-L-6-v2` via `sentence-transformers` |
| Personalized PageRank | Neo4j GDS `gds.pageRank.stream` |
| RAG framework | LlamaIndex |
| PDF ingestion (primary) | LlamaParse — single source of truth for page-level provenance |
| PDF ingestion (PageIndex only) | PyMuPDF |
| Faithfulness eval | RAGAS + custom G/Y/R validator |
| API | FastAPI |
| UI | Vite + React + TypeScript |
| Language | Python 3.12+ |

---

## Documentation map

| File | Purpose |
|---|---|
| [`CLAUDE.md`](CLAUDE.md) | Full project context — design decisions, tech stack, current state, pending tasks |
| [`upgrade.md`](upgrade.md) | Granular execution log — what was tried, what failed, what was decided |
| [`mdfiles/_MOC.md`](mdfiles/_MOC.md) | Knowledge-base index — atomic concept notes, decision records, findings |
| [`mdfiles/03-findings/2026-06-02_phaseA-multichannel-retrieval-graphrag.md`](mdfiles/03-findings/2026-06-02_phaseA-multichannel-retrieval-graphrag.md) | Centrepiece finding — Graph RAG multi-channel retrieval (48 → 68, Hit@5 71 → 92%) |
| [`mdfiles/03-findings/2026-06-03_routing-benchmark-v2-per-type-matrix.md`](mdfiles/03-findings/2026-06-03_routing-benchmark-v2-per-type-matrix.md) | Per-type performance matrix — the evidence base for the routing agent |
| [`docs/data_flow.md`](docs/data_flow.md) | ASCII diagram of end-to-end data flow with all layers |
| [`to-do.md`](to-do.md) | Open task list across thesis phases |
| [`guidelines_claude.md`](guidelines_claude.md) | Coding behaviour rules (relevant for contributors) |

---

## Roadmap

1. **Agentic routing layer** — build the query-type classifier + the data-derived routing table (each type → its best paradigm) + optional self-correction (re-route on a hallucinated citation); evaluate on the held-out v1 set for a clean train/test split. The [routing analysis](mdfiles/03-findings/) shows this beats the best single mode at lower cost.
2. **Run the full ablation** through `experiment_manager.py` — per-component (dense → +BM25 → +fusion → +reranker) and per-paradigm, with the full-context-stuffing baseline (the *"why not just long context?"* control)
3. **Human-annotated G/Y/R pairs** (50–100) to validate the citation classifier itself — answers the *"how do you validate the validator?"* question
4. **Phase B — ingestion enrichment** (new graph): claim / compliance-tuple extraction for the cross-document synthesis frontier that retrieval reaches but generation can't yet combine
5. **Cross-document conflict detection** — surface contradictions when sources span multiple docs (a thesis differentiator)
6. **Hybrid retriever revisit** (Pillar 7, deferred) — only if it proves a question class no single vectorless paradigm answers cleanly

---

## License

This is a master's thesis research project. Code is released under the MIT License — see [`LICENSE`](LICENSE) if present. Document corpus excluded from the repository (institutional policy texts).

---

## Author and supervision

**Author:** Yogaraja Adithya Somasundar
**Supervisor:** Prof. Dr. Iftikhar Ahmed

The framing of this project: not building yet another RAG demo, but producing a defensible, paradigm-aware framework for choosing retrieval strategies based on the kind of question being asked — grounded in empirical evidence rather than aggregate benchmark numbers.
