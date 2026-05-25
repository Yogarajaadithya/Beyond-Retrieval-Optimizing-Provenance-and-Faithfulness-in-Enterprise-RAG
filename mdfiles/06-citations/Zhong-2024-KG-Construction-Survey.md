# Zhong et al. 2024 — KG Construction Survey

**Tags**: #citation

## BibTeX

```bibtex
@article{zhong2024kg,
  title={A Comprehensive Survey on Automatic Knowledge Graph Construction},
  author={Zhong, Lingfeng and Wu, Jia and Li, Qian and Peng, Hao and Wu, Xindong},
  journal={ACM Computing Surveys},
  volume={56},
  number={4},
  year={2024},
  publisher={ACM},
  doi={10.1145/3618295}
}
```

## Summary

2024 ACM Computing Surveys article specifically on **automatic** (LLM-based and neural) knowledge graph construction. Updates [[Hogan-2021-Knowledge-Graphs-Survey]] with modern LLM-based extraction techniques and acknowledges new failure modes that emerge when LLMs replace rule-based extractors.

## Why we cite it

### As the explicit framing of our problem

Per the deep research, Zhong et al. directly state the problem [[Provenance-Collapse]] solves:

> "An entity can be duplicated by one or more other entities in the KG during construction, **especially when the sources of the triples extracted are different, made at different times, or in different contexts**."

This is the textbook statement of the multi-doc duplication problem. Our [[Provenance-Collapse]] is exactly this — same entity name appearing in multiple sources (Faculty Handbook, Procurement Policy, etc.) being treated as duplicates.

### As recent (2024) confirmation that this is still unresolved

A 2024 ACM CSUR article explicitly noting cross-source duplication as a recurring problem confirms that:
- The problem is recognized in the academic literature
- It has not been solved by recent LLM-based extraction
- It's an appropriate citation for our thesis Limitations chapter

### Builds on Hogan et al.

Together with [[Hogan-2021-Knowledge-Graphs-Survey]], Zhong et al. forms a 3-year update on KG construction. The thesis Related Work can use both:
- Hogan 2021 for foundational framing
- Zhong 2024 for LLM-era updates and recognition of LLM-specific failure modes

## What the thesis cites it for specifically

1. **Related Work chapter**: modern (2024) survey of automatic KG construction — covers the LLM-based extraction we use
2. **Methodology**: cite when discussing why entity-resolution-by-name has known limitations
3. **Limitations**: cite the duplicate-entity finding directly — recent academic acknowledgement of the problem we observed

## Quotable phrase

The phrase the deep research identified as directly applicable:

> "An entity can be duplicated by one or more other entities in the KG during construction, especially when the sources of the triples extracted are different, made at different times, or in different contexts."

Almost exactly describes our 3-doc scenario (Faculty Handbook + Export Control Policy + Procurement Policy, ingested at different times, different contexts).

## Related concepts

- [[Multi-Doc-Entity-Disambiguation]]
- [[Provenance-Collapse]]
- [[Graph-RAG-Paradigm]]

## See also

- [[Hogan-2021-Knowledge-Graphs-Survey]] — foundational predecessor
- [[Edge-2024-GraphRAG]] — concrete production system facing this problem
- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]]
