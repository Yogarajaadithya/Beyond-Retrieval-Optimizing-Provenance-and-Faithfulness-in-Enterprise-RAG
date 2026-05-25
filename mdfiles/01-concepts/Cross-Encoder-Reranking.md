# Cross-Encoder Reranking

**Tags**: #provenance

## Definition

**Cross-encoder reranking** is a two-stage retrieval refinement: after a fast first-stage retriever produces candidate chunks (top-K), a slower but more accurate cross-encoder model re-scores each `(query, candidate)` pair to produce a final ranking. The cross-encoder takes both query and candidate together as input and outputs a single relevance score, capturing interaction signals that bi-encoders (used in [[Vector-RAG-Paradigm]]) miss.

Our cross-encoder: `cross-encoder/ms-marco-MiniLM-L-6-v2` from sentence-transformers — a small, fast model trained on MS-MARCO query-passage relevance.

## Why cross-encoders are more accurate than bi-encoders

- **Bi-encoder** (used for dense retrieval): query and chunk encoded independently → vectors compared by cosine similarity. Fast (vectors precomputed) but cannot capture word-level interactions between query and chunk.
- **Cross-encoder**: query and chunk concatenated as input to a transformer → single forward pass produces a relevance score. Slow (no precomputation possible) but captures fine-grained interaction signals.

For a corpus of millions of documents, bi-encoders are the only option (you can't run a cross-encoder over millions of pairs per query). The standard pattern is: bi-encoder retrieves top-K (e.g., 10–100); cross-encoder reranks them.

## How we use it

Implementation in [`src/normal_rag/reranker.py`](../../src/normal_rag/reranker.py) — `Reranker.rerank()`.

Flow within [[Normal-RAG-Pipeline]]:

```
Query
  ↓
Dense + BM25 + RRF fusion → top-10 candidates
  ↓
Cross-encoder: for each candidate, score(query, candidate.text)
  ↓
Sort by descending rerank_score → re-ranked top-10
  ↓
Per-doc diversification → final top-5
```

**Important detail post-multi-doc fix**: per [[Per-Doc-Diversification]], the reranker now scores **all** candidates (not just top-K) so the diversification step has the full pool to choose from. Previously the reranker emitted only top-K, then diversification couldn't recover diversity if all top-K were one doc.

## Performance characteristics

- **Latency**: ~30–100ms for 10 candidates × 200-token chunks on a CPU (the model is tiny — 22M params)
- **Memory**: ~120 MB model on disk; minor RAM during inference
- **First-load**: ~2–3 seconds to load weights into memory; we lazy-load once per pipeline instance

## Cross-encoder quirks

We use the `BertForSequenceClassification` variant of the model. Loading produces a benign warning:

```
[BertForSequenceClassification LOAD REPORT]
bert.embeddings.position_ids | UNEXPECTED
```

This is a known artifact of newer transformers versions reading older model weights — the `position_ids` buffer is registered differently. **Functionally harmless**; the model produces correct scores.

## Why we don't use a larger reranker

The MS-MARCO MiniLM model is small and fast. Larger rerankers (e.g., `cross-encoder/ms-marco-electra-base` or `BAAI/bge-reranker-large`) score higher on benchmarks but:
- 10–50× slower
- Marginal accuracy gains on our domain (university policies)
- Not yet ablated — could be a useful experiment

The thesis could include a reranker-size ablation, but it's not currently planned (limited marginal value).

## Why it matters

Cross-encoder reranking is a **standard ingredient** in modern RAG. The thesis's [[Vector-RAG-Paradigm]] baseline uses it; the ablation (12 experiments planned) includes "dense + BM25 + fusion + reranker" as one variant.

Per published numbers (Anthropic Contextual Retrieval, 2024), adding a cross-encoder reranker on top of dense + BM25 reduces top-20 chunk failure rate from **49% reduction** (just hybrid retrieval) to **67% reduction** (hybrid + rerank). The reranker is a major recall-improvement step.

## Citations

- [[Reimers-2019-Sentence-BERT]] — sentence-transformers library and cross-encoder pattern
- [[Nogueira-2019-MS-MARCO-Passage]] — MS-MARCO Passage Reranking with BERT; the model lineage we use
- [[Anthropic-2024-Contextual-Retrieval]] — empirical 49% → 67% improvement with reranker

## Related concepts

- [[Vector-RAG-Paradigm]] — paradigm this serves
- [[Reciprocal-Rank-Fusion]] — what feeds the reranker
- [[Per-Doc-Diversification]] — what runs after the reranker

## See also

- Implementation: [`src/normal_rag/reranker.py`](../../src/normal_rag/reranker.py)
