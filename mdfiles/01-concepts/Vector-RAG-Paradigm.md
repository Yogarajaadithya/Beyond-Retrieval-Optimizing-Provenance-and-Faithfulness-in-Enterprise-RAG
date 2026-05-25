# Vector RAG Paradigm

**Tags**: #paradigm #provenance

## Definition

Vector RAG (also called Normal RAG, Dense RAG) is the standard retrieval-augmented generation paradigm: documents are chunked, each chunk is embedded as a high-dimensional vector, and at query time the user's question is embedded and matched against chunk vectors by similarity (cosine, dot-product). The top-K most similar chunks are passed to an LLM as context for answer generation.

Our system extends the baseline with **sparse retrieval (BM25)**, **rank fusion (Reciprocal Rank Fusion)**, **neural reranking (cross-encoder)**, and **per-doc diversification** to mitigate paradigm-specific weaknesses observed at multi-doc scale.

## How we use it

Our Normal RAG pipeline is in [`src/normal_rag/pipeline.py`](../../src/normal_rag/pipeline.py). See [[Normal-RAG-Pipeline]] for full implementation details.

End-to-end flow:

```
User query
   ↓
Embed query (Azure OpenAI ada-002, 1536-d)
   ↓
Dense retrieval (Qdrant cosine search, top-K candidates)
   +
Sparse retrieval (BM25 over chunk text)
   ↓
Reciprocal Rank Fusion (merge dense + BM25 rankings)
   ↓
Cross-encoder reranker (ms-marco-MiniLM-L-6-v2)
   ↓
Per-doc diversification (60% per-doc soft cap)
   ↓
Top-K final results → GPT-5.4 generation
```

Key implementations:
- Dense retrieval: [[Vector-Store-Qdrant]]
- BM25: [[Chunker-Strategies]] (sparse_retriever.py)
- RRF: [[Reciprocal-Rank-Fusion]]
- Reranking: [[Cross-Encoder-Reranking]]
- Diversification: [[Per-Doc-Diversification]]

## Why it matters

Vector RAG is the **baseline** the thesis evaluates against. Two paradigm-level strengths:
- **Local fact retrieval**: dense embeddings reward semantic proximity between query and source paragraph
- **Definitional queries**: tight match to definition language is exactly what embeddings encode well

Two paradigm-level weaknesses revealed in our diagnostics:
- **No per-doc diversity by default** — reranker can pull all top-K from one doc when query terms are doc-specific (fixed via [[Per-Doc-Diversification]])
- **Negation / scope-sensitive queries** — negation gets buried in dense embeddings

See [[2026-05-11_six-paradigm-failure-modes]] for diagnostic evidence.

## Strengths and weaknesses (thesis-relevant)

| Strength | Why |
|---|---|
| Local fact lookups | Dense embedding matches the exact paragraph; reranker further sharpens |
| Definitional queries | Tight semantic similarity to definition language |
| Robust to entity-extraction failures | No upstream extraction required — chunks are atomic |

| Weakness | Why |
|---|---|
| Multi-hop synthesis | Answers in non-contiguous sections are hard to combine |
| Negation queries ("which X are NOT eligible?") | Negation is poorly encoded in dense embeddings |
| Per-doc dominance | Without diversification, reranker can cluster top-K in one doc |

## Predicted winning archetypes

Per [[Query-Archetype-Taxonomy]], Vector RAG predicts as the winner for:
- **Local fact** (single-paragraph answer)
- **Definitional** (matches definition language tightly)

## Citations

- Standard baseline: [[Lewis-2020-RAG]] (the original RAG paper)
- BM25 baseline: [[Robertson-2009-BM25]]
- Cross-encoder reranking: [[Reimers-2019-Sentence-BERT]]

## Related concepts

- [[Graph-RAG-Paradigm]] — alternative paradigm based on entity-relationship traversal
- [[PageIndex-Paradigm]] — alternative paradigm based on structural reasoning
- [[Chunk-Enrichment]] — Graph RAG uses Vector RAG's chunks as enrichment at query time
- [[Hybrid-Graph-Vector-Retrieval]] — production pattern that combines both

## See also

- Implementation: [[Normal-RAG-Pipeline]]
- Findings: [[2026-05-11_six-paradigm-failure-modes]], [[2026-05-13_2-3-vote-query-failure-trace]]
