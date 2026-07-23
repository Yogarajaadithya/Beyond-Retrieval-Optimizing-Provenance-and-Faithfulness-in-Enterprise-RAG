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

## CURRENT SYSTEM STATUS (as of 2026-07-23)

> Granular history from 2026-05-11 onward is in [upgrade.md §13 — Execution Log](upgrade.md). The summary below captures the present state; refer to upgrade.md for *how* we got here.
>
> ⚠️ **MODEL SWITCH (2026-07-14): gpt-5.4 was RETIRED by Azure (404). Now running gpt-5.1** — served by the confusingly-named deployment `gpt-4o` on the `assistant-genai` resource (set `AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o`). **Every thesis number to date was produced on gpt-5.4 and is now unreproducible** — decision: keep them, note the retirement in Limitations; any NEW eval runs on gpt-5.1 get their own clearly-labelled tables and are never merged with gpt-5.4 numbers. Also fixed the same day: **streaming Graph mode ignored the corpus param** (`query.py:478` — chat-UI Nestlé+Graph silently hit corpus 1); now passes `request.corpus`. See memory [[project-azure-model-switch-20260714]].
>
> Latest centrepiece: **CHUNKER INGESTION BUG found + fixed → corpus-2 ranking flips to Normal; structure-dependence de-confounded** (2026-07-23). Root-causing the 2026-07-22 erratum, found the Chunker read only LlamaParse `item.value` and **silently dropped items whose text is in `md` — 12% of corpus-2 items / 55k chars (79 lists, 6 tables) and 16% of corpus-1 items / 151k chars (184 lists, 15 tables)**; in policy docs bulleted lists are where obligations live. PageIndex was unaffected (reads PDF directly), so the 3-mode comparison had been asymmetric. Fixed with an `md`-fallback (`item_text()`/`strip_markdown()`); re-ingested corpus 2 into **NEW stores** (`nestle_corpus2_fixed` 417 chunks + Neo4j `corpus2fixed` 2073 entities; published stores untouched). Corpus-2 evidence coverage **76%→97%**. A `top_k` sweep set the operating point at **k=15** (plateau; two-anchor questions only get both facts in-context at higher k). **FAIR fixed-index/k=15 corpus-2 table (gpt-5.1): Normal 55→72, PageIndex 60→66, Graph 54→58** — accuracy AND faithfulness rose together (RED ≤0.7%, zero prompt changes), and the **ranking FLIPS so Normal RAG clearly wins corpus 2** (the earlier PageIndex-on-top was a bug artifact). The **multi-hop synthesis ceiling survives full evidence** → confirmed a genuine compositional-reasoning limit (deep-research: the "compositionality gap"). ALSO 2026-07-23: **corpus-1 v2 re-run on gpt-5.1, model-controlled** (same set/index/k=5, only model changes) → Normal 77→79, Graph 78→77, PageIndex 91→84 (barely moves; PageIndex −7 from more abstention). Combined, this gives a **same-model cross-corpus comparison — PageIndex tops corpus 1 (84), Normal tops corpus 2 (72) — so the structure-dependence flip survives the model confound**, the single strongest thesis result. Two code bugs fixed (chunker md-drop; PageIndex `docs_root` default `data/documents`→`data/document1`). See [[2026-07-23_corpus2-ingestion-bug-and-retrieval-fix]] + [[2026-07-23_corpus1-gpt51-model-controlled-eval]] + [[2026-07-23_two-ingestion-and-pageindex-bugs]].
>
> Prior centrepiece: **Corpus-2 v2 stress eval (fresh 100-Q, gpt-5.1)** (2026-07-18). Built a SECOND fully-independent corpus-2 benchmark (100 Q, zero overlap, no front-matter trivia, all verified) and re-ran all 3 modes on gpt-5.1. **PageIndex 60 / Normal 55 / Graph 54**. ⚠️ **The original over-abstention explanation is RETRACTED (2026-07-22)** — it was inferred from *page-level* Hit@5, which does not establish that the *chunk* given to the model held the fact. A chunk-level check shows **only 11 of 83 answerable refusals had the gold text in context; 72 of 83 were CORRECT refusals**. The real bottleneck is **retrieval precision (right page, wrong chunk)**, not abstention; the corollary *"prompt-based abstention control is not model-portable"* is withdrawn. See [[2026-07-22_errata-retrieval-metric-and-overabstention]]. **Robust reproductions on a fresh set + new model**: PageIndex cross-doc collapse (**1/11**, its worst type again) and the synthesis ceiling (multi-hop 2/1/2). Honesty point: the first corpus-2 "Normal 84 wins" headline was partly propped up by the trivia questions; strip them out and the three converge — the *structure-dependence* conclusion is the robust one. Kept as a labelled gpt-5.1 table, NOT merged with gpt-5.4. See [[2026-07-18_corpus2-v2-stress-eval-gpt51]].
>
> Same day: **Corpus-2 ablation (14 configs, gpt-5.1)** — replicated the corpus-1 ablation battery for corpus 2 (made `experiment_manager.py` corpus-aware via `--corpus`/`--test`/`--out`; corpus 1 unchanged by default). 1,400 Q, **0 errors**. **Four structure-dependence reversals (C2/C1)**: PageIndex depth ladder **FLAT** (64≈61≈63 vs monotone 83<88<91 — degenerate trees); Normal ladder **INVERTS** (bm25-only 62 > dense 49, opposite of C1's 12 vs 73); **full_context WINS C2 (72, top)** vs near-worst C1 (56) — long-context is corpus-size-dependent; Graph **chunk-direct load-bearing on both** (28→55 / 27→67). Over-abstention compresses everything 49–64; lead with relative reversals. See [[2026-07-21_corpus2-ablation-gpt51]] (which also holds the corpus-2 **significance** + **cost/latency** sections: no paradigm sig. beats another; bm25>dense sig p=0.007; full-context sig. beats Normal/Graph p<0.001; chunk-direct the one sig. Graph pillar; type-router 68 at −43% cost).
>
> **2026-07-22 — CORPUS-2 PARITY COMPLETE**: human annotation (Prof Rec 2) done for corpus 2 — 300 correctness + 119 stratified citation items graded blind. **gpt-5.1 judge validated: correctness 93.7% (F1 CORRECT 0.966 / INCORRECT 0.965 / PARTIAL 0.558), citation 85.8% population-adjusted (GREEN 91.7% / YELLOW 57.4% / RED 100% 22/22)** — essentially identical to corpus 1's gpt-5.4 numbers (94.3% / 88.9%), which **CLOSES the model-retirement gap**: both judges are now independently human-validated across two corpora and two models. (The "52.1% LLM-citation-judge vs human" figure is confounded — different evidence + stratified on verifier — and excluded from the headline, exactly as corpus 1 excluded its 50.4%.) See [[2026-07-22_corpus2-human-annotation-gpt51]]. **Remaining technical work**: corpus-1 gpt-5.1 re-run (recommend staged — 3-mode eval first) + 2nd-annotator Kappa (outstanding on both corpora).
>
> Prior centrepiece: **Corpus-switch UI + BM25/Graph retrieval fixes** (2026-07-08). Added a demo **CORPUS toggle** (U-M / Nestlé) routing all 3 modes to per-corpus isolated stores; verified all 6 combos. Fixed two bugs found while testing corpus 2: (1) **BM25 per-corpus** — the shared chunks file was overwritten per-doc so corpus-2 Normal RAG had been running BM25 over only 12 chunks; rebuilt per-corpus files (877 + 376) → **corpus-2 Normal 77→84** (a correction, not an improvement). (2) **Graph metadata-boost** (deep-research-grounded; `metadata_boost` flag, OFF by default, **corpus-2 only**) — rank-based direct-channel floor + image-caption-noise skip surfaces header/metadata facts ("Issuing department X") that entity+PPR RRF buried → **corpus-2 Graph 65→71**. **Corpus 1 byte-for-byte unchanged** (flag off; verified). Corrected corpus-2 headline: **Normal 84 / Graph 71 / PageIndex 71** — sharpens the "Normal wins corpus 2, ranking doesn't generalize" finding. See [[2026-07-08_corpus-switch-bm25-and-graph-metadata-fix]].
> Prior centrepiece: **Second corpus (Nestlé) — Prof Rec 1 COMPLETE; paradigm ranking does NOT generalize** (2026-07-07). Answering the last open recommendation (*"add another corpus or it's a case study"*): 11 Nestlé PDFs ingested into all 3 modes (isolated: `nestle_corpus2` / `corpus2` DB / `data/pageindex_corpus2/`), a **verified 99-Q test set** built (`test_questions_corpus2.json`, 11/cat × 9 types, 11/11 docs, every quote an exact substring), and the **3-mode eval + diagnosis** run. **Corpus 2: Normal 78% · PageIndex 73% · Graph 66%** — **Normal RAG WINS, the opposite of corpus 1** (PageIndex 91 / Graph 78 / Normal 77). PageIndex's synthesis dominance INVERTS (cross-doc 10/10→2/11, its worst type). **Root cause diagnosed**: Nestlé's short flat docs → PageIndex builds **degenerate 1–2-node trees** (FH had 185) so its tree-reasoning edge vanishes; cross-doc failures are downstream synthesis + over-abstention (5/11 needless refusals), NOT retrieval (Hit@5 9/11 = Normal's). **Headline conditional finding**: reasoning-based retrieval pays off only for large *structured* docs; on flat corpora vector RAG is cheaper AND more accurate — **document structure, not question type, governs the ranking**. Transfers: Graph's clean-cite/high-abstain profile, unanswerable, cost/latency ordering. Ingestion needed near-zero code churn + 3 bug fixes. See [[2026-07-07_corpus2-generalization-eval]] + [[2026-07-06_corpus2-nestle-ingestion]].
> Prior centrepiece: **Professor's recommendations — 5 of 7 closed** (2026-07-06). Responding to Prof. Ahmed's 7-point feedback ([docs/professor_improvement.md](docs/professor_improvement.md)): **Rec 3 (ablation)** — all 15 configs re-run to full n=100 after a data-loss incident wiped the per-question records (single-config overwrite bug; `results/` gitignored so no git recovery; restored via `--all` re-run, `pageindex_shallow` completed at 83/100). **Rec 5 (significance)** — paired McNemar/Wilcoxon + 10k bootstrap CIs across cross-paradigm + every ablation ladder ([`_significance_tests.py`](_significance_tests.py)): PageIndex's edge is significant (p=0.004/0.007), Normal vs Graph n.s., only BM25→dense significant in the Normal ladder, chunk-direct the one significant Graph pillar, full-context significantly worse than all three. **Rec 2 (human validation)** — built a 5-stage BLIND annotation pipeline; both judges validated by one annotator: **correctness 300/300 → 94.3% agreement** (F1 CORRECT 0.972 / INCORRECT 0.954 / PARTIAL 0.429), **citation G/Y/R 135 stratified → 88.9% population-adjusted** (GREEN 97.9% / RED 83.9% / YELLOW 26.3%). Both show the same pattern: strong on clear classes, weak on the PARTIAL/YELLOW boundary. Only a 2nd annotator (Cohen's Kappa) remains. Rec 4 (per-type) + Rec 6 (cost) + Rec 7 (naming) already done. **Remaining: Rec 1 (second corpus)** + Rec 2's 2nd annotator. See [[2026-07-06_full-ablation-run-and-significance-tests]] + [[2026-07-06_human-annotation-judge-validation]].
> Prior centrepiece: **Agentic-routing evidence base** (2026-06-03). Built a FRESH all-new 100-question v2 benchmark (9 router-oriented query types, 12 docs, 100/100 quotes verified, 0 overlap with v1, no priors) + a fair 100×3 eval → per-type matrix. **PageIndex 91 / Graph 78 / Normal 77.** PageIndex owns synthesis/cross-doc (cross_doc 10 vs Normal 1); Graph/Normal win relational/numeric/unanswerable at ~4× less cost + ~4-5× faster. Headline: *retrieval ≠ synthesis* (Normal retrieves cross-doc 10/10, answers 1/10). A **type-router → ~95/100 (beats all-PageIndex 91) at ~30% lower cost** → strong Contribution-4 case; **Phase 4 (build the agent) deferred**. Also 2026-06-03: codebase cleanup + 9-agent quality review (10 behavior-preserving fixes, verified identical) + RAGAS UI judge→gpt-4.1 (Compare-view collision fix; retrieval+generation stay gpt-5.4). See [[2026-06-03_routing-benchmark-v2-per-type-matrix]] + [[2026-06-03_codebase-cleanup-quality-review]].
> Prior centrepiece: Graph RAG quality program, **Phase A + Phase C** (2026-06-02). Phase A = multi-channel vectorless retrieval (entity-mediated + always-on chunk-direct BM25 + chunk-in-PPR + direct-channel floor); Phase C = abstention hardening + a deterministic retrieval metric. **Graph RAG 48→68/100 (+20)**, unanswerable now **9/9 (perfect)**, citation faithfulness GREEN 74→**87%** / RED 7→**1%**, **deterministic retrieval Hit@5 71→92%**. NO re-ingestion, `thesis-mdv2` unchanged. See [[2026-06-02_phaseA-multichannel-retrieval-graphrag]] + [[2026-06-02_phaseC-abstention-and-retrieval-metrics]].
> Prior centrepiece: [[2026-05-25_pillar-1-bm25-implemented-verified]] — the day Pillars 1, 1.5, 4, 5, 9 all landed in Graph RAG.


### Infrastructure

> **Two corpora as of 2026-07-06.** Corpus 1 = University of Michigan (12 docs, the primary). Corpus 2 = Nestlé (11 docs, the Rec-1 generalization corpus). Each is fully isolated across all three stores — see [[2026-07-06_corpus2-nestle-ingestion]]. Corpus-2 raw docs + trees are gitignored (mirror corpus 1).

- **Qdrant Cloud** (free tier): **Corpus 1** = `faculty_handbook` collection, **877 points** across **12 docs** (Doc 1 Faculty Handbook: 585 + Doc 2 Export Control: 70 + Doc 3 Procurement: 47 + Doc 4 Acceptable Use: 12 + Doc 5 Access Control / Device Security: 12 + Doc 6 Institutional COI: 16 + Doc 7 Individual COI: 14 + Doc 8 Policy Hierarchy: 9 + Doc 9 Data Privacy: 13 + Doc 10 Climate Action Report: 66 + Doc 11 Information Security: 9 + Doc 12 Sexual/Gender Misconduct: 24). **Corpus 2** = `nestle_corpus2` collection, **376 points across 11 Nestlé docs**. Both have payload indexes on `doc_name` (keyword) + `page_number` (integer) — now auto-created by `create_collection`. May get SUSPENDED after inactivity — reactivate at cloud.qdrant.io dashboard.
- **Neo4j**: Local Windows service (NOT Docker). At `127.0.0.1:7687`. **Corpus 1** active database: **`thesis-mdv2`** (**12 Documents + 877 Chunks + 31,525 :MENTIONED_IN edges + 6,381 Entities + 6,729 :RELATES_TO edges**, **lexical-graph schema** as of 2026-05-14). **Corpus 2** database: **`corpus2`** (**11 Documents + 376 Chunks + 2,461 Entities + 2,631 :RELATES_TO + 15,464 :MENTIONED_IN**, same lexical-graph schema, ingested 2026-07-06). GDS 2.27.0 installed; projections built lazily per process. Older DBs preserved: `thesis-multidoc` (3-doc old-schema snapshot); `thesis123` (FH-only baseline). **Phase B (planned) will create `thesis-mdv3`** for enriched corpus-1 re-ingestion — `thesis-mdv2` stays immutable. Start via Windows Services if stopped.
- **PageIndex**: **Corpus 1** = **12 cached trees** in `data/pageindex/*_tree.json` (Faculty Handbook 185 top-level nodes — the outlier; others 2–36). **Corpus 2** = **11 cached trees** in `data/pageindex_corpus2/*_tree.json` (Nestlé). `PageIndexPipeline(tree_dir=…, docs_root=…)` selects corpus. Multi-tree routing uses description + section-title list per doc.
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
- **(2026-06-03) RAGAS judge model = `gpt-4.1`** (fast, non-reasoning; override via `RAGAS_JUDGE_MODEL` env), NOT the gpt-5.4 generator — RAGAS makes many sequential judge calls, so on the reasoning model each eval took 30-90s and three colliding in the Compare view hit Azure's rate limit (429 backoff). gpt-4.1 → ~5s/eval. A `Semaphore(1)` serializes the three Compare evals so they don't collide. **Retrieval + answer generation stay gpt-5.4** — RAGAS is only a UI metric, not used in any thesis finding.

### What Has Been Built & Fixed (session 2026-04-14)

#### Backend fixes
- **RAGAS timeout guard** (`src/validation/ragas_evaluator.py`): wrapped `evaluate()` in a thread with 120s timeout — no more infinite hangs.
- **Graph RAG — Cypher search** (`src/graph_rag/graph_store.py`): keyword search now matches `e.text_span` in addition to `e.name`. Previously only entity names were searched, so queries about facts/attributes always returned wrong entities.
- **Graph RAG — context formatting bug** (`src/graph_rag/graph_retriever.py`): `_build_context()` was joining every individual line with `\n---\n` instead of joining source blocks. LLM was seeing garbled context. Fixed to join lines within a source with `\n`, and sources with `\n\n---\n\n`.
- **Graph RAG — chunk enrichment** (`src/graph_rag/graph_retriever.py`): `_enrich_with_chunks()` was picking only ONE chunk per entity page. Now concatenates ALL matching chunks from the page — LLM sees full page content.
- **Graph RAG — system prompt** (`src/graph_rag/pipeline.py`): removed "Be concise". Now says "Extract and present ALL relevant details — do not summarise away useful information."
- **Graph RAG — token tracking** (`src/graph_rag/pipeline.py`): `GraphRAGResult` now has `llm_calls`, `prompt_tokens`, `completion_tokens` fields. `response.usage` is captured after each LLM call. Compare view previously showed 0 for all Graph RAG token metrics.

### What Has Been Built & Fixed (session 2026-05-25) — Graph RAG four-pillar stack

The Round-3 Graph-RAG architecture spec was implemented end-to-end. Three orthogonal failure modes closed; remains **fully vectorless**.

- **[[Graph-RAG-Pillar-1-Lucene-BM25|Pillar 1]] — Lucene BM25 on `Entity.name` and `Chunk.text`** ([`src/graph_rag/graph_store.py`](src/graph_rag/graph_store.py)): added 2 fulltext indexes (`entity_name_ft`, `chunk_text_ft`) in `_setup_schema`; refactored `search_by_keywords` to `db.index.fulltext.queryNodes(...)` with BM25 scoring. IDF auto-downweights "committee"/"institutional"/"policy" terms saturated by the dominant Faculty Handbook. F1+F2 (keyword brittleness / one-doc dominance) closed.
- **Pillar 1.5 — acronym-aware keyword extraction** ([`src/graph_rag/graph_retriever.py`](src/graph_rag/graph_retriever.py) `_extract_keywords`): detects uppercase 2–6-char tokens case-sensitively in the original-case query, strips plural-s ("ICOIs" → `icoi`), prepends to keyword list. Empirical effect on pilot: abstentions 9/14 → 5/14.
- **Pillar 2 — score-mass per-doc cap** ([`src/graph_rag/graph_retriever.py`](src/graph_rag/graph_retriever.py) `_diversify_by_score_mass`): tested, **REVERTED at 12-doc scale**. Code preserved for re-enable at ≥100-doc scale. Thesis-shaped scale-specific finding documented.
- **[[Graph-RAG-Pillar-4-PPR|Pillar 4]] — Personalized PageRank seeded on BM25 top-K** ([`src/graph_rag/graph_store.py`](src/graph_rag/graph_store.py) `_ensure_ppr_projection` + `search_by_ppr`, [`src/graph_rag/graph_retriever.py`](src/graph_rag/graph_retriever.py) `_rrf_fuse`): GDS 2.27.0 projection of `:Entity`-`:RELATES_TO` (6381 nodes / 6729 edges, UNDIRECTED), `gds.pageRank.stream` seeded on top-5 BM25 entities, BM25 ranks + PPR ranks fused via RRF (k=60). Q-3.2 (the long-standing relational case) now correctly answers; Q-7.2 (predicted should_abstain) now correctly refuses.
- **[[Graph-RAG-Pillar-5-Chunk-Direct|Pillar 5.2 + 5.3]] — F3-tagged chunk-direct path** ([`_tag_chunks_pillar52.py`](_tag_chunks_pillar52.py) one-time tagger, [`src/graph_rag/graph_store.py`](src/graph_rag/graph_store.py) `search_chunks_by_keywords`, [`src/graph_rag/graph_retriever.py`](src/graph_rag/graph_retriever.py) `_classify_question`): 63 chunks tagged `has_deadline`, 203 `has_modal`. When the question class matches (`"within how many hours…"`, `"who is responsible…"`), a parallel BM25-on-chunk-text path runs *before* the entity-mediated path, claiming early `seen_chunks` slots. **Q-1.1 (the canonical F3 24-hour rule case) now answers correctly** — *"must be reported within 24 hours"* with citation to SPG 601.33 §D.
- **[[Graph-RAG-Pillar-9-Observability|Pillar 9]] — Observability + answer-stage validation** ([`src/graph_rag/trace_logger.py`](src/graph_rag/trace_logger.py) new module, [`src/graph_rag/pipeline.py`](src/graph_rag/pipeline.py) integration): per-query JSON trace to `logs/graph_rag/<timestamp>_<slug>.json` when env var `GRAPH_RAG_TRACE=1` (off by default, zero production overhead). Captures keywords / chunk_direct_tags+top / bm25_top / ppr_seeds+top / rrf_top / final_sources / per-phase `timings_ms` / `answer_validation` (citations parsed, coverage). Directly addresses the professor's logging requirement.
- **Abstention detector refined** ([`_full_pilot_test_graph.py`](_full_pilot_test_graph.py) `detect_abstain`): replaced substring-anywhere matching with two-condition rule — abstain iff (answer opens with refusal language) OR (zero `[Source N]` citations). Pilot reads cleanly: 11/14 answered, **2/2 unanswerable correctly refused**, **0 unexpected abstentions**.
- **[[2026-05-25_defer-pillar-7-hybrid-retriever|Pillar 7]] — Hybrid Retriever DEFERRED to end-of-project** ([mdfiles/02-decisions/2026-05-25_defer-pillar-7-hybrid-retriever.md](mdfiles/02-decisions/2026-05-25_defer-pillar-7-hybrid-retriever.md)): would have fused Normal RAG (vector) with Graph RAG, explicitly breaking the vectorless invariant. Deferred — revisit only if pilot scale-up reveals a question class neither paradigm answers alone.

#### Frontend fixes
- **Faithfulness & Provenance tab** (`frontend/src/components/FaithfulnessView.tsx`, `frontend/src/App.tsx`): now accumulates ALL evaluations as a scrollable history. Newest entry at top, older ones pushed down with "EARLIER RESULT" divider. **Clear All** button in top bar. Previously only showed the single latest query.
- **`EvalEntry` type** (`frontend/src/types.ts`): new interface for a single evaluation entry in the history list.
- **`[Source N]` citations now clickable** (`frontend/src/components/ChatMessage.tsx`): clicking a `[Source N]` badge in the answer text expands the source list and scrolls to + highlights that specific source card for 2 seconds. Clicking the same source again collapses the list.
- **Markdown rendering** (`frontend/src/components/ChatMessage.tsx`): `*italic*`, `# / ## / ###` headings, and `- bullet` lines now properly rendered. Previously only `**bold**` worked.
- **Source cards in chat bubble** (`frontend/src/components/ChatMessage.tsx`): source cards now shown inline below the answer (collapsed by default, toggle with "▼ N Sources"). Each card expands on click to show full text.
- **Compare button fix** (`frontend/src/components/ChatView.tsx`): `onCompareAll` was declared in the TypeScript type but missing from the props destructuring — button was silently doing nothing. Fixed.

### What Has Been Built & Fixed (session 2026-05-26) — Backend additions + technical fixes

Two backend additions, one technical fix, one deferred capability, and one dep-version pin landed alongside a UI overhaul (UI redesign deliberately not detailed in this status snapshot — operational/UX work, not thesis content). The retrieval pipelines (Normal/Graph/PageIndex) and evaluators (RAGAS, continuous scorer, G-Y-R judge) are **unchanged** from the morning of 2026-05-26 — today's additions are pure infrastructure.

- **[[2026-05-26_sse-streaming-endpoint-added|SSE streaming endpoint]] — `POST /query/stream`** ([api/routes/query.py](api/routes/query.py)): new Server-Sent Events endpoint emitting `sources` → many `token` → `done`/`error` events. New helpers: `_retrieve_normal_only()`, `_retrieve_pageindex_only()`, `_stream_llm()` (Azure OpenAI `stream=True` + `stream_options={"include_usage": True}` so token counts still arrive), `_start_eval_thread()` (daemon thread; `BackgroundTasks` can't fire inside a `StreamingResponse` generator), `_sse()` formatter. **Normal RAG + PageIndex stream token-by-token**; **Graph RAG emits the whole answer as one `token` event** then `done` (pipeline runs end-to-end internally — not refactored to stream, recorded as a candidate follow-up). **Existing `POST /query` byte-for-byte unchanged** — Compare tab + all 3 pilot harnesses + `_run_full_eval_pilot.py` still use it. Frontend consumer: new `queryRAGStream()` in [frontend/src/api.ts](frontend/src/api.ts) using `fetch` + `resp.body.getReader()` (EventSource doesn't support POST).
- **[[2026-05-26_cross-encoder-meta-tensor-fix|Cross-encoder reranker meta-tensor bug fixed]]** ([src/normal_rag/reranker.py](src/normal_rag/reranker.py) lines 33-39): every Normal RAG `/query` was returning HTTP 500 with `TypeError: Cannot copy out of meta tensor; no data!` after a transparent dep bump pulled in `torch==2.11.0 + transformers==5.3.0 + sentence-transformers==5.3.0`. transformers 5.x defaults to meta-device init; sentence-transformers' `CrossEncoder.__init__` then calls the invalid `.to(device)` on meta tensors. Fix: pass `device="cpu"` + `model_kwargs={"low_cpu_mem_usage": False}` to `CrossEncoder()` — eager weight loading into real CPU memory, skipping the meta-device optimization. Graph RAG / PageIndex unaffected. Verified end-to-end via curl + Compare tab.
- **[[2026-05-26_defer-frontend-trace-viewer|Pillar 9 frontend trace viewer DEFERRED]]** 📌: a `GET /trace/{query_id}` endpoint + in-memory `_trace_store` + `GraphRAGResult.trace` field + React `TraceViewer.tsx` component + sidebar toggle were built end-to-end then immediately removed per user direction. **What stays intact**: [`src/graph_rag/trace_logger.py`](src/graph_rag/trace_logger.py) and the env-var-gated disk writes (`GRAPH_RAG_TRACE=1` → `logs/graph_rag/<timestamp>_<slug>.json`) — Pillar 9 disk-based observability is **unchanged**. Only the API/UI exposure was reverted. Restorable from git history if revisited.
- **[[2026-05-26_pin-recharts-v2|Recharts pinned to v2 (Vite 8 + es-toolkit interop bug)]]**: `recharts@^3` (3.8.1) pulls in `es-toolkit/compat`; Vite 8's dep optimizer generates a broken wrapper (drops the `require_isUnsafeProperty` cross-chunk helper export → `TypeError: ... is not a function` at runtime → blank React app). `vite --force` + cache wipe reproduces the same broken chunk — real bug, not stale-cache. Downgraded to `recharts@^2` (2.15.4) which uses lodash. APIs identical for everything we use in [`frontend/src/components/MetricsRadar.tsx`](frontend/src/components/MetricsRadar.tsx). Revisit when Vite 9 ships / recharts 3.x drops es-toolkit / es-toolkit fixes its compat shape.

#### Frontend additions (mentioned, not detailed — UI redesign out of scope for this snapshot)

- `frontend/src/components/MetricsRadar.tsx` — new Compare-tab visualization (radar + flanking token-composition + citation-grades bar charts), consumes the existing `QueryResponse` / `EvaluationResponse` data
- `queryRAGStream` consumer in `frontend/src/api.ts` (per SSE bullet above)
- `recharts@2.15.4` added to `frontend/package.json` dependencies

### Graph RAG — Known Limitations (thesis findings, not bugs)
- **Factual attribute queries fail** (e.g. "How many hours does AAPD operate?"): AAPD was never extracted as an entity during ingestion. Graph RAG can only answer from what's in its entity/relationship graph.
- **"What does Policy X say?" queries return thin answers**: policy body text is not captured as graph relationships — only headings/entities are. Normal RAG and PageIndex outperform on these.
- **This is expected and valuable**: Graph RAG excels at relational queries ("Who approves sabbatical?"). The per-query-type performance difference is a core ablation study finding.

#### 2026-05-25 status update — three of the historical limitations closed

After the Round-3 pillar stack landed, the *retrieval-bug-class* limitations from earlier sessions are gone. Specifically:

- **F1 (substring false-positives) + F2 (one-doc dominance)** — closed by [[Graph-RAG-Pillar-1-Lucene-BM25|Pillar 1 (Lucene BM25 with IDF)]]. The "What does Policy X say?" failure mode above was largely a manifestation of F2; with BM25-IDF, smaller-doc entities now rank competitively against the dominant Faculty Handbook.
- **Relational-but-keyword-missing entities** — closed by [[Graph-RAG-Pillar-4-PPR|Pillar 4 (Personalized PageRank)]]. Q-3.2 ("Which committee makes ICOI recommendations?") and similar relational cases are now answered correctly via graph-structural walks from BM25 seeds.
- **F3-tagged body-text rules** (modal/temporal patterns like *"within 24 hours"*, *"must be reported"*) — closed by [[Graph-RAG-Pillar-5-Chunk-Direct|Pillar 5 (chunk-direct path)]] via regex-tagged chunks (`has_deadline` / `has_modal`) routed through a question-class-aware retrieval channel. Q-1.1 (the 24-hour incident-reporting case) now answers correctly.

#### 2026-06-02 status update — Phase A + Phase C lift the entity-mediation ceiling (48→68)

[[Graph-RAG-Phase-A-Multi-Channel-Retrieval|Phase A]] (multi-channel vectorless retrieval — always-on chunk-direct BM25 + chunk-in-PPR fused with the entity path + a direct-channel floor) directly attacks the **factual-attribute / F3-untagged** weakness below: the answer prose now surfaces by *lexical* chunk-BM25 or by *structural* chunk-in-PPR even when no entity was extracted for it. **Phase C** then hardened abstention (clean refusal, no adjacent-fact narration) and added a deterministic retrieval metric. Combined: Graph RAG **48→68/100** (factual 15→24, relational 10→17, ambiguous 4→7, unanswerable 8→**9/9**), citation faithfulness GREEN 74→**87%** / RED 7→**1%**, and the noise-free **retrieval Hit@5 71→92%**. The "factual attribute queries fail" limitation is now substantially mitigated for the **lexically/structurally reachable** subset (which is now ~92% retrieved); see [[2026-06-02_phaseA-multichannel-retrieval-graphrag]] + [[2026-06-02_phaseC-abstention-and-retrieval-metrics]].

#### What remains as a genuine paradigm-level limitation

- **F3-untagged body-text content NOT lexically/structurally reachable** — deeper policy prose where the answer shares no keywords with the query AND sits far from the query's entities (e.g. cross-SPG multi-hop synthesis, TQ-073). Niklaus 2018 / Horner 2025 / Chung 2026 confirm this as a non-trivial open problem; the principled fix is ingestion-time claim/compliance extraction (**Phase B**, new DB `thesis-mdv3`). See [[Body-Text-Rule-Limitation]].
- **Factual attribute queries** for entities not extracted at ingest time — Phase A's chunk channels recover most of these (the answer prose is retrievable even without the entity); the residual hard cases go to Phase B.
- ~~**Recall-vs-abstention tradeoff**~~ ✅ **CLOSED by Phase C (2026-06-02)**: prompt hardening (refuse cleanly when the *specific* fact is absent; don't narrate adjacent facts) + a robust abstention detector restored **unanswerable to 9/9 (perfect)**. Decomposition: of 23 answerable abstentions, only 1 was genuine over-abstention (TQ-082); the other 22 converted already-wrong/partial answers into honest refusals. Graph RAG is now the **trustworthy-refusal paradigm** (GREEN 87% / RED 1%). A forced confidence gate proved unnecessary. See [[2026-06-02_phaseC-abstention-and-retrieval-metrics]].

### How Each Compare View Metric Is Calculated
- **Latency**: wall-clock time from API request receipt to answer ready (retrieval + generation only, not RAGAS).
- **LLM Calls**: Normal RAG = 1, Graph RAG = 1, PageIndex = 2 (tree traversal + generation).
- **Prompt/Output Tokens**: read from `response.usage` returned by Azure OpenAI.
- **Est. Cost**: `(prompt_tokens/1000 × $0.005) + (completion_tokens/1000 × $0.015)` — hardcoded GPT rates in `api/routes/query.py`.
- **Faithfulness (RAGAS)**: extracts atomic claims from answer → checks each claim against context via LLM → score = supported_claims / total_claims.
- **Answer Relevancy (RAGAS)**: generates reverse questions from answer → embeds them → cosine similarity with original question.
- **Green/Yellow/Red**: one LLM call in `src/validation/citation_validator.py` — judges each `[Source N]` citation: GREEN = fully supported, YELLOW = partially/overgeneralised, RED = hallucinated or contradicted.

### Pending Tasks (in priority order — refreshed 2026-05-25)

#### MUST DO — Core Thesis
1. **Test Dataset scale-up** (`data/test_set/test_questions.json`) — ✅ **DONE 2026-06-01**
   - **100 verified questions** built: 30 factual / 30 relational / 20 multi-hop / 10 unanswerable / 10 ambiguous, spanning all 12 docs, 13 easy / 49 medium / 38 hard.
   - Every answerable question's `verbatim_source_text` pulled directly from the source doc and **confirmed present**; every unanswerable **confirmed absent** from the corpus (self-verified via [`_assemble_test_set.py`](_assemble_test_set.py); 8 candidates rejected when anchors didn't match).
   - Grounded in 225 mined facts + 113 cross-references ([`data/test_set/_mined_facts.json`](data/test_set/_mined_facts.json)).
   - **First correctness evaluation (vs ground truth) run across all 3 paradigms**: PageIndex 86/100, Normal RAG 74/100, Graph RAG 48/100. PageIndex wins 4 of 5 categories; Graph wins only unanswerable. See [[2026-06-01_full_100q_evaluation_report]].
   - **Remaining (user-gated)**: human spot-check ~15 graded answers (esp. PARTIALs + unanswerable); paired McNemar's significance tests.

2. **Human Annotations** (Prof Rec 2) — ⏳ **BOTH JUDGES VALIDATED 2026-07-06**, only 2nd annotator (Kappa) pending
   - Built a **5-stage blind annotation pipeline** ([`_build_human_annotation_sample.py`](_build_human_annotation_sample.py), [`_verify_citations_independently.py`](_verify_citations_independently.py), [`_build_review_queues.py`](_build_review_queues.py), [`_annotate.py`](_annotate.py), [`_compute_annotation_agreement.py`](_compute_annotation_agreement.py)).
   - **Correctness: 300/300 graded → 94.3% agreement** (F1 CORRECT 0.972 / INCORRECT 0.954 / **PARTIAL 0.429**).
   - **Citation G/Y/R: 135 stratified items graded** ([`_build_citation_subset.py`](_build_citation_subset.py); all 31 RED + 38 disagreements + 57 YELLOW + 47 GREEN) → **88.9% population-adjusted agreement** (GREEN 97.9% / RED 83.9% / **YELLOW 26.3%**). Both judges: strong on clear classes, weak on the PARTIAL/YELLOW boundary (humans collapse the middle into decisive calls). Report: `results/human_annotation_agreement.json`.
   - Caveat: human graded the *independent verifier's* evidence → the clean number validates that verifier; the raw "original-judge vs human" 50.4% is confounded (different evidence + stratified-on-verifier) and not reported.
   - **Remaining**: recruit a **2nd annotator** for Cohen's Kappa (tooling ready via `--annotator`; even ~50-100 overlapping items suffice). See [[2026-07-06_human-annotation-judge-validation]].

3. **Ablation Experiments** — ✅ **DONE 2026-07-06** (Prof Rec 3)
   - **All 15 configs run to full n=100** via [`experiment_manager.py`](src/evaluation/experiment_manager.py) `--all`. Results: `results/ablation_results.json` (per-question) + `results/comparison_table.csv` (aggregate). Only `normal_semantic_chunk` remains BLOCKED (needs a Qdrant collection re-ingested with semantic chunking — does not exist).
   - **Authoritative numbers** (this run): pageindex 91 / pageindex_medium 88 / pageindex_shallow 83 / normal_dense_only 73 / normal_hierarchical 73 / normal_dense_bm25 73 / normal_reranker 71 / normal_fusion 70 / graph_rag 69 / graph_chunk_bm25_ppr 67 / graph_chunk_bm25 67 / full_context 56 / graph_entity_bm25_only 27 / normal_bm25_only 12.
   - **Data-loss incident + fix**: prior session's per-question records were wiped by a single-config overwrite bug (`results/` gitignored → no git recovery); restored via full `--all` re-run; `pageindex_shallow` (previously hung on Azure) completed. Always verify `len(per_question)==100`, don't trust the CSV alone. See [[2026-07-06_full-ablation-run-and-significance-tests]].
   - **Deferred configs** (unchanged): `hybrid_normal_graph` (Pillar 7 deferral), `hybrid_normal_pageindex` (no hybrid pipeline), `agentic_routing` (bonus phase).

4. **Results & Analysis** — depends on #1 + #3
   - **Statistical significance tests** ✅ **DONE 2026-07-06** (Prof Rec 5) — paired McNemar (correctness) + Wilcoxon (latency/green-rate) + 10k bootstrap CIs across cross-paradigm + every ablation ladder ([`_significance_tests.py`](_significance_tests.py) → `results/significance_tests.json` + `_summary.md`). PageIndex sig > Normal (p=0.004) & Graph (p=0.007); Normal vs Graph n.s. (p=1.0); only BM25→dense sig in Normal ladder; chunk-direct the one sig Graph pillar (+40pp); PageIndex depth n.s. at n=100; full-context sig worse than all three. See [[2026-07-06_full-ablation-run-and-significance-tests]].
   - **Per-query-type breakdown** ✅ **DONE 2026-06-17** — both v1 and v2 now have 9-category breakdowns. v1 used existing `archetype` field (no re-labeling needed). Script: [`_v1_per_type_breakdown.py`](_v1_per_type_breakdown.py). Output: `data/test_set/_v1_per_type_breakdown.json`. Key finding: Phase A+C improved relational +7, local_fact +6, definitional +4, negation +3 — zero improvement on multi_hop_synthesis and cross_doc_disambiguation. Confirms "retrieval != synthesis" at per-type precision. See [[2026-06-17_v1-per-type-breakdown]].
   - **Latency + cost tradeoff analysis** ✅ **DONE 2026-06-17** — 3 plots (accuracy vs cost Pareto, accuracy vs latency, per-type cost bars) + full per-type verdict table + router cost math. Script: [`_cost_analysis.py`](_cost_analysis.py). Plots: `results/cost_accuracy_pareto.png` / `cost_latency_pareto.png` / `cost_per_type.png`. Numbers: `results/cost_analysis_numbers.json`. Key: Router 95/100 @ $0.0168/q (-29% vs PageIndex) is Pareto-optimal. See `docs/professor_improvement.md` Rec 6 section.
   - Green/Yellow/Red rate comparison across all modes

#### SHOULD DO — Thesis Quality
5. ~~**Trace Logger**~~ ✅ **DONE 2026-05-25** — shipped as [[Graph-RAG-Pillar-9-Observability|Pillar 9]] in [`src/graph_rag/trace_logger.py`](src/graph_rag/trace_logger.py). Toggle via env var `GRAPH_RAG_TRACE=1`. Captures every retrieval pillar's intermediates + answer-citation validation. Off by default — zero production overhead.

6. ~~**Continuous Faithfulness Score**~~ ✅ **DONE 2026-05-26** — shipped as [`src/validation/continuous_scorer.py`](src/validation/continuous_scorer.py). Independent LLM-as-judge call on a 0-1 rubric (5 score bands, separate from G/Y/R judge so the two are statistically independent). Exposes `score_citations()`, `aggregate_score()`, and `correlate_with_discrete()` (Pearson r between continuous and ordinal G/Y/R + per-grade means). Functional test on synthetic samples returned r=0.998 + per-grade means GREEN=1.0/YELLOW=0.6/RED=0.1. Directly answers the examiner question *"Why 3 classes not continuous?"*

7. **Abstention Rate Tracking** — ✅ **DONE 2026-05-26 for all 3 paradigms**
   - **2026-05-25**: pilot's `detect_abstain()` heuristic refined to two-condition rule (opens-with-refusal OR no-`[Source N]`-citation). Graph RAG pilot reads **2/2 correct abstentions, 0 unexpected**.
   - **2026-05-26**: same heuristic ported into [`_full_pilot_test_normal.py`](_full_pilot_test_normal.py) and [`_full_pilot_test_pageindex.py`](_full_pilot_test_pageindex.py) — all 3 paradigms now instrumented with identical abstention semantics. Cross-paradigm comparison unblocked once harnesses run end-to-end.

#### NICE TO HAVE — Bonus
8. **Agentic Routing** (`src/agentic/`)
   - Agent classifies query type → picks best retrieval mode automatically
   - Self-correction: if citation validator returns RED, re-retrieve and regenerate
   - Build LAST, after core system is fully evaluated

9. **Multi-document Support** — ✅ **DONE for 12 docs** (see [upgrade.md](upgrade.md) for full trail)
   - All 12 docs ingested across Normal RAG (Qdrant), Graph RAG (Neo4j `thesis-mdv2`), and PageIndex (12 cached trees)
   - All 3 modes multi-doc-aware (Qdrant doc-filtered retrieval, Graph RAG lexical-graph schema, PageIndex multi-tree LLM routing)
   - 6 paradigm-level multi-doc failure modes characterised — 2 fixed via diagnostic-suite fixes, 1 fixed via lexical-graph rework (2026-05-14), 3 fixed by today's pillar stack, [[Body-Text-Rule-Limitation|F3-untagged]] remains the legitimate paradigm-level Graph RAG finding
   - **Direction-changing input from professor (2026-05-11)**: corpus must be 5–10 docs from same institution; query categories should be hypotheses, not just metadata. At 12 docs we satisfy this.

#### DEFERRED — recorded, not lost
10. **Pillar 7 — Hybrid Retriever (Normal + Graph fusion)** 📌 [[2026-05-25_defer-pillar-7-hybrid-retriever]]
    - Explicitly the non-vectorless thesis comparison branch
    - Deferred to end-of-project; revisit only if pilot scale-up reveals a question class neither Normal nor Graph wins alone
    - Implementation primitives (`_rrf_fuse`) already in place — 1-method addition if un-deferred
    - **Full reasoning + revisit criteria**: [mdfiles/02-decisions/2026-05-25_defer-pillar-7-hybrid-retriever.md](mdfiles/02-decisions/2026-05-25_defer-pillar-7-hybrid-retriever.md)

#### THESIS WRITING
11. **Chapters to Write**
    - Related Work (use the literature search prompt — compare Normal RAG vs Graph RAG vs PageIndex empirically)
    - Methodology (system architecture, design decisions, why each tech choice)
    - Implementation (what was built, how each component works — the four-pillar Graph RAG arc is rich material here)
    - Evaluation (ablation results, per-query-type analysis, cost/latency tradeoffs)
    - Conclusion + Limitations + Future Work

**Critical path:** Test Dataset scale-up → Ablation Runs → Results Analysis → Thesis Writing

**Autonomous-doable next steps** (no user blocker):
- ~~Continuous Faithfulness Score~~ ✅ done 2026-05-26
- ~~Ablation experiment YAML configs~~ ✅ done 2026-05-26 (9 of 12; 3 deferred)
- ~~Normal RAG + PageIndex parallel pilot harnesses~~ ✅ done 2026-05-26
- **NEXT autonomous-doable**: `src/evaluation/experiment_manager.py` runner that iterates the 9 ablation YAMLs and dumps unified results
- **NEXT autonomous-doable**: actually run the 3 pilot harnesses end-to-end to produce the first cross-paradigm comparison table (estimated ~3 minutes total runtime: Graph 14×~3s + Normal 14×~4s + PageIndex 14×~6s)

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
