# Hogan et al. 2021 — Knowledge Graphs Survey

**Tags**: #citation

## BibTeX

```bibtex
@article{hogan2021kg,
  title={Knowledge Graphs},
  author={Hogan, Aidan and Blomqvist, Eva and Cochez, Michael and d'Amato, Claudia and de Melo, Gerard and Gutierrez, Claudio and Kirrane, Sabrina and Labra Gayo, Jose Emilio and Navigli, Roberto and Neumaier, Sebastian and Ngonga Ngomo, Axel-Cyrille and Polleres, Axel and Rashid, Sabbir M. and Rula, Anisa and Schmelzeisen, Lukas and Sequeda, Juan and Staab, Steffen and Zimmermann, Antoine},
  journal={ACM Computing Surveys},
  volume={54},
  number={4},
  pages={1--37},
  year={2021},
  publisher={ACM},
  doi={10.1145/3447772}
}
```

## Summary

The most comprehensive academic survey of Knowledge Graphs as of 2021 — published in ACM Computing Surveys. Covers construction, schema design, querying, embeddings, and reasoning. Authoritative reference for the field's foundational concepts.

## Why we cite it

### As the foundational citation for KG entity-resolution as a distinct stage

Hogan et al. is widely cited for the **separation of entity resolution from extraction** as a post-processing stage:

- Stage 1: Extract triples from text (OpenIE / LLM extraction)
- Stage 2: **Entity resolution** — merge surface-form variants, link to canonical entities
- Stage 3: Schema integration, type alignment

This is the framing under which our [[Multi-Doc-Entity-Disambiguation]] problem becomes a *known unsolved* — entity resolution is a recognized stage, just not one we (or most production systems) execute robustly at multi-doc scale.

### As authoritative grounding for KG limitations

The survey discusses well-known limitations of KG construction approaches that our thesis touches on:
- Surface-form variation requires post-extraction normalization
- Schema sophistication has diminishing returns over extraction quality
- Cross-source duplication is endemic

## What the thesis cites it for specifically

1. **Related Work chapter**: foundational KG citation; positions our entity-extraction-based Graph RAG within the broader KG construction literature
2. **Methodology**: when discussing schema choices (single-node-per-name vs separate Mention nodes), cite Hogan et al.'s framing of these as separate concerns
3. **Limitations**: cite when noting that even with our lexical-graph rework, **genuinely-ambiguous entities** (CESI-style embedding canonicalization) remain unaddressed

## Quotable framing

Hogan et al. (paraphrased framing widely used):

> "Knowledge graph construction is a multi-stage pipeline: extraction, refinement (including entity resolution), and integration. Each stage has independent failure modes and is typically addressed by different techniques."

This supports the thesis's separation of "engineering bug" (extraction-side overwriting) vs "paradigm limitation" (extraction-side rule capture) as principled, not arbitrary.

## Related concepts

- [[Multi-Doc-Entity-Disambiguation]]
- [[Provenance-Collapse]]
- [[Graph-RAG-Paradigm]]

## See also

- [[Zhong-2024-KG-Construction-Survey]] — more recent 2024 survey, complementary
- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]] §Q5
