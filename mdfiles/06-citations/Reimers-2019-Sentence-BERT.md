# Reimers & Gurevych 2019 — Sentence-BERT

**Tags**: #citation

## BibTeX

```bibtex
@inproceedings{reimers2019sentence,
  title={Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks},
  author={Reimers, Nils and Gurevych, Iryna},
  booktitle={Proceedings of the 2019 Conference on Empirical Methods in Natural Language Processing (EMNLP)},
  year={2019},
  url={https://arxiv.org/abs/1908.10084}
}
```

Library: https://www.sbert.net/ (sentence-transformers)

## Summary

The 2019 paper introducing **Sentence-BERT**, the foundational technique for fine-tuning BERT to produce semantically-meaningful sentence embeddings. Also covers the **cross-encoder** architecture used by our [[Cross-Encoder-Reranking]] — cross-encoders score (query, candidate) pairs jointly for sharper relevance, at the cost of being slower than bi-encoders.

The sentence-transformers library that came out of this work is the source of our reranker model: `cross-encoder/ms-marco-MiniLM-L-6-v2`.

## Why we cite it

### As the foundational citation for cross-encoder reranking

Our [[Normal-RAG-Pipeline]] uses cross-encoder reranking as a standard component. Reimers & Gurevych 2019 is the canonical citation for:
- The cross-encoder vs bi-encoder distinction
- Why two-stage retrieval (bi-encoder retrieves, cross-encoder reranks) is the dominant production pattern
- The sentence-transformers library that hosts our specific model

### As context for paradigm comparison fairness

The thesis comparison ([[Vector-RAG-Paradigm]] vs [[Graph-RAG-Paradigm]] vs [[PageIndex-Paradigm]]) is only fair if the Vector RAG baseline includes industry-standard components. Cross-encoder reranking is industry-standard — citing Reimers & Gurevych positions our Vector RAG as a credible baseline, not a naive one.

## What the thesis cites it for specifically

1. **Methodology chapter**: when describing the [[Normal-RAG-Pipeline]] architecture; cite as the foundational reference for cross-encoder reranking
2. **Implementation**: cite the sentence-transformers library and specific model
3. **Related Work / Background**: position cross-encoder reranking in the lineage from BERT through modern retrieval systems

## Specific model

We use `cross-encoder/ms-marco-MiniLM-L-6-v2`:
- 22M parameters (tiny)
- Fast on CPU (~30–100ms for 10 candidates × 200-token chunks)
- Trained on MS-MARCO Passage Ranking benchmark
- Available on HuggingFace via sentence-transformers

## Related concepts

- [[Cross-Encoder-Reranking]]
- [[Vector-RAG-Paradigm]]
- [[Normal-RAG-Pipeline]]

## See also

- Related: Nogueira & Cho, "Passage Re-ranking with BERT" (arXiv:1901.04085) — foundational paper for using BERT for passage reranking
- [[Cormack-2009-RRF]] — what feeds the reranker
