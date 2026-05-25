# Edge et al. 2024 — Microsoft GraphRAG

**Tags**: #citation

## BibTeX

```bibtex
@article{edge2024graphrag,
  title={From Local to Global: A Graph RAG Approach to Query-Focused Summarization},
  author={Edge, Darren and Trinh, Ha and Cheng, Newman and Bradley, Joshua and Chao, Alex and Mody, Apurva and Truitt, Steven and Larson, Jonathan},
  journal={arXiv preprint arXiv:2404.16130},
  year={2024},
  url={https://arxiv.org/abs/2404.16130}
}
```

Repository: https://github.com/microsoft/graphrag

## Summary

The canonical 2024 paper from Microsoft Research describing the Graph RAG architecture: LLM-extracted entity-relationship knowledge graph + Leiden community detection + LLM-generated community reports + dual Local/Global Search at query time.

Two-stage retrieval:
- **Local Search**: entity-anchored — finds entities relevant to query, expands with their relationships + community context + raw text units (`text_unit_ids[]` array)
- **Global Search**: community-anchored — answers "global" or thematic questions ("What themes emerge across this corpus?") by reasoning over LLM-generated community reports

Companion paper: **LazyGraphRAG** (Microsoft Research blog, Nov 2024) — defers report generation to query time, reduces index cost ~1000×.

## Why we cite it

### As the canonical Graph RAG reference

- The most cited 2024 Graph RAG production system
- Establishes the entity-extraction-based KG approach we implement
- Documents the Leiden community-detection pattern (which we deliberately did NOT adopt — communities meaningful only at ≥100 docs scale)

### As evidence for the "append per-mention provenance" pattern

The single most important code detail for our thesis (per the deep research):

> In `graphrag/index/operations/extract_graph/extract_graph.py::_merge_entities`, the pandas groupby aggregates `description=("description", list), text_unit_ids=("source_id", list)` — descriptions become an array (later LLM-summarized) and **`text_unit_ids` accumulates every source chunk across every document**.

This is the precedent for the lexical-graph rework. Microsoft uses an array on the entity; neo4j-graphrag uses separate Chunk nodes. Either way, **provenance is preserved across docs** — unlike our current overwrite-on-MERGE.

### As evidence for the body-text-rule limitation

Microsoft's `extract_claims` workflow exists and supports covariates `(subject, object, claim_type, claim_status, claim_start_date, claim_end_date, claim_description, claim_source)` — but the docs state:

> "claim extraction is optional and turned off by default … because claim extraction generally requires prompt tuning to be useful"

This is the production-system admission supporting our [[Body-Text-Rule-Limitation]] claim.

### As confirmation that we're not using community detection

Their paper §A.1 also notes:

> "GraphRAG is generally resilient to duplicate entities since duplicates are typically clustered together for summarization in subsequent steps."

This is community-detection-as-a-resolution-mechanism — meaningful at 100+ docs but adds disproportionate cost at our 10-doc scale.

## What the thesis cites it for specifically

1. **Methodology**: Edge et al. 2024 establishes the entity-extraction-based KG paradigm we implement
2. **Related Work**: comparison of our schema choices to Microsoft's (append vs overwrite; same merge key)
3. **Limitations chapter**: Microsoft's `extract_claims` being off-by-default is direct production evidence for [[Body-Text-Rule-Limitation]]
4. **Decision rationale**: [[2026-05-13_lexical-graph-rework-option-b]] cites Microsoft's `text_unit_ids[]` append pattern as the precedent for our fix

## Quotable phrases

- "exact string matching for entity matching"
- "duplicates are typically clustered together for summarization in subsequent steps"

## Related concepts

- [[Graph-RAG-Paradigm]]
- [[Provenance-Collapse]] (the issue Microsoft avoids via append-pattern)
- [[Hybrid-Graph-Vector-Retrieval]] (Local Search is essentially this)

## See also

- [[Guo-2025-LightRAG]] — alternative production framework
- [[Gutierrez-2024-HippoRAG]] — never-merge approach
- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]]
