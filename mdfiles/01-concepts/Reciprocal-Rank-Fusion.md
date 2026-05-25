# Reciprocal Rank Fusion (RRF)

**Tags**: #provenance

## Definition

**Reciprocal Rank Fusion (RRF)** is a score-fusion technique for combining multiple ranking systems into a single unified ranking. It's hyperparameter-light (one constant `k`), agnostic to underlying score distributions, and empirically robust across heterogeneous retrievers. Used in our [[Vector-RAG-Paradigm]] to merge dense (Qdrant cosine) and sparse (BM25) retrieval into one ranked list before passing to the [[Cross-Encoder-Reranking]].

## The formula

For each item `i` that appears in any retriever's top-K:

```
rrf_score(i) = Σ over retrievers r:  1 / (k + rank_r(i))
```

Where:
- `rank_r(i)` is item `i`'s rank in retriever `r` (1 = top, 2 = second, etc.)
- `k` is a constant (we use `k = 60`, the default from Cormack et al. 2009)
- Items not in a retriever's top-K contribute 0 from that retriever

Final ranking: sort all items by descending `rrf_score`.

## Why RRF over other fusion methods

| Method | Tradeoff |
|---|---|
| **RRF** | Hyperparameter-free (only `k`); robust to score distribution shifts; widely deployed |
| **Linear weighted sum (α·dense + β·sparse)** | Requires score normalization + tuning α/β per corpus; brittle |
| **Borda count** | Position-based but doesn't handle missing items gracefully |
| **Z-score / min-max normalization + sum** | Score-distribution-sensitive; needs recalibration when retrievers change |

RRF works because the `1/(k+rank)` curve naturally down-weights deep positions (rank 20 contributes 1/80 ≈ 0.0125) while keeping top positions distinct (rank 1 contributes 1/61 ≈ 0.016, rank 2 contributes 1/62 ≈ 0.0161). The constant `k` smooths the curve so rank 1 isn't disproportionately dominant.

## How we use it

Implementation in [`src/normal_rag/rank_fusion.py`](../../src/normal_rag/rank_fusion.py) — `RRFusion.fuse()`.

Flow within [[Normal-RAG-Pipeline]]:

```
Query
  ↓
Dense retrieval (Qdrant, top-K = 10)        Sparse retrieval (BM25, top-K = 10)
        ↘                                       ↙
              RRF fusion (k=60)
                    ↓
        Merged candidates (top-K = 10)
                    ↓
        Cross-encoder reranker
```

The output of fusion is what feeds the [[Cross-Encoder-Reranking]] stage.

## Implementation note

Each retriever returns a list of dicts with `chunk_id`. RRF tracks each `chunk_id` by:
1. Its rank in dense (or `infinity` if not present)
2. Its rank in BM25 (or `infinity` if not present)
3. Compute `rrf_score = 1/(60+rank_dense) + 1/(60+rank_bm25)`
4. Sort all unique `chunk_id`s by descending `rrf_score`

The merged result preserves the `chunk_id` plus a `source_ranks` list (which retrievers contributed and at what rank) — useful for diagnostic logging.

## Why it matters

RRF is the **fusion mechanism** for our Normal RAG. The thesis ablation will compare:
- Dense only (no fusion needed)
- Dense + BM25 (no fusion)
- Dense + BM25 + RRF (our default)
- Dense + BM25 + RRF + reranker (current production)

Each step adds a measurable lift in retrieval metrics. Per published results (Anthropic Contextual Retrieval, 2024), BM25 + RRF reduces top-20 failure rate by **49%** vs. dense-only, and adding reranking further reduces it to **67%**.

## A subtle multi-doc consideration

After the [[Per-Doc-Diversification]] step (fix #3 from upgrade.md §13), RRF output flows into the reranker, which then flows into diversification. RRF itself doesn't know about doc diversity — it just merges by rank. Diversification operates on the post-rerank scores. This separation works because RRF runs over candidates that already span multiple docs (dense and BM25 both look across the full Qdrant collection).

## Citations

- [[Cormack-2009-RRF]] — the original RRF paper (Cormack, Clarke & Buettcher, SIGIR 2009)
- [[Anthropic-2024-Contextual-Retrieval]] — empirical evidence of 49–67% top-20 failure reduction with BM25 + dense fusion
- [[Reimers-2019-Sentence-BERT]] — cross-encoder rerankers commonly paired with RRF

## Related concepts

- [[Vector-RAG-Paradigm]] — the paradigm this serves
- [[Cross-Encoder-Reranking]] — the post-fusion stage
- [[Per-Doc-Diversification]] — applied after reranker (which itself follows RRF)

## See also

- Implementation: [`src/normal_rag/rank_fusion.py`](../../src/normal_rag/rank_fusion.py)
