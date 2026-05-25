# Gutiérrez et al. 2024 — HippoRAG / HippoRAG 2

**Tags**: #citation

## BibTeX

```bibtex
@inproceedings{gutierrez2024hipporag,
  title={HippoRAG: Neurobiologically Inspired Long-Term Memory for Large Language Models},
  author={Guti{\'e}rrez, Bernal Jim{\'e}nez and Shu, Yiheng and Gu, Yu and Yasunaga, Michihiro and Su, Yu},
  booktitle={Advances in Neural Information Processing Systems (NeurIPS)},
  year={2024},
  eprint={2405.14831},
  archivePrefix={arXiv},
  url={https://arxiv.org/abs/2405.14831}
}

@article{gutierrez2025hipporag2,
  title={HippoRAG 2: Continuing the Memory Analogy},
  author={Guti{\'e}rrez, Bernal Jim{\'e}nez and others},
  year={2025},
  eprint={2502.14802},
  archivePrefix={arXiv},
  url={https://arxiv.org/abs/2502.14802}
}
```

Repository: https://github.com/OSU-NLP-Group/HippoRAG

## Summary

A 2024 research prototype Graph RAG framework from OSU NLP Group, with v2 in early 2025. Inspired by neurobiological long-term memory mechanisms. Distinguishes itself from production frameworks (Microsoft GraphRAG, LightRAG) by:

1. **Never merging entities by name** — phrase nodes from OpenIE remain distinct
2. **Adding synonymy edges** between phrase nodes whose retrieval-encoder cosine similarity ≥ 0.8 (SYNONYM_THRESH = 0.8)
3. **Personalized PageRank (PPR)** traversal of synonymy + relationship edges for retrieval
4. **Passage co-occurrence matrix P** records every (phrase, passage) pair

HippoRAG 2 extends this with passages as first-class graph nodes connected by "context edges" + query-to-triple linking using NV-Embed-v2.

## Why we cite it

### As the cleanest mention/entity separation in the surveyed literature

Per the deep research:

> "HippoRAG and HippoRAG 2 are the only system that **structurally** prevents collapse. Phrase nodes from OpenIE are never merged; instead, synonymy edges are added… A passage co-occurrence matrix P records every (phrase, passage) pair. HippoRAG 2 promotes passages to first-class graph nodes connected by 'context edges' and uses query-to-triple linking (NV-Embed-v2) to seed PPR. This is the cleanest mention/entity separation in the surveyed corpus."

This is the **gold-standard solution to [[Multi-Doc-Entity-Disambiguation]]** — never merge entities by name, instead link semantically-similar ones via synonymy edges. Surface variants like "Donald J. Trump" and "Donald Trump" both exist as distinct phrase nodes but are linked.

### Why we didn't adopt HippoRAG's approach

Per the deep research recommendation:

> "But it requires PPR retrieval rather than Cypher traversal, a substantial architectural commitment."

PPR is non-trivial to implement on top of Neo4j (which is designed for declarative Cypher traversal). HippoRAG uses custom NetworkX or similar in-memory graph processing. For a master's thesis, this is a significant detour from our existing Neo4j stack.

We adopted [[Lexical-Graph-Schema]] (neo4j-graphrag-python's pattern) instead — less ambitious but matches our existing infrastructure.

## What the thesis cites it for specifically

1. **Related Work chapter**: as the cleanest research-prototype solution to entity-disambiguation; contrast with our chosen approach
2. **Discussion**: cite when explaining the trade-off between our pragmatic neo4j-graphrag fix vs HippoRAG's more ambitious solution
3. **Future Work**: cite as the natural extension if our system grew toward production scale (PPR retrieval, surface-form synonymy edges)

## Quotable detail

The deep research notes the specific threshold:

> "synonymy edges are added between any two phrase nodes with retrieval-encoder cosine ≥ τ=0.8 (`SYNONYM_THRESH=0.8` in `src/ircot_hipporag.py`)"

A specific numeric threshold that future implementations might want to tune.

## Related concepts

- [[Multi-Doc-Entity-Disambiguation]]
- [[Graph-RAG-Paradigm]]
- [[Provenance-Collapse]] (HippoRAG structurally prevents this)

## See also

- [[Edge-2024-GraphRAG]] — production framework with simpler merge approach
- [[Guo-2025-LightRAG]] — production framework with name-only merge
- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]]
