# CLAUDE.md — Project Context & Instructions

> This file provides full context about the thesis project. Any AI assistant (Claude, Copilot, etc.) should read this file first before helping with any code, architecture, or writing task.

> **Coding behavior rules:** @guidelines_claude.md
>
> **Detailed milestone log:** See [upgrade.md](upgrade.md) for granular history of multi-doc work, diagnostic findings, and the running execution log started 2026-05-11.

---

## PROJECT IDENTITY

**Title:** Beyond Retrieval: Optimizing Provenance and Faithfulness in Enterprise RAG
**Type:** Master's Thesis
**Author:** Yogaraja Adithya Somasundar
**Supervisor:** Prof. Dr. Iftikhar Ahmed
**Status:** In development

---

## WHAT IS THIS PROJECT

This is a master's thesis research project that investigates and compares three fundamentally different retrieval paradigms for RAG (Retrieval-Augmented Generation) systems. The project asks a deeper question than "how to build a RAG system" — it asks: when an AI system answers a question from documents, can we **prove** where the answer came from, **verify** whether it's faithful to the source, and **determine** which retrieval approach produces the most trustworthy results?

---

## WHAT WE ARE BUILDING

A RAG system with **three independent retrieval modes** operating over the same bounded enterprise document collection:

### Mode 1: Normal RAG (Vector RAG)
- Qdrant vector search + BM25 keyword search + Reciprocal Rank Fusion + Neural Reranker
- The standard approach: embed chunks, find similar ones, generate an answer
- Uses text-embedding-ada-002 for embeddings

### Mode 2: Graph RAG
- Neo4j knowledge graph
- Entities and relationships are extracted from documents and stored as a graph
- Retrieval works by traversing entity relationships rather than similarity matching
- Every node and edge carries provenance metadata (doc_name, page_number, section, text_span)

### Mode 3: PageIndex (Reasoning-Based RAG)
- A vectorless, reasoning-based approach from VectifyAI (https://github.com/VectifyAI/PageIndex)
- Builds a hierarchical tree index (like a smart table of contents) from documents
- The LLM reasons over the tree structure to navigate to the right sections
- No chunking, no embeddings, no vector database needed for retrieval
- Provides page numbers and paragraph info natively (verified with sample data)

### Shared Components (All Three Modes Use)
- Same LLM for generation: GPT-5
- Same provenance tracking system: maps every claim to document → page → section → exact text span
- Same citation faithfulness validator: Green/Yellow/Red grading
- Same evaluation framework and metrics

### UI
- Three buttons: Normal RAG / Graph RAG / PageIndex
- User can ask the same question and switch between modes to compare outputs
- Each answer shows: response text, cited sources with provenance, and G/Y/R grades
- Side-by-side comparison view for evaluation

### Bonus (Later): Agentic Layer
- Intelligent routing that automatically picks the best retrieval mode based on query type
- Self-correction: if Citation Validator returns RED, re-retrieve and regenerate
- Built AFTER the core system is complete and evaluated (weeks 11-12)

---

## END GOALS / OBJECTIVES

### Contribution 1: Exact Provenance Tracking
Every claim in every generated answer is traceable to the exact document, page number, section heading, and supporting text span with character offsets. Not "this came from document X" but "this came from page 5, section 4.2, characters 450-543."

### Contribution 2: Citation Faithfulness Classifier (Green/Yellow/Red)
Each citation is graded:
- 🟢 **GREEN** — Fully supported: claim is directly and completely backed by the cited source
- 🟡 **YELLOW** — Partially supported: claim is based on the source but contains scope changes, minor inaccuracies, or modifications (e.g., "1 in 23 children in the world" when source says "1 in 23 in the US")
- 🔴 **RED** — Unsupported / Hallucinated: claim has no basis in the cited source or contradicts it

Validated against a human-annotated ground truth subset (50-100 manually labeled pairs).

### Contribution 3: Ablation Study Across Retrieval Paradigms
Systematic head-to-head comparison of Vector RAG vs Graph RAG vs PageIndex across categorized query types (factual, relational, multi-hop reasoning, unanswerable). Includes:
- Faithfulness, relevancy, citation precision/recall
- Green/Yellow/Red rates
- Latency and token cost per mode
- Full-context-stuffing baseline
- Statistical significance tests
- Continuous faithfulness scores alongside discrete G/Y/R classes

### Contribution 4 (Bonus): Agentic Routing
Agent automatically selects the best retrieval mode based on query type. Built after core system.

---

## TECH STACK

| Component | Technology | Purpose |
|---|---|---|
| LLM | GPT-5.4 (Azure OpenAI) | Answer generation, citation validation (LLM-as-judge), PageIndex tree-routing + reasoning, entity extraction |
| Embedding Model | text-embedding-ada-002 (Azure OpenAI) | Vector embeddings for Normal RAG + Graph RAG chunk enrichment |
| RAG Framework | LlamaIndex | Pipeline orchestration, retrieval, built-in evaluators |
| Vector Store | Qdrant (Docker) | Dense semantic retrieval for Normal RAG |
| Knowledge Graph | Neo4j Community Edition (Docker) | Entity/relationship storage and traversal for Graph RAG |
| PageIndex | PageIndex open source (VectifyAI) | Hierarchical tree index + reasoning-based retrieval |
| Sparse Retrieval | BM25 (rank_bm25) | Keyword-based retrieval within Normal RAG |
| Reranker | Cross-encoder (sentence-transformers) | Neural reranking in Normal RAG |
| NLI Validator | DeBERTa (microsoft/deberta-large-mnli) | Secondary citation validation via NLI |
| Evaluation | RAGAS + custom metrics | Faithfulness, relevancy, citation P/R |
| Backend | FastAPI | REST API serving all three retrieval modes |
| Frontend | React | Demo UI with 3-mode comparison |
| PDF Processing | LlamaParse (pre-processed) → JSON | Primary data source: Faculty Handbook.json with page_number + bbox metadata |
| PDF Processing (PageIndex only) | PyMuPDF (fitz) | PageIndex reads PDF directly for tree building |
| Metadata Store | SQLite or PostgreSQL | Chunk metadata for provenance lookups |
| Logging | Custom JSON trace logger | Step-by-step trace per query |
| Language | Python 3.11+ | Core development |

---

## ARCHITECTURE OVERVIEW

### 5-Layer System

**Layer 1 — Ingestion Layer (Offline, runs once)**
```
Faculty Handbook.json (pre-processed by LlamaParse — SINGLE SOURCE OF TRUTH for provenance)
  ├── Document Loader (reads JSON) → Text Cleaning → Chunking Module → [feeds Normal RAG]
  ├── Entity Extractor (GPT-5, reads JSON) → [feeds Graph RAG / Neo4j]
  └── PageIndex Tree Builder (reads PDF directly via PyMuPDF) → [feeds PageIndex]
```

**Layer 2 — Embedding & Storage Layer**
```
Three parallel stores:
  ├── Qdrant Vector Store + BM25 Sparse Index (for Normal RAG)
  ├── Neo4j Knowledge Graph (for Graph RAG)
  └── PageIndex Tree Index JSON (for PageIndex)
  + Shared Metadata Store (SQLite) for provenance
```

**Layer 3 — Retrieval Pipeline (Runtime, per query)**
```
User Query → [UI selects mode] →
  ├── Normal RAG: Query Embedding → Dense + BM25 → Rank Fusion → Reranker → Context Assembly
  ├── Graph RAG: Query Entity Extraction → Graph Traversal (Cypher) → Context Assembly
  └── PageIndex: Tree Search (LLM Reasoning) → Page Content Retrieval → Context Assembly
All produce: Top-K Sources with metadata in [Source N] format
```

**Layer 4 — LLM Answer & Verification**
```
Context → GPT-5 Generation (with inline citations)
  → Provenance Mapper (claim → doc → page → section → text span → char offsets)
  → Citation Validator (GPT-5 Judge + DeBERTa NLI)
  → Green/Yellow/Red grade per citation
  → Evidence Alignment
  → Final Answer with Citations + Provenance + Grades
```

**Layer 5 — Evaluation Framework**
```
Experiment Manager (YAML configs) → Metrics Engine → Logging & Comparison Table
  + Trace Logger (captures every step per query with timing)
  + 12 ablation experiments
  + 100+ categorized test questions
```

---

## CRITICAL: DATA SOURCE & PROVENANCE BACKBONE

**The primary data source is `data/processed/Faculty Handbook.json`**, pre-processed by LlamaParse (external tool, run once offline). This JSON file is the **single source of truth** for all page number provenance in Normal RAG and Graph RAG.

### Faculty Handbook.json Structure
```json
{
  "pages": [
    {
      "page_number": 1,
      "page_width": 612,
      "page_height": 792,
      "success": true,
      "items": [
        {
          "type": "heading",
          "md": "## Section Title",
          "level": 2,
          "value": "Section Title",
          "bbox": {"x": 72, "y": 50, "w": 468, "h": 20, "confidence": 0.98}
        },
        {
          "type": "paragraph",
          "md": "Paragraph text...",
          "value": "Paragraph text...",
          "bbox": {"x": 72, "y": 80, "w": 468, "h": 60, "confidence": 0.95}
        }
      ]
    }
  ]
}
```
- **145 pages** total
- Each item carries: `type` (heading/paragraph), `md` (markdown), `value` (plain text), `bbox` (x, y, w, h, confidence)
- `page_number` is embedded in the page object — this is how provenance works

### Why This Matters
- **Normal RAG**: `document_loader.py` reads this JSON, not the PDF. Page numbers come directly from `page_number` in the JSON.
- **Graph RAG**: Entity extractor reads this JSON. All entities/relationships carry the `page_number` from the JSON.
- **PageIndex**: Reads the **PDF directly** using PyMuPDF for tree building. Page numbers come from PyMuPDF's own page numbering, which matches the JSON's numbering.
- **DO NOT** attempt to re-extract from PDF using PyMuPDF for Normal/Graph RAG — this would break provenance metadata quality compared to LlamaParse output.

### NLI Validator Status
The DeBERTa NLI validator (`nli_validator.py`) was planned but **skipped** — deemed redundant given GPT-5.4 citation validation (G/Y/R) already handles nuanced grading, and RAGAS covers faithfulness scoring. The file may exist as a stub but is not wired into the pipeline.

---

## KEY DESIGN DECISIONS & RATIONALE

### Why three retrieval modes?
Different query types perform best on different retrieval paradigms. The ablation study comparing Vector vs Graph vs Reasoning-based retrieval across query categories is a core thesis contribution — not just building a system.

### Why Qdrant over ChromaDB?
Metadata filtering at query time, distance metric flexibility, payload-based filtering combined with vector search in single operations, scoring transparency for ablation metrics. Best retrieval quality for the thesis.

### Why Neo4j?
Stores entities and relationships with source metadata attached to every node and edge. Provenance-native — every entity links back to exact chunk, page, and text span.

### Why PageIndex?
Reasoning-based retrieval that navigates document structure via LLM reasoning rather than similarity. Provenance is built-in (page numbers, section titles). Achieved 98.7% accuracy on FinanceBench. Already tested with sample data — confirmed page number and paragraph info output.

### Why LlamaIndex over LangChain?
Node-level metadata tracking out of the box (critical for provenance). Built-in evaluators (FaithfulnessEvaluator, RelevancyEvaluator). Modular pipeline makes ablation study easier.

### Why LLM-as-Judge + NLI for Citation Validation?
LLM-as-judge (GPT-5) handles nuanced partial matches (the Yellow class). NLI model (DeBERTa) provides fast, deterministic second opinion. Agreement between both increases confidence. Disagreements flag edge cases.

### Why 3 chunking strategies in Normal RAG?
Directly feeds the ablation study. Fixed-size (baseline), Semantic (embedding-based breakpoints), Hierarchical (respects document structure). Shows impact on provenance quality.

### Fair comparison controls
All three modes use: same test set, same documents, same LLM for generation, controlled context size (same token budget). Only variable is the retrieval method.

---

## EXAMINER-PROOFING (Built Into the Project)

These are potential examiner challenges and how the project addresses each:

| Examiner Question | How the Project Answers It |
|---|---|
| "Why three retrieval modes?" | Ablation results show different modes win for different query types |
| "Is the comparison fair?" | Same test set, same LLM, same token budget, only retrieval changes |
| "How do you validate the validator?" | Human-annotated ground truth (50-100 pairs), report P/R/F1 per class |
| "Why not just use long context window?" | Full-context-stuffing baseline included in ablation — shows cost, latency, context rot |
| "Test set too small?" | 100+ questions: 30 factual, 30 relational, 20 multi-hop, 10 unanswerable, 10 ambiguous |
| "What if all modes fail?" | "I don't know" detection, abstention rate tracked per mode |
| "PageIndex is slow/expensive?" | Latency + token cost tracked per mode, cost-performance tradeoff analysis |
| "Why 3 classes not continuous?" | Continuous 0-1 score computed alongside G/Y/R, correlation shown |
| "How is this different from RAGAS?" | RAGAS used as baseline, system adds text-span provenance + G/Y/R + multi-paradigm comparison |
| "Can results generalize?" | Limitations section in thesis, suggest future work on other domains |

---

## PROJECT FOLDER STRUCTURE

> **Note (2026-05-12):** The structure below is the original plan. Actual layout has diverged in a few places:
> - `src/` has **no `retrieval/` wrapper** — the three modes live directly at `src/normal_rag/`, `src/graph_rag/`, `src/pageindex_rag/`
> - `src/generation/`, `src/evaluation/`, `src/agentic/` — planned but not built; generation logic is currently embedded in each mode's `pipeline.py` and the `ask_*.py` CLIs
> - `src/storage/bm25_index.py`, `pageindex_store.py`, `metadata_store.py` — planned but not built (BM25 lives at `src/normal_rag/sparse_retriever.py` instead; PageIndex stores trees as JSON in `data/pageindex/`; metadata is in Qdrant payloads + Neo4j node properties, not a separate store)
> - `src/pipeline.py` — planned but not built (each mode wires its own)
> - **Root files not in the tree below**: `guidelines_claude.md`, `memory.md`, `to-do.md`, `upgrade.md`, `run_diagnostics.py`, plus the 5 CLI entry points (`ask*.py`, `ingest*.py`)

```
thesis-rag/
├── claude.md                        # THIS FILE — project context
├── README.md
├── requirements.txt
├── pyproject.toml
├── .env                             # API keys (OPENAI_API_KEY)
├── .gitignore
│
├── config/
│   ├── default.yaml                 # Default pipeline config
│   └── experiments/                 # Ablation experiment YAML configs
│       ├── normal_dense_only.yaml
│       ├── normal_dense_bm25.yaml
│       ├── normal_dense_bm25_fusion.yaml
│       ├── normal_dense_bm25_fusion_reranker.yaml
│       ├── normal_semantic_chunk.yaml
│       ├── normal_hierarchical_chunk.yaml
│       ├── graph_rag.yaml
│       ├── pageindex.yaml
│       ├── full_context_stuffing.yaml
│       ├── hybrid_normal_graph.yaml
│       ├── hybrid_normal_pageindex.yaml
│       └── agentic_routing.yaml
│
├── data/
│   ├── documents/                   # Raw PDFs
│   ├── processed/                   # Cleaned & chunked documents
│   ├── graph/                       # Extracted entities & relationships
│   ├── pageindex/                   # Generated tree index JSONs
│   └── test_set/                    # Benchmark QA pairs with ground truth
│       ├── test_questions.json      # 100+ categorized questions
│       └── human_annotations.json   # Human-labeled G/Y/R ground truth
│
├── src/
│   ├── __init__.py
│   ├── ingestion/
│   │   ├── __init__.py
│   │   ├── document_loader.py       # PyMuPDF PDF loader (page-level)
│   │   ├── text_cleaner.py          # Text cleaning & normalization
│   │   └── chunker.py               # Fixed, semantic, hierarchical chunking
│   │
│   ├── storage/
│   │   ├── __init__.py
│   │   ├── vector_store.py          # Qdrant operations
│   │   ├── bm25_index.py            # BM25 sparse index
│   │   ├── graph_store.py           # Neo4j operations
│   │   ├── pageindex_store.py       # PageIndex tree index management
│   │   └── metadata_store.py        # SQLite metadata for provenance
│   │
│   ├── embedding/
│   │   ├── __init__.py
│   │   └── embedder.py              # OpenAI ada-002 embedding
│   │
│   ├── retrieval/
│   │   ├── __init__.py
│   │   ├── normal_rag/
│   │   │   ├── __init__.py
│   │   │   ├── dense_retriever.py   # Qdrant similarity search
│   │   │   ├── sparse_retriever.py  # BM25 retrieval
│   │   │   ├── rank_fusion.py       # Reciprocal Rank Fusion
│   │   │   ├── reranker.py          # Cross-encoder neural reranker
│   │   │   └── pipeline.py          # Normal RAG full pipeline
│   │   │
│   │   ├── graph_rag/
│   │   │   ├── __init__.py
│   │   │   ├── entity_extractor.py  # GPT-5 entity extraction
│   │   │   ├── graph_retriever.py   # Neo4j graph traversal
│   │   │   └── pipeline.py          # Graph RAG full pipeline
│   │   │
│   │   ├── pageindex_rag/
│   │   │   ├── __init__.py
│   │   │   ├── tree_builder.py      # Build PageIndex tree from docs
│   │   │   ├── tree_retriever.py    # LLM reasoning over tree index
│   │   │   └── pipeline.py          # PageIndex full pipeline
│   │   │
│   │   └── context_assembler.py     # Shared: build numbered [Source N] format
│   │
│   ├── generation/
│   │   ├── __init__.py
│   │   ├── llm_generator.py         # GPT-5 answer generation
│   │   ├── prompt_templates.py      # All prompt templates
│   │   └── output_parser.py         # Parse structured LLM output
│   │
│   ├── validation/
│   │   ├── __init__.py
│   │   ├── provenance_mapper.py     # Map citations → exact source locations
│   │   ├── citation_validator.py    # GPT-5 judge for G/Y/R grading
│   │   ├── nli_validator.py         # DeBERTa NLI fallback validator
│   │   ├── continuous_scorer.py     # 0-1 continuous faithfulness score
│   │   └── evidence_aligner.py      # Attach provenance + grades to citations
│   │
│   ├── evaluation/
│   │   ├── __init__.py
│   │   ├── experiment_manager.py    # Run ablation experiments
│   │   ├── metrics.py               # All metric computations
│   │   ├── trace_logger.py          # Per-query step-by-step logging
│   │   └── comparison.py            # Generate comparison tables
│   │
│   ├── agentic/                     # BONUS — built last
│   │   ├── __init__.py
│   │   ├── query_analyzer.py        # Classify query type
│   │   ├── router.py                # Pick best retrieval mode
│   │   └── self_correction.py       # Re-retrieve on RED grades
│   │
│   └── pipeline.py                  # Main entry point — wires everything
│
├── api/
│   ├── __init__.py
│   ├── main.py                      # FastAPI app
│   ├── routes/
│   │   ├── query.py                 # POST /query (accepts mode: normal/graph/pageindex)
│   │   ├── experiments.py           # GET /experiments
│   │   └── logs.py                  # GET /logs/{query_id}
│   └── schemas.py                   # Pydantic models
│
├── frontend/                        # React frontend
│   ├── src/
│   │   ├── App.tsx
│   │   ├── components/
│   │   │   ├── QueryInput.tsx
│   │   │   ├── ModeSelector.tsx     # 3 buttons: Normal / Graph / PageIndex
│   │   │   ├── AnswerDisplay.tsx    # Color-coded citations (G/Y/R)
│   │   │   ├── ProvenanceViewer.tsx # Click-to-source viewer
│   │   │   ├── ComparisonView.tsx   # Side-by-side 3-mode comparison
│   │   │   ├── TraceLogViewer.tsx   # Step-by-step log
│   │   │   └── AblationDashboard.tsx
│   │   └── ...
│   └── package.json
│
├── notebooks/                       # Jupyter notebooks for exploration
│   ├── 01_document_exploration.ipynb
│   ├── 02_chunking_comparison.ipynb
│   ├── 03_normal_rag_testing.ipynb
│   ├── 04_graph_rag_testing.ipynb
│   ├── 05_pageindex_testing.ipynb
│   ├── 06_citation_validation.ipynb
│   └── 07_ablation_analysis.ipynb
│
├── tests/
│   ├── test_ingestion.py
│   ├── test_normal_rag.py
│   ├── test_graph_rag.py
│   ├── test_pageindex.py
│   ├── test_validation.py
│   └── test_pipeline.py
│
├── logs/                            # Trace logs per query (gitignored)
├── results/                         # Experiment results
│   ├── ablation_results.json
│   └── comparison_table.csv
│
└── docs/
    ├── architecture_diagram.png
    ├── eraser_io_prompt.txt
    └── thesis_notes.md
```

---

## ABLATION EXPERIMENTS

| # | Experiment | Mode | Components |
|---|---|---|---|
| 1 | Normal RAG — dense only | Normal | Dense retrieval only (baseline) |
| 2 | Normal RAG — dense + BM25 | Normal | Dense + BM25, no fusion |
| 3 | Normal RAG — dense + BM25 + fusion | Normal | Dense + BM25 + RRF |
| 4 | Normal RAG — full pipeline | Normal | Dense + BM25 + RRF + Reranker |
| 5 | Normal RAG — semantic chunking | Normal | Full pipeline + semantic chunks |
| 6 | Normal RAG — hierarchical chunking | Normal | Full pipeline + hierarchical chunks |
| 7 | Graph RAG | Graph | Neo4j entity/relationship traversal |
| 8 | PageIndex | PageIndex | Reasoning-based tree search |
| 9 | Full context stuffing | Baseline | Dump entire doc into GPT-5 context |
| 10 | Hybrid: Normal + Graph | Hybrid | Best Normal RAG config + Graph results fused |
| 11 | Hybrid: Normal + PageIndex | Hybrid | Best Normal RAG config + PageIndex results fused |
| 12 | Agentic routing (bonus) | Agent | Agent picks mode per query |

---

## EVALUATION METRICS

**Retrieval:** Hit Rate @k, MRR, NDCG @k
**Generation:** Faithfulness (RAGAS), Answer Relevancy (RAGAS), Citation Precision, Citation Recall
**Provenance:** Green Rate, Yellow Rate, Red Rate, Provenance Completeness
**Cost/Performance:** Latency (ms), Token cost, Total API cost per experiment
**Robustness:** Abstention rate (% unanswerable questions correctly refused)
**Validation:** Continuous 0-1 faithfulness score (correlation with G/Y/R classes)

---

## TEST DATASET

100+ questions, categorized:
- 30 factual (single-source)
- 30 relational (multi-source, entity relationships)
- 20 multi-hop reasoning (connecting info across sections/documents)
- 10 unanswerable (answer NOT in documents)
- 10 ambiguous (test uncertainty handling)

Each question has: ground truth answer + exact source locations + difficulty rating (easy/medium/hard)

---

## IMPORTANT CONVENTIONS

### Code Style
- Python 3.11+, type hints everywhere
- Pydantic models for all data structures
- Async where possible (FastAPI endpoints, batch operations)
- Every function has a docstring

### Metadata Must Never Be Lost
- Page numbers must be preserved from the very first step (Document Loader)
- Every chunk, node, and tree index entry must carry full provenance metadata
- If metadata is lost at any point, provenance tracking breaks — this is the backbone of the thesis

### Reproducibility
- All experiment configs versioned in git (config/experiments/)
- Test set versioned in git (data/test_set/)
- Random seeds set for any stochastic operations
- Results include exact config used

### Logging
- Every query produces a full JSON trace log
- Logs capture: timing, intermediate outputs, retrieval scores, LLM raw output, parsed citations, validation grades

---

## CURRENT SYSTEM STATUS (as of 2026-05-12)

> Granular history from 2026-05-11 onward is in [upgrade.md §13 — Execution Log](upgrade.md). The summary below captures the present state; refer to upgrade.md for *how* we got here.


### Infrastructure
- **Qdrant Cloud** (free tier): `faculty_handbook` collection, **655 points** total (Doc 1: 585 + Doc 2: 70). Payload indexes added on `doc_name` (keyword) and `page_number` (integer) for cross-doc filtering. May get SUSPENDED after inactivity — reactivate at cloud.qdrant.io dashboard.
- **Neo4j**: Local Windows service (NOT Docker). At `127.0.0.1:7687`. Active database: **`thesis-multidoc`** (4,883 entities, 5,082 relationships across 2 docs, all extracted with the doc-aware prompt). Older single-doc `thesis123` DB preserved as a "Faculty-Handbook-only, original prompt" baseline. Start via Windows Services if stopped.
- **Python environment**: `.venv` at project root using Python 3.12.3. Always use `.venv/Scripts/uvicorn` (not system uvicorn).
- **API server**: `uvicorn api.main:app --reload --port 8000 --reload-dir api --reload-dir src`
- **Frontend**: Vite + React at `localhost:5173`

### All 3 RAG Modes: Working End-to-End
- **Normal RAG**: ~4s retrieval + generation. RAGAS runs in background (up to 120s timeout).
- **Graph RAG**: ~4s (fastest — no embedding/reranking overhead). Token tracking now fixed.
- **PageIndex**: ~6s (multiple GPT tree-traversal LLM calls).

### RAGAS Evaluation
- Runs as a **background task** — does not block the answer response.
- Has a **120s hard timeout** (`RAGAS_TIMEOUT_SECONDS` env var, default 120) via `ThreadPoolExecutor`. If RAGAS hangs past 120s it logs `[RAGAS TIMEOUT]` and returns 0.0 scores instead of hanging forever.
- `src/validation/ragas_evaluator.py` — inner `_run_ragas()` runs in thread, outer `evaluate_answer()` wraps with timeout.

### What Has Been Built & Fixed (session 2026-04-14)

#### Backend fixes
- **RAGAS timeout guard** (`src/validation/ragas_evaluator.py`): wrapped `evaluate()` in a thread with 120s timeout — no more infinite hangs.
- **Graph RAG — Cypher search** (`src/graph_rag/graph_store.py`): keyword search now matches `e.text_span` in addition to `e.name`. Previously only entity names were searched, so queries about facts/attributes always returned wrong entities.
- **Graph RAG — context formatting bug** (`src/graph_rag/graph_retriever.py`): `_build_context()` was joining every individual line with `\n---\n` instead of joining source blocks. LLM was seeing garbled context. Fixed to join lines within a source with `\n`, and sources with `\n\n---\n\n`.
- **Graph RAG — chunk enrichment** (`src/graph_rag/graph_retriever.py`): `_enrich_with_chunks()` was picking only ONE chunk per entity page. Now concatenates ALL matching chunks from the page — LLM sees full page content.
- **Graph RAG — system prompt** (`src/graph_rag/pipeline.py`): removed "Be concise". Now says "Extract and present ALL relevant details — do not summarise away useful information."
- **Graph RAG — token tracking** (`src/graph_rag/pipeline.py`): `GraphRAGResult` now has `llm_calls`, `prompt_tokens`, `completion_tokens` fields. `response.usage` is captured after each LLM call. Compare view previously showed 0 for all Graph RAG token metrics.

#### Frontend fixes
- **Faithfulness & Provenance tab** (`frontend/src/components/FaithfulnessView.tsx`, `frontend/src/App.tsx`): now accumulates ALL evaluations as a scrollable history. Newest entry at top, older ones pushed down with "EARLIER RESULT" divider. **Clear All** button in top bar. Previously only showed the single latest query.
- **`EvalEntry` type** (`frontend/src/types.ts`): new interface for a single evaluation entry in the history list.
- **`[Source N]` citations now clickable** (`frontend/src/components/ChatMessage.tsx`): clicking a `[Source N]` badge in the answer text expands the source list and scrolls to + highlights that specific source card for 2 seconds. Clicking the same source again collapses the list.
- **Markdown rendering** (`frontend/src/components/ChatMessage.tsx`): `*italic*`, `# / ## / ###` headings, and `- bullet` lines now properly rendered. Previously only `**bold**` worked.
- **Source cards in chat bubble** (`frontend/src/components/ChatMessage.tsx`): source cards now shown inline below the answer (collapsed by default, toggle with "▼ N Sources"). Each card expands on click to show full text.
- **Compare button fix** (`frontend/src/components/ChatView.tsx`): `onCompareAll` was declared in the TypeScript type but missing from the props destructuring — button was silently doing nothing. Fixed.

### Graph RAG — Known Limitations (thesis findings, not bugs)
- **Factual attribute queries fail** (e.g. "How many hours does AAPD operate?"): AAPD was never extracted as an entity during ingestion. Graph RAG can only answer from what's in its entity/relationship graph.
- **"What does Policy X say?" queries return thin answers**: policy body text is not captured as graph relationships — only headings/entities are. Normal RAG and PageIndex outperform on these.
- **This is expected and valuable**: Graph RAG excels at relational queries ("Who approves sabbatical?"). The per-query-type performance difference is a core ablation study finding.

### How Each Compare View Metric Is Calculated
- **Latency**: wall-clock time from API request receipt to answer ready (retrieval + generation only, not RAGAS).
- **LLM Calls**: Normal RAG = 1, Graph RAG = 1, PageIndex = 2 (tree traversal + generation).
- **Prompt/Output Tokens**: read from `response.usage` returned by Azure OpenAI.
- **Est. Cost**: `(prompt_tokens/1000 × $0.005) + (completion_tokens/1000 × $0.015)` — hardcoded GPT rates in `api/routes/query.py`.
- **Faithfulness (RAGAS)**: extracts atomic claims from answer → checks each claim against context via LLM → score = supported_claims / total_claims.
- **Answer Relevancy (RAGAS)**: generates reverse questions from answer → embeds them → cosine similarity with original question.
- **Green/Yellow/Red**: one LLM call in `src/validation/citation_validator.py` — judges each `[Source N]` citation: GREEN = fully supported, YELLOW = partially/overgeneralised, RED = hallucinated or contradicted.

### Pending Tasks (in priority order)

#### MUST DO — Core Thesis
1. **Test Dataset** (`data/test_set/test_questions.json`)
   - 100+ categorized questions with ground truth answers
   - 30 factual, 30 relational, 20 multi-hop, 10 unanswerable, 10 ambiguous
   - Each question: ground truth answer + exact source locations + difficulty (easy/medium/hard)

2. **Human Annotations** (`data/test_set/human_annotations.json`)
   - 50–100 manually labeled G/Y/R citation pairs
   - Used to validate the citation validator itself — report Precision/Recall/F1 per class
   - Examiners will ask: "How do you validate the validator?"

3. **Ablation Experiments** (12 configs in `config/experiments/`)
   - Exp 1–6: Normal RAG variants (dense only → full pipeline → semantic/hierarchical chunking)
   - Exp 7: Graph RAG
   - Exp 8: PageIndex
   - Exp 9: Full context stuffing (baseline)
   - Exp 10–11: Hybrid modes (Normal+Graph, Normal+PageIndex)
   - Exp 12: Agentic routing (bonus)
   - Output: `results/ablation_results.json` + `results/comparison_table.csv`

4. **Results & Analysis**
   - Statistical significance tests across modes
   - Per-query-type breakdown (factual vs relational vs multi-hop vs unanswerable)
   - Latency + token cost tradeoff analysis per mode
   - Green/Yellow/Red rate comparison across all modes

#### SHOULD DO — Thesis Quality
5. **Trace Logger** (`src/evaluation/trace_logger.py`)
   - Every query must produce a full JSON trace log in `logs/`
   - Captures: timing per step, retrieval scores, LLM raw output, parsed citations, validation grades
   - Professor specifically requested this ("logging — what the model did, the steps")

6. **Continuous Faithfulness Score** (`src/validation/continuous_scorer.py`)
   - 0–1 continuous score alongside discrete G/Y/R classes
   - Show correlation between continuous score and G/Y/R
   - Answers examiner question: "Why 3 classes and not continuous?"

7. **Abstention Rate Tracking**
   - Track % of unanswerable questions correctly refused per mode
   - "I don't know" detection — answers examiner: "What if all modes fail?"

#### NICE TO HAVE — Bonus
8. **Agentic Routing** (`src/agentic/`)
   - Agent classifies query type → picks best retrieval mode automatically
   - Self-correction: if citation validator returns RED, re-retrieve and regenerate
   - Build LAST, after core system is fully evaluated

9. **Multi-document Support** — ⏳ **IN PROGRESS** (see [upgrade.md](upgrade.md) for full trail)
   - **Done**: Doc 1 (Faculty Handbook, 145 pages) + Doc 2 (Export Control Policy, 25 pages) ingested across all 3 modes
   - **Done**: all 3 modes now multi-doc-aware (Qdrant doc-filtered retrieval, Graph RAG doc-aware chunk enrichment, PageIndex multi-tree LLM routing)
   - **Done**: 6 paradigm-level multi-doc failure modes characterized via diagnostic queries — 2 fixed, 4 documented as thesis findings
   - **Next milestones**: Doc 3 ingestion → doc catalog at 5 docs → cross-doc conflict detection (Decision B) → 10-doc target
   - **Direction-changing input from professor (2026-05-11)**: corpus must be 5–10 docs from same institution; query categories should be hypotheses, not just metadata

#### THESIS WRITING
10. **Chapters to Write**
    - Related Work (use the literature search prompt — compare Normal RAG vs Graph RAG vs PageIndex empirically)
    - Methodology (system architecture, design decisions, why each tech choice)
    - Implementation (what was built, how each component works)
    - Evaluation (ablation results, per-query-type analysis, cost/latency tradeoffs)
    - Conclusion + Limitations + Future Work

**Critical path:** Test Dataset → Ablation Runs → Results Analysis → Thesis Writing

---

## PROFESSOR'S SPECIFIC REQUESTS

These came directly from Prof. Dr. Iftikhar Ahmed and must be addressed:

1. **Exact provenance** — not only document, but page number and ideally the exact text ✅ Contribution #1
2. **Citation validation with 3 classes** — Green (correct), Yellow (partially correct), Red (wrong) ✅ Contribution #2
3. **Logging** — what the model did, the steps, how it arrived at conclusion ✅ Trace Logger
4. **Ablation study** — systematic component comparison ✅ Contribution #3

---

## REFERENCES

- PageIndex: https://github.com/VectifyAI/PageIndex
- PageIndex blog: https://pageindex.ai/blog/pageindex-intro
- LlamaIndex docs: https://docs.llamaindex.ai/
- Qdrant docs: https://qdrant.tech/documentation/
- Neo4j docs: https://neo4j.com/docs/
- RAGAS: https://docs.ragas.io/
- DeBERTa NLI: https://huggingface.co/microsoft/deberta-large-mnli

---

## QUICK START

```bash
# Clone and setup
git clone <repo_url>
cd thesis-rag
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Environment
cp .env.example .env
# Add OPENAI_API_KEY to .env

# Start infrastructure
docker run -d -p 6333:6333 qdrant/qdrant
docker run -d -p 7474:7474 -p 7687:7687 --env NEO4J_AUTH=neo4j/password neo4j:community

# Run ingestion (feeds all 3 stores)
python -m src.ingestion.document_loader --input data/documents/

# Run the API
uvicorn api.main:app --reload --port 8000

# Run experiments
python -m src.evaluation.experiment_manager --config config/experiments/pageindex.yaml

# Run tests
pytest tests/ -v
```
