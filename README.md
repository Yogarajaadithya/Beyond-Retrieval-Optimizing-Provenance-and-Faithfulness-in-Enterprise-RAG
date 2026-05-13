# Beyond Retrieval: Optimizing Provenance and Faithfulness in Enterprise RAG

> A master's thesis exploring whether AI systems can **prove where their answers come from**, **verify that answers are faithful to source documents**, and **determine which retrieval paradigm produces the most trustworthy results.**

A multi-paradigm Retrieval-Augmented Generation system that compares **Vector RAG**, **Graph RAG**, and **PageIndex** (vectorless, reasoning-based retrieval) side-by-side on the same enterprise document corpus — with character-level provenance, three-class citation grading, and per-query-type ablation.

---

## What this project asks

Standard RAG returns an answer with a source. But that source is often a chunk ID — useless for verification. This project asks deeper questions:

- Can we trace every claim in an answer to an **exact page, section, and character offset** in the source document?
- Can we **grade citations** as fully supported (Green), partially supported (Yellow), or hallucinated (Red), and validate that grading against human judgement?
- Which **retrieval paradigm** — dense vector search, knowledge graph traversal, or LLM tree-reasoning — produces the most trustworthy results, and for which kinds of questions?

The system is built so all three paradigms can be compared under controlled conditions: same documents, same generator LLM, same context budget. Only the retrieval method changes.

---

## What you get

| Contribution | What it means |
|---|---|
| **Exact provenance** | Every claim traceable to `doc_name → page → section → char_start:char_end` — not "this came from document X" but "page 5, section 4.2, characters 450–543" |
| **Three-class citation faithfulness** | GREEN = fully supported / YELLOW = partial (scope shift, minor inaccuracy) / RED = hallucinated or contradicted. Validated against human-labeled ground truth. |
| **Multi-paradigm ablation** | Vector vs Graph vs PageIndex compared on the same corpus across query archetypes (factual, relational, multi-hop, unanswerable, cross-doc) |
| **Documented failure modes** | Each paradigm has a characteristic multi-doc failure pattern — captured as empirical findings rather than hidden behind "we built a system" |

---

## The three retrieval modes

| Mode | How it retrieves | Strengths | Documented weaknesses |
|---|---|---|---|
| **Normal RAG (Vector)** | Qdrant dense embeddings + BM25 sparse + Reciprocal Rank Fusion + cross-encoder reranker + per-doc diversification | Local fact lookups, definitional queries | Reranker can over-focus on doc-specific keywords without diversity guard |
| **Graph RAG** | GPT extracts entities/relationships → Neo4j; retrieval by keyword + 2-hop traversal + Qdrant chunk enrichment | Relational queries ("Who approves X?"), entity-anchored reasoning | Keyword brittleness; provenance collapse on entities shared across documents (paradigm-level limitation, documented as thesis finding) |
| **PageIndex** | LLM builds a hierarchical TOC tree per document, then reasons over tree structure to navigate to relevant pages | Multi-hop synthesis, structure-aware retrieval, no embedding needed | Tree-walk scales with tree size (large docs are slow); doc-level routing can miss tangential content |

All three modes use the same GPT-5.4 (Azure OpenAI) for answer generation, share the same provenance schema, and run through the same citation faithfulness validator.

---

## Architecture at a glance

```
LlamaParse JSON      PDF
       │              │
       ▼              ▼
  Document Loader   PageIndex Tree Builder (PyMuPDF + GPT)
       │              │
       ├──→ Chunker (4 strategies: fixed / section / hierarchical / semantic)
       │
       ▼
  ┌────────────────────────────────────────────────────┐
  │  Qdrant  ●  BM25  ●  Neo4j  ●  PageIndex trees (JSON)   │
  └────────────────────────────────────────────────────┘
       │              │              │
       ▼              ▼              ▼
  Normal RAG     Graph RAG      PageIndex
       │              │              │
       └──────────────┴──────────────┘
                      │
                      ▼
            GPT-5.4 generates answer with [Source N] citations
                      │
                      ├──→ Provenance Mapper (page, section, char offsets)
                      ├──→ Citation Validator (G/Y/R grading)
                      └──→ RAGAS faithfulness + answer relevancy
```

Full ASCII data flow with all layers and per-mode pipelines: [`docs/data_flow.md`](docs/data_flow.md)

---

## Quick start

### Prerequisites

- Python 3.12+
- Node.js 18+ (for the React UI)
- A [Qdrant Cloud](https://cloud.qdrant.io) account (free tier is sufficient)
- A local [Neo4j](https://neo4j.com/download/) instance (Community edition or Neo4j Desktop)
- Azure OpenAI access with deployments for an embedding model (`text-embedding-ada-002`) and a chat model (GPT-5.4 or equivalent)

### Setup

```bash
# Clone
git clone <your-repo-url>
cd thesis-rag

# Python environment
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt

# Environment variables
cp .env.example .env
# Fill in Qdrant URL/API key, Azure OpenAI keys, Neo4j password — see .env.example for all required vars
```

### Ingest a document

Documents need to be pre-processed by [LlamaParse](https://www.llamaindex.ai/llamaparse) into JSON, then placed alongside the original PDF under `data/documents/Doc_N/`.

```bash
# Normal RAG (Qdrant chunks + BM25)
python ingest.py --input "data/documents/Doc_1/Your Document.json"

# Graph RAG (Neo4j entities + relationships)
python ingest_graph.py \
  --input "data/documents/Doc_1/Your Document.json" \
  --doc-context "Short description of this document's domain" \
  --yes

# PageIndex (build hierarchical tree from PDF directly)
python -m src.pageindex_rag.tree_builder \
  --pdf "data/documents/Doc_1/Your Document.pdf"
```

### Ask questions

Each mode has a standalone CLI:

```bash
python ask.py            # Normal RAG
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

### Run multi-doc diagnostics

After ingesting 2+ documents, run the diagnostic suite to characterize multi-doc behavior across all three modes:

```bash
python run_diagnostics.py
```

This runs four query archetypes (doc-2-only fact, shared entity, cross-doc synthesis, conflict probe) through all three retrieval modes and reports the per-doc breakdown of retrieved sources.

---

## Project structure

```
.
├── README.md               This file
├── CLAUDE.md               Long-term project context — current state + tech stack
├── guidelines_claude.md    Coding behavior rules (think, simplify, surgical, goal-driven)
├── upgrade.md              Detailed execution log of multi-doc upgrade work
├── memory.md               Quick reference for non-obvious decisions & infrastructure notes
├── to-do.md                Open task list
│
├── .env.example            Template for required environment variables
├── requirements.txt        Python dependencies
│
├── src/
│   ├── ingestion/          Document loader, text cleaner, chunker (4 strategies)
│   ├── embedding/          Azure OpenAI ada-002 wrapper
│   ├── storage/            Qdrant vector store
│   ├── normal_rag/         Dense + BM25 + RRF + reranker + per-doc diversification
│   ├── graph_rag/          Entity extractor, Neo4j store, keyword-based retriever
│   ├── pageindex_rag/      Hierarchical tree builder, LLM tree-walk retriever, multi-tree router
│   └── validation/         Citation validator (G/Y/R), RAGAS evaluator
│
├── api/                    FastAPI backend exposing all three modes
├── frontend/               Vite + React UI for side-by-side comparison
├── config/                 YAML configs (ablation experiment definitions go here)
├── data/
│   ├── documents/          PDFs + LlamaParse JSON outputs (gitignored)
│   ├── pageindex/          Cached hierarchical trees (gitignored)
│   ├── processed/          Chunk inspection artifacts (gitignored)
│   └── test_set/           Benchmark questions + human annotations (planned)
├── docs/                   Architecture diagrams, PageIndex reference notebooks
│
├── ask.py / ask_graph.py / ask_pageindex.py   Per-mode interactive CLIs
├── ingest.py / ingest_graph.py                Per-mode ingestion CLIs
└── run_diagnostics.py                         Multi-doc diagnostic harness
```

---

## Current status

| Component | State |
|---|---|
| Normal RAG end-to-end | Working, multi-doc aware, per-doc diversification |
| Graph RAG end-to-end | Working, multi-doc aware, doc-filtered chunk enrichment |
| PageIndex end-to-end | Working, multi-tree LLM routing for multi-doc |
| Citation Validator (G/Y/R) | Working (GPT-5.4 as judge) |
| RAGAS evaluation | Working, runs as async background task with 120s timeout |
| React comparison UI | Working — three-mode side-by-side, faithfulness panel, clickable provenance |
| Document corpus | 2 docs ingested (Faculty Handbook 145 pages, Export Control Policy 25 pages) — scaling toward 10 |
| Diagnostic suite | 4 query archetypes × 3 modes; 6 paradigm-level failure modes characterized |
| Test dataset (100+ Qs) | Pending |
| Human-annotated ground truth (50–100 G/Y/R pairs) | Pending |
| Ablation study (12 configs) | Pending |
| Cross-doc conflict detection | Pending (thesis differentiator) |
| Agentic routing (bonus) | Pending |

See [`upgrade.md`](upgrade.md) for the granular execution log of multi-doc work, including the six paradigm-level failure modes the diagnostic suite has surfaced so far.

---

## Tech stack

| Layer | Technology |
|---|---|
| LLM (generation, citation judge, entity extraction, PageIndex reasoning) | GPT-5.4 via Azure OpenAI |
| Embeddings | `text-embedding-ada-002` via Azure OpenAI |
| Vector store | Qdrant Cloud (free tier) |
| Knowledge graph | Neo4j Community Edition (local Windows service) |
| Hierarchical retrieval | [PageIndex](https://github.com/VectifyAI/PageIndex) by VectifyAI |
| Sparse retrieval | BM25 (`rank_bm25`) |
| Reranker | Cross-encoder `ms-marco-MiniLM-L-6-v2` (`sentence-transformers`) |
| RAG framework | LlamaIndex |
| PDF ingestion (primary) | LlamaParse (offline, single source of truth for page-level provenance) |
| PDF ingestion (PageIndex only) | PyMuPDF |
| Faithfulness eval | RAGAS + custom G/Y/R validator |
| API | FastAPI |
| UI | Vite + React + TypeScript |
| Language | Python 3.12+ |

---

## Documentation map

| File | When to read it |
|---|---|
| [`CLAUDE.md`](CLAUDE.md) | Full project context — design decisions, tech-choice rationale, current state, pending tasks |
| [`upgrade.md`](upgrade.md) | Granular execution log of the multi-document upgrade — what was tried, what failed, what was decided |
| [`docs/data_flow.md`](docs/data_flow.md) | ASCII diagram of end-to-end data flow with all layers and per-mode pipelines |
| [`memory.md`](memory.md) | Non-obvious decisions, infrastructure notes, gotchas |
| [`to-do.md`](to-do.md) | Open task list across thesis phases |
| [`guidelines_claude.md`](guidelines_claude.md) | Coding behavior rules (relevant when contributing) |

---

## Roadmap

In rough priority order:

1. Build the test dataset (100+ categorized questions with ground truth + exact source locations)
2. Author human-annotated G/Y/R pairs for validating the citation classifier
3. Run the 12-experiment ablation across all three paradigms and a full-context baseline
4. Implement cross-document conflict detection — the thesis differentiator
5. Scale corpus toward 10 documents (currently at 2)
6. Replicate one finding on a public benchmark (MultiHop-RAG, FinanceBench, or CRAG) for generalizability
7. Build the agentic routing layer (auto-select retrieval mode per query)
8. Trace logger for per-query reproducibility

---

## Author and context

**Author:** Yogaraja Adithya Somasundar
**Supervisor:** Prof. Dr. Iftikhar Ahmed
**Status:** In development (master's thesis)

The project is framed around a single research mission: not building yet another RAG demo, but producing a defensible, paradigm-aware framework for choosing retrieval strategies based on the kind of question being asked — grounded in empirical evidence rather than aggregate metrics.
