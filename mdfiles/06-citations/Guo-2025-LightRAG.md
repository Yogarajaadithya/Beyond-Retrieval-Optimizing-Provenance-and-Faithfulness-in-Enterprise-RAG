# Guo et al. 2025 — LightRAG

**Tags**: #citation

## BibTeX

```bibtex
@inproceedings{guo2025lightrag,
  title={LightRAG: Simple and Fast Retrieval-Augmented Generation},
  author={Guo, Zirui and Xia, Lianghao and Yu, Yanhua and Ao, Tu and Huang, Chao},
  booktitle={Proceedings of EMNLP 2025},
  year={2025},
  eprint={2410.05779},
  archivePrefix={arXiv},
  url={https://arxiv.org/abs/2410.05779}
}
```

Repository: https://github.com/HKUDS/LightRAG

## Summary

A 2025 production-grade Graph RAG framework from HKUDS, designed as a simpler/faster alternative to Microsoft GraphRAG. Uses LLM-extracted entity-relationship graph with normalized name as the primary merge key.

## Why we cite it

### As the closest comparable to our system

LightRAG is the **closest published Graph RAG framework to our textbook-style implementation**:
- Same approach: LLM extracts entities + relationships, stores in graph DB
- Same merge philosophy: name-only merge key (normalized)
- Same paradigm-level acknowledgement of the duplicate-entity problem

### As evidence for the "append per-mention provenance" pattern

Per the deep research:

> "LightRAG never overwrites: `_merge_nodes_then_upsert` in `lightrag/operate.py` appends new `source_id` and `file_path` values to GRAPH_FIELD_SEP-joined lists, and descriptions go through `_handle_entity_relation_summary` (LLM-based merge). Cross-doc provenance is preserved as a list on a single node, not as separate nodes."

This is direct precedent for our [[Provenance-Collapse]] fix: append per-mention metadata to a list, don't overwrite.

### Acknowledgement of the name-collision limitation

LightRAG's GitHub Issue #1323 explicitly states "Donald J. Trump" and "Donald Trump" become two separate nodes (no surface-form coreference). This is honest about the limitation — same as our system without entity-resolution. Useful precedent that production systems also accept this limitation rather than fixing it.

## What the thesis cites it for specifically

1. **Related Work chapter**: LightRAG as a 2025 production Graph RAG comparable in design philosophy to ours
2. **Methodology / Discussion**: cite as precedent for both the append-pattern (provenance preservation) AND the name-collision acceptance (cross-doc entity coreference is unsolved)
3. **Limitations chapter**: cite when discussing entity-resolution gaps — even production systems accept this

## Specific feature comparison to our system

| Aspect | LightRAG | Our system (current) | Our system (post-Option-B) |
|---|---|---|---|
| Merge key | normalized `name` | `name` | `name` (unchanged) |
| Provenance preservation | **joined-list of source_id** | **overwritten — bug** | **per-chunk FROM_CHUNK edges** |
| Entity resolution | None by default | None | None (deferred as future work) |
| Cross-doc linking | Implicit | None | Via Document/Chunk nodes |

## Related concepts

- [[Graph-RAG-Paradigm]]
- [[Provenance-Collapse]]
- [[Multi-Doc-Entity-Disambiguation]]
- [[Lexical-Graph-Schema]]

## See also

- [[Edge-2024-GraphRAG]] — Microsoft's more elaborate alternative (community detection)
- [[Gutierrez-2024-HippoRAG]] — research-prototype variant with synonymy edges
- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]]
