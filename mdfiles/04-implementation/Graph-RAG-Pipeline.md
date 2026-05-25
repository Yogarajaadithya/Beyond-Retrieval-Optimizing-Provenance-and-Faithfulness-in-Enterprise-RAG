# Graph RAG Pipeline (Implementation)

**Tags**: #implementation #multi-doc

## Overview

The Graph RAG pipeline is our implementation of the [[Graph-RAG-Paradigm]]. It uses GPT-5.4 for entity-relationship extraction and Neo4j for graph storage, with [[Chunk-Enrichment]] from Qdrant to augment retrieved entities with full paragraph context.

Main files:
- [`src/graph_rag/pipeline.py`](../../src/graph_rag/pipeline.py) — orchestration + generation
- [`src/graph_rag/graph_retriever.py`](../../src/graph_rag/graph_retriever.py) — retrieval + chunk enrichment
- [`src/graph_rag/graph_store.py`](../../src/graph_rag/graph_store.py) — Neo4j CRUD
- [`src/graph_rag/entity_extractor.py`](../../src/graph_rag/entity_extractor.py) — see [[Entity-Extractor]]

## End-to-end flow at query time

```
User query
   ↓
GraphRetriever.retrieve(query)
   ↓
[1] Extract keywords (remove stopwords)
   ↓
[2] Neo4j search by keyword (matches entity.name OR entity.text_span)
       returns top-K raw entities
   ↓
[3] For each entity: fetch 1-hop subgraph
       (entity + all related entities + relationships)
   ↓
[4] Deduplicate by entity name (one entry per unique entity)
   ↓
[5] Enrich with chunks from Qdrant (page-filtered + doc-filtered)
       — replaces short text_span with full chunk text
   ↓
[6] Format as [Source N] blocks
   ↓
GraphRAGPipeline.query(query)
   ↓
[7] GPT-5.4 generates answer with inline citations
   ↓
Returns GraphRAGResult
```

## Key code files explained

### graph_retriever.py — retrieval orchestration

```python
class GraphRetriever:
    def __init__(self, top_k: int = 5):
        self.store = GraphStore()
        self.vector_store = VectorStore()  # for chunk enrichment
        self.top_k = top_k
        self._page_chunk_cache: dict[tuple[int, str], list[dict]] = {}
    
    def retrieve(self, query: str) -> GraphRetrievalResult:
        keywords = _extract_keywords(query)
        raw_results = self.store.search_by_keywords(keywords, top_k=self.top_k * 2)
        # ... dedup, fetch subgraphs, enrich with chunks, format
        return GraphRetrievalResult(...)
```

Notable: `_page_chunk_cache` is keyed by `(page, doc_name)` — critical for multi-doc correctness post the Fix B chunk enrichment fix.

### graph_store.py — Neo4j operations

```python
class GraphStore:
    def __init__(self):
        self.driver = GraphDatabase.driver(uri, auth=(username, password))
        self._setup_schema()  # creates index + constraint
    
    def _setup_schema(self):
        # CREATE CONSTRAINT entity_name IF NOT EXISTS
        # FOR (e:Entity) REQUIRE e.name IS UNIQUE
        ...
    
    def upsert_entity(self, entity: dict):
        # MERGE on name; provenance properties set ON CREATE only
        # ⚠️ This is the bug being fixed via lexical-graph rework
        ...
    
    def upsert_relationship(self, rel: dict):
        # MERGE relationship between two entities
        ...
    
    def search_by_keywords(self, keywords, top_k=5):
        # Cypher: WHERE toLower(e.name) CONTAINS toLower($kw)
        #         OR toLower(e.text_span) CONTAINS toLower($kw)
        # 1-hop subgraph returned per match
        ...
```

The `entity_name UNIQUE` constraint is the [[Provenance-Collapse]] bug's root: subsequent doc mentions of the same entity get silently merged with the first-ingested record.

### graph_retriever.py — `_enrich_with_chunks`

```python
def _enrich_with_chunks(self, sources):
    for source in sources:
        cache_key = (source.page_number, source.doc_name)
        if cache_key not in self._page_chunk_cache:
            chunks = self.vector_store.get_chunks_by_page(
                source.page_number,
                limit=8,
                doc_name=source.doc_name  # ← critical multi-doc fix
            )
            self._page_chunk_cache[cache_key] = chunks
        # ... use cached chunks; concatenate into source.text_span
```

See [[Chunk-Enrichment]] for the full story.

### pipeline.py — answer generation

```python
class GraphRAGPipeline:
    SYSTEM_PROMPT = """You are answering questions about University of Michigan 
    policy documents. Extract and present ALL relevant details — do not 
    summarise away useful information. Cite sources inline."""
    
    def query(self, query: str, top_k: int = 5) -> GraphRAGResult:
        result = self.retriever.retrieve(query)
        # Call GPT-5.4 with [Source N] context blocks
        # Track tokens: prompt_tokens, completion_tokens, llm_calls
        return GraphRAGResult(...)
```

Notable: the system prompt was tuned to **not summarize** — it explicitly says "Extract and present ALL relevant details — do not summarise away useful information." Earlier versions had "Be concise" which caused thin answers.

## Data structures

```python
@dataclass
class GraphSource:
    entity_name: str
    entity_type: str
    doc_name: str
    page_number: int
    section: str
    text_span: str         # gets replaced by chunk text after enrichment
    relationships: list[dict] = []
    related_entities: list[dict] = []

@dataclass
class GraphRetrievalResult:
    query: str
    keywords: list[str]
    sources: list[GraphSource]
    context_text: str       # formatted [Source N] blocks ready for LLM

@dataclass
class GraphRAGResult:
    query: str
    answer: str
    keywords: list[str]
    sources: list[GraphSource]
    retrieval_latency_ms: float
    llm_calls: int
    prompt_tokens: int
    completion_tokens: int
```

## Latency characteristics

Measured during diagnostic runs:

| Stage | Typical latency |
|---|---|
| Keyword extraction | <10 ms |
| Neo4j keyword search | ~50–200 ms |
| Subgraph traversal (per entity) | ~30–100 ms |
| Chunk enrichment (Qdrant scroll per (page,doc)) | ~50–200 ms |
| Context formatting | <10 ms |
| GPT-5.4 generation | ~1.5–3 s |
| **Total** | **~0.5–2 s for retrieval; ~2–5 s with generation** |

## Known limitations (status)

| Limitation | Where | Status |
|---|---|---|
| [[Provenance-Collapse]] — entity uniqueness by name | `upsert_entity` in graph_store.py | **Fixing** via [[2026-05-13_lexical-graph-rework-option-b]] |
| Keyword false positives | `search_by_keywords` Cypher | Paradigm limitation — documented in [[2026-05-11_six-paradigm-failure-modes]] |
| Body-text rules invisible | extraction-side limitation | Paradigm limitation — see [[Body-Text-Rule-Limitation]] |
| Chunk enrichment provenance-driven | `_enrich_with_chunks` | Fixed by lexical-graph rework |
| Section-match heuristic in enrichment | `_enrich_with_chunks` | Prefers chunks whose section matches; falls back if none — minor |

## CLI entry point

[`ask_graph.py`](../../ask_graph.py) at project root — interactive REPL for Graph RAG mode. Loads pipeline, runs queries, displays answers with citation validation.

## Why this implementation matters

Graph RAG is the **structural alternative** in the thesis comparison. Its implementation choices (entity-extraction-based KG, LLM-as-extractor, MERGE-on-name, chunk enrichment from Qdrant) reflect the canonical textbook approach to Graph RAG circa 2023–2024. The thesis's findings about its limitations are specifically about this canonical approach — not "Graph RAG could never work" but "the standard implementation has these limitations."

After the lexical-graph rework, this implementation will match the neo4j-graphrag-python pattern — the production-grade reference.

## Related concepts

- [[Graph-RAG-Paradigm]]
- [[Provenance-Collapse]]
- [[Body-Text-Rule-Limitation]]
- [[Chunk-Enrichment]]
- [[Lexical-Graph-Schema]] (the upcoming rework)

## See also

- Implementation: [[Entity-Extractor]], [[Graph-Store-Neo4j]]
- Findings: [[2026-05-11_graph-rag-doc-1-reingested]], [[2026-05-13_2-3-vote-query-failure-trace]]
