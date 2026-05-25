# Cormack, Clarke & Buettcher 2009 — Reciprocal Rank Fusion

**Tags**: #citation

## BibTeX

```bibtex
@inproceedings{cormack2009reciprocal,
  title={Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods},
  author={Cormack, Gordon V. and Clarke, Charles L.A. and Buettcher, Stefan},
  booktitle={Proceedings of the 32nd International ACM SIGIR Conference on Research and Development in Information Retrieval (SIGIR)},
  year={2009},
  pages={758--759},
  doi={10.1145/1571941.1572114}
}
```

## Summary

The original 2009 SIGIR short paper introducing **Reciprocal Rank Fusion (RRF)** — a hyperparameter-light technique for combining multiple retrieval rankings into a single fused ranking. The formula:

```
rrf_score(item) = Σ over rankings r:  1 / (k + rank_r(item))
```

with `k = 60` as the default constant. The paper shows RRF outperforms Condorcet and individual rank-learning methods on TREC benchmarks.

## Why we cite it

### As the canonical citation for our fusion mechanism

Our [[Reciprocal-Rank-Fusion]] implementation uses exactly this formula with `k=60`. Cormack et al. 2009 is the **definitive citation** for the technique.

### As justification for choosing RRF over alternatives

The paper's key finding — RRF outperforms more complex alternatives despite being hyperparameter-light — is the basis for our choice over:
- Linear weighted sum (requires score normalization + tuning)
- Borda count (doesn't handle missing items)
- Z-score normalization + sum (score-distribution-sensitive)

In our [[Normal-RAG-Pipeline]] ablation, RRF is one of the configurable stages (`use_fusion=True/False`). Citing Cormack et al. justifies why we use RRF specifically.

## What the thesis cites it for specifically

1. **Methodology chapter**: cite when describing the dense + BM25 fusion stage in [[Normal-RAG-Pipeline]]
2. **Background / Related Work**: position RRF as a 15+ year mature technique with strong empirical support
3. **Ablation**: cite when reporting "with vs without RRF fusion" experiments

## The 16-year-mature technique

RRF was introduced in 2009 and has been a SIGIR-standard tool ever since. It's used by:
- Anthropic's Contextual Retrieval ([[Anthropic-2024-Contextual-Retrieval]])
- Neo4j's HybridRetriever (vector + Lucene full-text)
- LangChain / LlamaIndex defaults
- Most modern hybrid-RAG implementations

The technique's longevity and breadth of adoption is itself a justification for using it.

## Related concepts

- [[Reciprocal-Rank-Fusion]]
- [[Vector-RAG-Paradigm]]
- [[Normal-RAG-Pipeline]]

## See also

- [[Anthropic-2024-Contextual-Retrieval]] — modern empirical evidence of RRF + BM25 + dense combination working well
- [[Reimers-2019-Sentence-BERT]] — the cross-encoder reranker that follows RRF in our pipeline
