# Normal RAG Pipeline (Implementation)

**Tags**: #implementation

## Overview

The Normal RAG pipeline is our implementation of the [[Vector-RAG-Paradigm]]. It chains five retrieval stages plus a sixth diversification stage to produce ranked source chunks for the answer LLM.

Main file: [`src/normal_rag/pipeline.py`](../../src/normal_rag/pipeline.py).

## Pipeline class

```python
class NormalRAGPipeline:
    def __init__(
        self,
        use_bm25: bool = True,
        use_fusion: bool = True,
        use_reranker: bool = True,
        candidate_k: int = 10,
        final_top_k: int = 5,
        rrf_k: int = 60,
    ):
        ...
```

Configuration flags exist so ablation runs can selectively disable stages (e.g., `use_bm25=False` for the "dense only" baseline).

## End-to-end flow

```
retrieve(query, top_k=5)
   ↓
Step 1: Embed query (ada-002 → 1536-d)
   ↓
Step 2: Dense retrieval (Qdrant cosine, top candidate_k)
   ↓
Step 3: BM25 sparse retrieval (top candidate_k) — optional
   ↓
Step 4: RRF fusion (k=60) — optional
   ↓
Step 5: Cross-encoder reranker scores ALL candidates — optional
   ↓
Step 6: Per-doc diversification (60% cap)
   ↓
Build NormalRAGResult with sources + timing
```

## Components used

| Component | File | Role |
|---|---|---|
| Query embedding | [`src/embedding/embedder.py`](../../src/embedding/embedder.py) | Azure OpenAI ada-002 |
| Dense retrieval | [`src/storage/vector_store.py`](../../src/storage/vector_store.py) | [[Vector-Store-Qdrant]] |
| BM25 sparse | [`src/normal_rag/sparse_retriever.py`](../../src/normal_rag/sparse_retriever.py) | rank_bm25 over chunks |
| RRF fusion | [`src/normal_rag/rank_fusion.py`](../../src/normal_rag/rank_fusion.py) | [[Reciprocal-Rank-Fusion]] |
| Reranker | [`src/normal_rag/reranker.py`](../../src/normal_rag/reranker.py) | [[Cross-Encoder-Reranking]] (ms-marco-MiniLM-L-6-v2) |
| Diversification | inline `_diversify_by_doc` | [[Per-Doc-Diversification]] |

## Multi-doc fix (Fix #3)

**Originally** the reranker emitted only `top_k` candidates. After the [[2026-05-11_diagnostic-suite-fixes|Fix #3]], the reranker scores ALL candidates and a separate `_diversify_by_doc` step picks `top_k` with a 60% per-doc soft cap. See [[Per-Doc-Diversification]] for the algorithm.

```python
# Step 5: Reranker scores ALL candidates (was: only top_k)
reranked = self.reranker.rerank(query, candidates, top_k=len(candidates))

# Step 6 (NEW): Diversify
final_results = self._diversify_by_doc(reranked, final_k)
```

## Data structures

```python
@dataclass
class RetrievedSource:
    chunk_id: str
    doc_name: str
    page_number: int
    section: str
    section_level: int
    text: str
    char_start: int
    char_end: int
    # Scores populated by the relevant stage
    dense_score: float = 0.0
    bm25_score: float = 0.0
    rrf_score: float = 0.0
    rerank_score: float = 0.0
    title_boost: float = 0.0
    final_score: float = 0.0
    source_ranks: list[int] = field(default_factory=list)

@dataclass
class NormalRAGResult:
    query: str
    sources: list[RetrievedSource]
    latency_embed_ms: float = 0.0
    latency_dense_ms: float = 0.0
    latency_bm25_ms: float = 0.0
    latency_fusion_ms: float = 0.0
    latency_rerank_ms: float = 0.0
    latency_total_ms: float = 0.0
```

Every `RetrievedSource` carries full provenance (`doc_name`, `page_number`, `section`, `char_start`, `char_end`) and all per-stage scores — critical for ablation analysis and provenance reporting.

## Latency characteristics

Measured during diagnostic runs (multi-doc state):

| Stage | Typical latency |
|---|---|
| Embed query | ~100 ms |
| Dense retrieval (Qdrant) | ~50–100 ms |
| BM25 sparse | ~50 ms |
| RRF fusion | <10 ms |
| Cross-encoder reranker | ~100–300 ms (depends on candidate count) |
| Diversification | <5 ms |
| **Total** | **~1.0–1.4 s** |

Per-query latency includes everything except the answer-generation LLM call (which is added separately when called via the API).

## CLI entry point

[`ask.py`](../../ask.py) at project root — interactive REPL. Loads the pipeline once and runs queries against it with citation validation + RAGAS evaluation.

## Why this implementation matters

Normal RAG is the **baseline** the thesis compares Graph RAG and PageIndex against. Its sophistication (5 retrieval stages + diversification) makes the comparison harder — we're not pitting Vector RAG's simplest version against the others. This is important because:

> "If we used a naive single-stage Vector RAG and showed Graph RAG / PageIndex win, the comparison would be unfair. By using a multi-stage Vector RAG with industry-standard components (dense + BM25 + RRF + reranker), we ensure the comparison reveals genuine paradigm differences, not implementation gaps."

## Related concepts

- [[Vector-RAG-Paradigm]]
- [[Hierarchical-Chunking]] (the chunking strategy this pipeline retrieves from)
- [[Chunk-Enrichment]] (used by Graph RAG, references our chunks)
- [[Reciprocal-Rank-Fusion]]
- [[Cross-Encoder-Reranking]]
- [[Per-Doc-Diversification]]

## See also

- Decision: [[2026-05-11_diagnostic-suite-fixes]]
- Finding: [[2026-05-11_six-paradigm-failure-modes]]
