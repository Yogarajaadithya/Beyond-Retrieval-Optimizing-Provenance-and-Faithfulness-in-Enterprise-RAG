# Vector Store (Qdrant) — Implementation

**Tags**: #implementation

## Overview

Qdrant Cloud is our vector database for [[Vector-RAG-Paradigm]]. It stores all chunks (~702 across 3 docs) with 1536-dim embeddings (text-embedding-ada-002) and rich payload metadata for provenance.

Main file: [`src/storage/vector_store.py`](../../src/storage/vector_store.py).

## Collection schema

**Collection name**: `faculty_handbook` (configurable via `QDRANT_COLLECTION` env var)
**Vector dimension**: 1536 (ada-002)
**Distance metric**: COSINE

### Payload per point

```python
{
    "chunk_id": str,           # UUID per chunk (separate from Qdrant point ID)
    "doc_name": str,           # source document
    "page_number": int,        # exact page
    "section": str,            # section heading context
    "section_level": int,      # heading depth (H1=1, H2=2, ...)
    "text": str,               # chunk content
    "char_start": int,         # char offset within page (for span-level provenance)
    "char_end": int,
    "chunk_index": int,        # ordinal within doc
    "strategy": str,           # which chunking strategy produced it
}
```

Every point carries full provenance — this is what enables the thesis's char-offset-level provenance claim ([[LlamaParse-As-Provenance-Source]]).

## Payload indexes

For multi-doc filtering, two indexes were added during the multi-doc upgrade ([[2026-05-13_lexical-graph-rework-option-b|adjacent context]]):

1. **`doc_name`** — keyword index, enables `Filter(must=[FieldCondition(key='doc_name', match=MatchValue(value=...))])`
2. **`page_number`** — integer index, enables filtering by page (added because multi-condition filters need it on both keys)

Created via:
```python
client.create_payload_index(
    collection_name='faculty_handbook',
    field_name='doc_name',
    field_schema='keyword',
)
client.create_payload_index(
    collection_name='faculty_handbook',
    field_name='page_number',
    field_schema='integer',
)
```

Without these, multi-doc retrieval would fail with `Index required but not found` errors on filter queries.

## Key operations

### Upsert chunks at ingestion

```python
def upsert(self, chunks: list[Chunk], embeddings: list[list[float]]):
    points = [
        PointStruct(
            id=str(uuid.uuid4()),                # Qdrant point ID (random UUID)
            vector=embedding,
            payload={
                "chunk_id": chunk.chunk_id,       # our chunk UUID (different from point ID)
                "doc_name": chunk.doc_name,
                "page_number": chunk.page_number,
                "section": chunk.section,
                # ... full provenance
            }
        )
        for chunk, embedding in zip(chunks, embeddings)
    ]
    # Batched upsert (100 at a time)
    for batch in chunks_of(points, 100):
        client.upsert(collection_name='faculty_handbook', points=batch)
```

Note: random UUIDs as point IDs mean **every upsert call adds fresh points** — never collides with existing data. This is what enables incremental doc-by-doc ingestion (each new doc just appends).

### Search by vector (for Normal RAG)

```python
def search(self, query_vector, top_k=5, filter_doc=None):
    query_filter = None
    if filter_doc:
        query_filter = Filter(
            must=[FieldCondition(key="doc_name", match=MatchValue(value=filter_doc))]
        )
    
    results = self.client.query_points(
        collection_name='faculty_handbook',
        query=query_vector,
        limit=top_k,
        query_filter=query_filter,
        with_payload=True,
    ).points
    
    return [{"score": hit.score, ...} for hit in results]
```

Returns dicts with `score` + full payload (doc_name, page, section, text, char_start, char_end, etc.).

### Get chunks by page (for Graph RAG chunk enrichment)

```python
def get_chunks_by_page(self, page_number, limit=10, doc_name=None):
    conditions = [FieldCondition(key="page_number", match=MatchValue(value=page_number))]
    if doc_name:
        conditions.append(FieldCondition(key="doc_name", match=MatchValue(value=doc_name)))
    page_filter = Filter(must=conditions)
    
    results, _ = self.client.scroll(
        collection_name='faculty_handbook',
        scroll_filter=page_filter,
        limit=limit,
        with_payload=True,
        with_vectors=False,
    )
    return [...]
```

The `doc_name=None` default preserves backward compatibility; new multi-doc code always passes `doc_name=source.doc_name` (see [[Chunk-Enrichment]]).

## Operational notes

### Free tier suspension

Qdrant Cloud's free tier suspends clusters after periods of inactivity. Per [memory.md](../../memory.md):

> "Free tier clusters get SUSPENDED after inactivity — reactivate at cloud.qdrant.io dashboard before running anything"

We've hit this several times during development. The recovery is a 1-click reactivation from the dashboard.

### Cluster sizing

Current cluster: `Thesis` (free tier on AWS eu-central-1)
- 4 GiB disk
- 1 GiB RAM
- 0.5 vCPU
- Version 1.17.1

Capacity at full 10-doc scope (estimated):
- ~6,000 chunks total
- ~9 MB vectors (6,000 × 1536 × 4 bytes)
- ~150 MB on disk (vectors + HNSW index + payload)
- ~200 MB RAM at peak

Free tier handles this easily; no upgrade planned.

### Authentication

URL + API key in `.env`:
```
QDRANT_URL=https://...aws.cloud.qdrant.io:6333
QDRANT_API_KEY=eyJhbGci...
```

Sensitive. Replaced with placeholders during git push (see [[2026-05-13_documentation-folder-structure|.env handling]]).

## Performance characteristics

- **Search latency**: ~50–100 ms typical (1 vector × 6000 points)
- **Scroll latency**: ~30–100 ms per page (filter-based)
- **Upsert latency**: ~200 ms per batch of 100 chunks (mostly network)

## Related concepts

- [[Vector-RAG-Paradigm]]
- [[Hierarchical-Chunking]] (produces the chunks stored here)
- [[Chunk-Enrichment]] (uses `get_chunks_by_page`)

## See also

- Implementation: [[Normal-RAG-Pipeline]], [[Document-Loader]]
- Concept: [[LlamaParse-As-Provenance-Source]]
