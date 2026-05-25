# Sarmah et al. 2024 — HybridRAG

**Tags**: #citation

## BibTeX

```bibtex
@inproceedings{sarmah2024hybridrag,
  title={HybridRAG: Integrating Knowledge Graphs and Vector Retrieval Augmented Generation for Efficient Information Extraction},
  author={Sarmah, Bhaskarjit and others},
  booktitle={Proceedings of the 5th ACM International Conference on AI in Finance (ICAIF)},
  year={2024},
  eprint={2408.04948},
  archivePrefix={arXiv},
  url={https://arxiv.org/abs/2408.04948}
}
```

## Summary

2024 paper from BlackRock (financial services) explicitly evaluating the **hybrid** combination of Graph RAG + Vector RAG on financial documents. The key empirical claim:

> "GraphRAG generally underperforms in chunk-level text retrieval"

The hybrid combination outperforms either approach alone for typical financial-QA tasks.

## Why we cite it

### As the academic statement of the hybrid pattern

Sarmah et al. is one of the few **peer-reviewed** papers explicitly advocating for hybrid Graph + Vector retrieval. The Anthropic blog ([[Anthropic-2024-Contextual-Retrieval]]) is industry-only; this is the academic counterpart on the same insight, with empirical validation on financial QA.

### As confirmation that pure Graph RAG underperforms on chunk-level lookup

The quote "GraphRAG generally underperforms in chunk-level text retrieval" is directly applicable to our 2/3-vote query failure ([[2026-05-13_2-3-vote-query-failure-trace]]) — which is exactly a chunk-level text-retrieval task (the rule is in body text).

This is a citable, peer-reviewed precedent for our paradigm-level finding.

## What the thesis cites it for specifically

1. **Related Work chapter**: as the academic statement of the hybrid pattern
2. **Findings chapter**: cite when noting that our 2/3-vote failure is consistent with Sarmah et al.'s broader finding that pure Graph RAG underperforms on chunk-level retrieval
3. **Discussion chapter**: if hybrid retrieval is added as a 4th comparator or ablation

## Quotable phrase

Direct quotation for the thesis:

> "GraphRAG generally underperforms in chunk-level text retrieval" (Sarmah et al., ICAIF 2024)

This is paradigm-supportive: confirms our finding is consistent with prior peer-reviewed work, not idiosyncratic to our implementation.

## Related concepts

- [[Hybrid-Graph-Vector-Retrieval]]
- [[Graph-RAG-Paradigm]]
- [[Body-Text-Rule-Limitation]] — Sarmah's finding generalizes our specific case

## See also

- [[Anthropic-2024-Contextual-Retrieval]] — industry equivalent of similar findings
- Related: Han et al., "A Systematic Evaluation of Graph and Hybrid RAG" (arXiv:2502.11371, 2025) — extends the comparison across QA benchmarks
- Related: Xiang et al., GraphRAG-Bench (arXiv:2506.05690, 2025) — "When to use Graphs in RAG" — empirical evidence that pure Graph RAG underperforms vanilla RAG on single-chunk-lookup queries
- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]] §Q4
