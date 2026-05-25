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
| Graph RAG end-to-end | ✅ Working, four-pillar vectorless stack (BM25 + PPR + chunk-direct + observability) |
| PageIndex end-to-end | ✅ Working, multi-tree LLM routing for multi-doc |
| Citation Validator (G/Y/R) | ✅ Working (GPT-5.4 as judge) |
| RAGAS evaluation | ✅ Async background task with 120 s timeout |
| React comparison UI | ✅ Three-mode side-by-side, faithfulness panel, clickable provenance |
| Document corpus | ✅ **12 docs ingested across all 3 modes** (Faculty Handbook 145p + 11 SPGs and reports) |
| 14-question pilot harness | ✅ Graph RAG reads cleanly: 11/14 answered, 2/2 unanswerable correctly refused, 0 unexpected abstentions |
| 100+ question test set | ⏳ Scale-up in progress |
| Human-annotated G/Y/R pairs (50–100) | ⏳ Pending |
| 12-experiment ablation across paradigms | ⏳ Pending |
| Continuous faithfulness scorer (0–1 alongside G/Y/R) | ⏳ Pending |
| Agentic routing layer (bonus) | ⏳ Pending |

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

### Pilot evaluation

After ingestion, run the 14-question Graph RAG pilot end-to-end:

```bash
python _full_pilot_test_graph.py
```

Outputs per-question latency, abstention, source-doc distribution, and a JSON results file at `data/test_set/_pilot_graphrag_pillar1_results.json`. The abstention detector uses a two-condition rule (opens-with-refusal OR no `[Source N]` citation) to avoid false positives on partial-answer phrasing.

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
└── _full_pilot_test_graph.py                  14-question Graph RAG pilot harness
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
| [`mdfiles/03-findings/2026-05-25_pillar-1-bm25-implemented-verified.md`](mdfiles/03-findings/2026-05-25_pillar-1-bm25-implemented-verified.md) | Centrepiece finding — the four-pillar Graph RAG stack, end-to-end |
| [`docs/data_flow.md`](docs/data_flow.md) | ASCII diagram of end-to-end data flow with all layers |
| [`to-do.md`](to-do.md) | Open task list across thesis phases |
| [`guidelines_claude.md`](guidelines_claude.md) | Coding behaviour rules (relevant for contributors) |

---

## Roadmap

1. **Scale the test set 14 → 100+ questions** across the seven query archetypes (factual, definitional, relational, multi-hop, cross-doc, negation-scope, unanswerable) with ground truth + exact source locations
2. **Human-annotated G/Y/R pairs** (50–100) to validate the citation classifier itself — answers the *"how do you validate the validator?"* question
3. **Run the 12-experiment ablation** across all three paradigms + full-context baseline + planned hybrids
4. **Continuous faithfulness scorer** alongside the discrete G/Y/R classes — answers *"why three classes not continuous?"*
5. **Cross-document conflict detection** — surface contradictions when sources span multiple docs (a thesis differentiator)
6. **Agentic routing layer** — auto-select retrieval paradigm per query type (bonus, after core evaluation)
7. **Hybrid retriever revisit** (Pillar 7, currently deferred) — only if pilot scale-up reveals a question class no single paradigm answers cleanly

---

## License

This is a master's thesis research project. Code is released under the MIT License — see [`LICENSE`](LICENSE) if present. Document corpus excluded from the repository (institutional policy texts).

---

## Author and supervision

**Author:** Yogaraja Adithya Somasundar
**Supervisor:** Prof. Dr. Iftikhar Ahmed

The framing of this project: not building yet another RAG demo, but producing a defensible, paradigm-aware framework for choosing retrieval strategies based on the kind of question being asked — grounded in empirical evidence rather than aggregate benchmark numbers.
