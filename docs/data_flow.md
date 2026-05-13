# Data Flow Diagram — Beyond Retrieval: Optimizing Provenance and Faithfulness in Enterprise RAG

---

## Full System Data Flow

```
╔══════════════════════════════════════════════════════════════════════════════════════════════╗
║                              LAYER 1 — INGESTION (Offline, runs once)                       ║
╚══════════════════════════════════════════════════════════════════════════════════════════════╝

  Faculty Handbook.json                          Faculty Handbook.pdf
  (LlamaParse pre-processed)                     (raw PDF)
          │                                              │
          ▼                                              │
  ┌──────────────────┐                                   │
  │  document_loader │  → PageDocument                   │
  │  (src/ingestion) │    {page_number, items[],         │
  └──────────────────┘     section, bbox, confidence}    │
          │                                              │
          ▼                                              ▼
  ┌──────────────────┐                    ┌─────────────────────┐
  │    chunker.py    │                    │  tree_builder.py    │
  │  4 strategies:   │                    │  (PageIndex RAG)    │
  │  FIXED / SECTION │                    │                     │
  │  HIERARCHICAL    │                    │  PyMuPDF reads PDF  │
  │  SEMANTIC        │                    │  directly → builds  │
  └──────────────────┘                    │  hierarchical tree  │
          │                               └─────────────────────┘
          │ list[Chunk]                           │
          │ {chunk_id, doc_name,                  │ Tree JSON/PKL
          │  page_number, section,                │ {summaries, nodes,
          │  text, char_start,                    │  page_ranges, text}
          │  char_end, strategy}                  │
          │                                       │
    ┌─────┴──────┐                                │
    │            │                                │
    ▼            ▼                                ▼
┌─────────┐ ┌──────────────────────┐   ┌──────────────────────┐
│embedder │ │  ingest_graph.py     │   │  data/pageindex/     │
│.py      │ │  (entity extraction) │   │  *.json / *.pkl      │
│         │ │                      │   │  (cached tree index) │
│ada-002  │ │  GPT-5.4 extracts    │   └──────────────────────┘
│→ 1536d  │ │  entities +          │
│vectors  │ │  relationships       │
└─────────┘ │  from each Chunk     │
    │       └──────────────────────┘
    │                │
    ▼                ▼
┌─────────────┐  ┌──────────────────────────────────────┐
│   Qdrant    │  │  Neo4j Knowledge Graph               │
│   Cloud     │  │                                      │
│             │  │  Nodes: :Entity                      │
│  collection:│  │    {name, type, doc_name,            │
│  "faculty_  │  │     page_number, section,            │
│  handbook"  │  │     text_span}                       │
│             │  │                                      │
│  ~585 pts   │  │  Edges: -[RELATES_TO]->              │
│  vector +   │  │    {relation, doc_name,              │
│  payload    │  │     page_number, section,            │
│             │  │     text_span}                       │
└─────────────┘  └──────────────────────────────────────┘


╔══════════════════════════════════════════════════════════════════════════════════════════════╗
║                              LAYER 3 — RETRIEVAL (Runtime, per query)                       ║
╚══════════════════════════════════════════════════════════════════════════════════════════════╝

                              User Query: "What is the leave policy?"
                                              │
                              ┌───────────────┼───────────────┐
                              │               │               │
                    mode=normal        mode=graph      mode=pageindex
                              │               │               │
                              ▼               ▼               ▼

 ┌────────────────────────┐  ┌─────────────────────────┐  ┌──────────────────────┐
 │    NORMAL RAG PATH     │  │    GRAPH RAG PATH        │  │  PAGEINDEX PATH      │
 │                        │  │                          │  │                      │
 │ [1] embed query        │  │ [1] extract keywords     │  │ [1] load cached tree │
 │     ada-002 → 1536d    │  │     (remove stopwords)   │  │     from disk (.pkl) │
 │         │              │  │         │                │  │         │            │
 │ [2] Dense Search       │  │ [2] Neo4j keyword search │  │ [2] LLM tree-walk    │
 │     Qdrant cosine      │  │     match entity.name    │  │     GPT reasons over │
 │     → top-K chunks     │  │     OR entity.text_span  │  │     summaries to     │
 │         │              │  │         │                │  │     navigate to      │
 │ [3] BM25 Search        │  │ [3] subgraph traversal   │  │     relevant pages   │
 │     keyword match      │  │     depth=2 from each    │  │         │            │
 │     → top-K chunks     │  │     matched entity       │  │ [3] fetch page text  │
 │         │              │  │         │                │  │     from PDF via     │
 │ [4] Rank Fusion (RRF)  │  │ [4] enrich with Qdrant   │  │     PyMuPDF          │
 │     merge dense+BM25   │  │     chunks (full para    │  │         │            │
 │     → scored list      │  │     text per page)       │  │         │            │
 │         │              │  │         │                │  │         │            │
 │ [5] Neural Reranker    │  │ [5] format context       │  │         │            │
 │     cross-encoder      │  │     "[Source N]" blocks  │  │         │            │
 │     → re-scored list   │  │         │                │  │         │            │
 └──────────┬─────────────┘  └──────────┬──────────────┘  └──────────┬───────────┘
            │                           │                             │
            │  list[RetrievedSource]    │  list[GraphSource]         │  list[PageIndexSource]
            │  {score, chunk_id,        │  {entity_name, type,       │  {node_id, section,
            │   doc_name, page_number,  │   doc_name, page_number,   │   page_number,
            │   section, text,          │   section, text_span,      │   start_page, end_page,
            │   char_start, char_end,   │   relationships[],         │   summary, text}
            │   dense_score, bm25_score,│   related_entities[]}      │
            │   rrf_score, rerank_score}│                             │
            └───────────────────────────┴─────────────────────────────┘
                                        │
                              Unified Source Format:
                              list[SourceItem]
                              {source_num, doc_name, page_number,
                               section, text}
                                        │


╔══════════════════════════════════════════════════════════════════════════════════════════════╗
║                         LAYER 4 — GENERATION & VALIDATION                                   ║
╚══════════════════════════════════════════════════════════════════════════════════════════════╝

                                        │
                              Context Assembly:
                              "[Source 1]
                               Document: Faculty Handbook
                               Page: 42 | Section: Leave Policy
                               Text: Faculty members are entitled to..."
                               ---
                               [Source 2] ..."
                                        │
                                        ▼
                              ┌─────────────────────────┐
                              │     GPT-5.4 (Azure)     │
                              │                         │
                              │  SYSTEM: "Answer using  │
                              │  only cited sources,    │
                              │  cite as [Source N]"    │
                              │                         │
                              │  USER: question +       │
                              │        context          │
                              └─────────────────────────┘
                                        │
                              answer: "Faculty members receive
                              annual leave of 30 days [Source 1].
                              Sick leave is capped at 15 days
                              per year [Source 2]."
                                        │
                                        │  + prompt_tokens
                                        │  + completion_tokens
                                        │  + latency_ms
                                        │
                    ┌───────────────────┴───────────────────┐
                    │          IMMEDIATE RESPONSE            │
                    │  → returned to frontend right away     │
                    └───────────────────────────────────────┘
                                        │
                        BACKGROUND TASK fires async
                                        │
                    ┌───────────────────┴───────────────────┐
                    │                                       │
                    ▼                                       ▼
         ┌──────────────────────┐              ┌────────────────────────┐
         │  citation_validator  │              │    ragas_evaluator     │
         │  .py                 │              │    .py                 │
         │                      │              │                        │
         │  GPT-5.4 as judge:   │              │  faithfulness:         │
         │  extract each claim  │              │    atomic claims →     │
         │  check against       │              │    checked against     │
         │  cited source text   │              │    context → ratio     │
         │                      │              │                        │
         │  → GREEN  (fully     │              │  answer_relevancy:     │
         │           supported) │              │    reverse questions   │
         │  → YELLOW (partial / │              │    → cosine sim with   │
         │           scope gap) │              │    original query      │
         │  → RED    (no basis /│              │                        │
         │           hallucinated)             │  120s timeout guard    │
         └──────────────────────┘              └────────────────────────┘
                    │                                       │
                    └───────────────────┬───────────────────┘
                                        │
                              _eval_store[query_id] = {
                                status: "done",
                                citation_grades: [
                                  {claim, source_num, grade, reason}
                                ],
                                faithfulness: 0.87,
                                answer_relevancy: 0.91
                              }


╔══════════════════════════════════════════════════════════════════════════════════════════════╗
║                              LAYER 5 — API & FRONTEND                                       ║
╚══════════════════════════════════════════════════════════════════════════════════════════════╝

  BACKEND (FastAPI :8000)
  ┌─────────────────────────────────────────────────┐
  │  POST /query                                    │
  │    {question, mode, top_k}                      │
  │    → returns QueryResponse immediately          │
  │                                                 │
  │  GET /evaluate/{query_id}                       │
  │    → polls _eval_store[query_id]                │
  │    → returns EvaluationResponse when done       │
  └─────────────────────────────────────────────────┘
          ↑                         │
          │ HTTP                    │ HTTP
          │                         ▼
  FRONTEND (React + Vite :5173)
  ┌─────────────────────────────────────────────────────────────────────┐
  │                                                                     │
  │   ┌──────────────────┐    ┌───────────────────┐                    │
  │   │   ModeSelector   │    │    QueryInput     │                    │
  │   │  [Normal] [Graph]│    │  (text box +      │                    │
  │   │  [PageIndex]     │    │   Submit button)  │                    │
  │   └──────────────────┘    └───────────────────┘                    │
  │                 │                  │                                │
  │                 └────────┬─────────┘                               │
  │                          │                                         │
  │                          ▼                                         │
  │               api.ts: queryRAG(question, mode)                     │
  │               POST → :8000/query                                   │
  │                          │                                         │
  │         ┌────────────────┴──────────────────┐                     │
  │         │        QueryResponse received      │                     │
  │         │  {query_id, answer, sources[],     │                     │
  │         │   metrics{latency, tokens, cost}}  │                     │
  │         └────────────────┬──────────────────┘                     │
  │                          │                                         │
  │         ┌────────────────▼──────────────────────────────────┐     │
  │         │             ChatView                               │     │
  │         │  ┌──────────────────────────────────────────────┐ │     │
  │         │  │  Answer text with clickable [Source N] badges│ │     │
  │         │  │  Faculty members receive annual leave of 30  │ │     │
  │         │  │  days [Source 1↗]. Sick leave is capped...   │ │     │
  │         │  └──────────────────────────────────────────────┘ │     │
  │         │  ┌──────────────────────────────────────────────┐ │     │
  │         │  │  ▼ 2 Sources                                  │ │     │
  │         │  │  ┌────────────────────────────────────────┐  │ │     │
  │         │  │  │ [1] Faculty Handbook · Page 42         │  │ │     │
  │         │  │  │     Section: Leave Policy              │  │ │     │
  │         │  │  │     "Faculty members are entitled..."  │  │ │     │
  │         │  │  └────────────────────────────────────────┘  │ │     │
  │         │  └──────────────────────────────────────────────┘ │     │
  │         └────────────────┬──────────────────────────────────┘     │
  │                          │                                         │
  │         setInterval poll │ GET :8000/evaluate/{query_id}           │
  │                          │                                         │
  │         ┌────────────────▼──────────────────────────────────┐     │
  │         │           FaithfulnessView                         │     │
  │         │  ┌────────────────────────────────────────────┐   │     │
  │         │  │ RAGAS:  Faithfulness: 0.87                 │   │     │
  │         │  │         Answer Relevancy: 0.91             │   │     │
  │         │  └────────────────────────────────────────────┘   │     │
  │         │  ┌────────────────────────────────────────────┐   │     │
  │         │  │ Citations:                                  │   │     │
  │         │  │ 🟢 "Faculty receive 30 days annual leave"  │   │     │
  │         │  │    [Source 1] — Fully supported            │   │     │
  │         │  │ 🟡 "Sick leave is capped at 15 days"       │   │     │
  │         │  │    [Source 2] — Partially matched          │   │     │
  │         │  └────────────────────────────────────────────┘   │     │
  │         └───────────────────────────────────────────────────┘     │
  │                                                                     │
  │         ┌───────────────────────────────────────────────────┐     │
  │         │           CompareView (side-by-side)               │     │
  │         │  Normal RAG │ Graph RAG │ PageIndex                │     │
  │         │  Latency    │ Latency   │ Latency                  │     │
  │         │  Tokens     │ Tokens    │ Tokens                   │     │
  │         │  Cost       │ Cost      │ Cost                     │     │
  │         │  RAGAS      │ RAGAS     │ RAGAS                    │     │
  │         │  G/Y/R rate │ G/Y/R     │ G/Y/R                    │     │
  │         └───────────────────────────────────────────────────┘     │
  └─────────────────────────────────────────────────────────────────────┘
```

---

## Storage Backends — What Lives Where

```
┌───────────────────────────────────────────────────────────────────────┐
│                     STORAGE LAYER                                     │
│                                                                       │
│  ┌──────────────────────────────┐  ┌────────────────────────────┐   │
│  │        Qdrant Cloud          │  │    Neo4j (local service)    │   │
│  │                              │  │                             │   │
│  │  Collection: faculty_handbook│  │  Nodes: :Entity             │   │
│  │  ~585 points                 │  │    name, type, doc_name,    │   │
│  │                              │  │    page_number, section,    │   │
│  │  Each point:                 │  │    text_span                │   │
│  │  ├─ id: chunk_id (UUID)      │  │                             │   │
│  │  ├─ vector: float[1536]      │  │  Edges: -[RELATES_TO]->     │   │
│  │  └─ payload:                 │  │    relation, doc_name,      │   │
│  │     {doc_name, page_number,  │  │    page_number, section,    │   │
│  │      section, section_level, │  │    text_span                │   │
│  │      text, char_start,       │  │                             │   │
│  │      char_end, chunk_index,  │  │  Port: 127.0.0.1:7687       │   │
│  │      strategy}               │  │  Auth: neo4j/password       │   │
│  │                              │  │                             │   │
│  │  Used by: Normal RAG         │  │  Used by: Graph RAG         │   │
│  │           Graph RAG (enrich) │  │                             │   │
│  └──────────────────────────────┘  └────────────────────────────┘   │
│                                                                       │
│  ┌──────────────────────────────┐  ┌────────────────────────────┐   │
│  │       Disk (local files)     │  │  In-Memory (FastAPI)        │   │
│  │                              │  │                             │   │
│  │  data/documents/             │  │  _eval_store: dict          │   │
│  │    Faculty Handbook.json     │  │  {query_id: eval_result}    │   │
│  │    Faculty Handbook.pdf      │  │                             │   │
│  │                              │  │  _normal_pipeline (lazy)    │   │
│  │  data/processed/             │  │  _graph_pipeline (lazy)     │   │
│  │    chunks_*.json             │  │  _pageindex_pipeline (lazy) │   │
│  │                              │  │                             │   │
│  │  data/pageindex/             │  │                             │   │
│  │    *.pkl / *.json            │  │                             │   │
│  │    (cached tree index)       │  │                             │   │
│  │                              │  │                             │   │
│  │  data/test_set/              │  │                             │   │
│  │    test_questions.json       │  │                             │   │
│  │    human_annotations.json    │  │                             │   │
│  └──────────────────────────────┘  └────────────────────────────┘   │
└───────────────────────────────────────────────────────────────────────┘
```

---

## Key Data Structures — Shape at Each Stage

```
PageDocument (after document_loader.py)
  ├── doc_id: UUID
  ├── doc_name: str          "Faculty Handbook"
  ├── page_number: int       42
  ├── page_width/height: int 612 × 792
  ├── section: str           "4.2 Leave Policy"
  ├── section_level: int     2
  └── items: list[PageItem]
        ├── type: str        "heading" | "paragraph"
        ├── value: str       "Faculty members are entitled..."
        ├── md: str          "## Leave Policy"
        └── bbox: BoundingBox {x, y, w, h, confidence}

         ↓ chunker.py

Chunk
  ├── chunk_id: UUID
  ├── doc_name: str
  ├── page_number: int        ← NEVER LOST
  ├── section: str            ← NEVER LOST
  ├── section_level: int
  ├── text: str
  ├── char_start: int         450
  ├── char_end: int           ← character offsets for exact provenance
  ├── chunk_index: int
  └── strategy: ChunkStrategy FIXED|SECTION|HIERARCHICAL|SEMANTIC

         ↓ embedder.py + vector_store.py

Qdrant Point
  ├── id: chunk_id
  ├── vector: float[1536]
  └── payload: all Chunk fields above (minus chunk_id)

         ↓ retrieval

RetrievedSource (Normal RAG)
  ├── ...all Chunk fields...
  ├── dense_score: float
  ├── bm25_score: float
  ├── rrf_score: float
  └── rerank_score: float

GraphSource (Graph RAG)
  ├── entity_name: str
  ├── entity_type: str
  ├── doc_name, page_number, section, text_span
  ├── relationships: list[{relation, target, doc_name, page_number}]
  └── related_entities: list[{name, type}]

PageIndexSource
  ├── node_id: str
  ├── doc_name, section
  ├── page_number, start_page, end_page
  ├── summary: str
  └── text: str

         ↓ unified by API

SourceItem (API response, all modes)
  ├── source_num: int         1
  ├── doc_name: str
  ├── page_number: int        ← provenance
  ├── section: str            ← provenance
  └── text: str

         ↓ citation_validator.py

CitationGrade
  ├── claim: str              "Faculty receive 30 days annual leave"
  ├── source_num: int         1
  ├── grade: str              "GREEN" | "YELLOW" | "RED"
  └── reason: str             "Claim is directly supported by source text"
```

---

## Provenance Chain — End-to-End Traceability

```
LlamaParse JSON                   Faculty Handbook.pdf
page_number: 42                   (physical page 42)
    │
    ▼
PageDocument.page_number = 42
PageDocument.items[3].value = "Faculty members are entitled to 30 days..."
PageDocument.items[3].bbox = {x:72, y:380, w:468, h:60}
    │
    ▼
Chunk.page_number = 42
Chunk.section = "4.2 Annual Leave"
Chunk.char_start = 450
Chunk.char_end = 543
Chunk.text = "Faculty members are entitled to 30 days of annual leave..."
    │
    ▼
Qdrant payload[page_number=42, section="4.2 Annual Leave",
               char_start=450, char_end=543, text="..."]
    │
    ▼
SourceItem[source_num=1, page_number=42, section="4.2 Annual Leave"]
    │
    ▼
Answer: "Faculty receive 30 days annual leave [Source 1]"
    │
    ▼
CitationGrade: claim="Faculty receive 30 days annual leave"
               source_num=1
               grade="GREEN"
               reason="Directly supported: source states '30 days of annual leave'"
    │
    ▼
UI display: 🟢 [Source 1] → Page 42, Section 4.2, chars 450-543
```

---

## Ingestion Entry Points

```
ingest.py              → runs: load JSON → chunk → embed → push to Qdrant
ingest_graph.py        → runs: load JSON → extract entities → push to Neo4j
ask_pageindex.py       → on first run: build tree from PDF → cache to disk
                         on subsequent runs: load cached tree
```

## Query Entry Points (CLI)

```
ask.py             → Normal RAG query (no API server needed)
ask_graph.py       → Graph RAG query  (no API server needed)
ask_pageindex.py   → PageIndex query  (no API server needed)

api/main.py        → FastAPI server → serves all 3 modes via /query endpoint
frontend/          → React UI        → talks to FastAPI server
```
