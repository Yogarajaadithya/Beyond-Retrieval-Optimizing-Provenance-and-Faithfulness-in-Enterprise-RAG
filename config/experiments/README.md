# Ablation Experiment Configs

One YAML file per experiment. Each is a declarative override on top of [`../default.yaml`](../default.yaml). A future `experiment_manager.py` (see [CLAUDE.md](../../CLAUDE.md) pending tasks) will iterate these configs, run the pilot questions through each, and dump unified results to `results/ablation_results.json` + `results/comparison_table.csv`.

Schema (every config has these keys):

```yaml
experiment:           # metadata
  id:                 # filename stem (used as the row key in results)
  name:               # human-readable label
  description:        # 2–3 lines on what this experiment isolates

mode:                 # normal | graph | pageindex | full_context | hybrid | agentic

# Mode-specific overrides — only the relevant block per mode is read
normal_rag:           # Vector RAG variants
  use_bm25:           # bool
  use_fusion:         # bool — RRF on dense + BM25
  use_reranker:       # bool — cross-encoder reranking
  chunk_strategy:     # fixed | section | hierarchical | semantic
  candidate_k:        # candidates fetched per retriever
  final_top_k:        # results after reranking

graph_rag:            # Graph RAG four-pillar stack
  use_bm25:           # bool — Pillar 1 (Lucene full-text)
  use_acronym_keywords:  # bool — Pillar 1.5
  use_ppr:            # bool — Pillar 4 (Personalized PageRank seeded on BM25 top-K)
  ppr_seed_count:     # int  — Pillar 4 seed pool size
  use_chunk_direct:   # bool — Pillar 5.3 (question-class boosting)
  rrf_k:              # int  — RRF constant for BM25 + PPR fusion
  top_k:              # int

pageindex:
  multi_tree:         # bool — multi-document tree routing
  top_k:              # int

full_context:
  max_tokens:         # ceiling on the dumped context

evaluation:
  metrics:            # list — what to compute on every question

notes: |              # free-form thesis-shape rationale
```

## Status of each config

| # | File | Status | Notes |
|---|---|---|---|
| 1 | [`normal_dense_only.yaml`](normal_dense_only.yaml) | ✅ written | Lower-bound Normal RAG (no BM25, fusion, or reranker) |
| 2 | [`normal_dense_bm25.yaml`](normal_dense_bm25.yaml) | ✅ written | + BM25, no fusion |
| 3 | [`normal_dense_bm25_fusion.yaml`](normal_dense_bm25_fusion.yaml) | ✅ written | + RRF fusion, no reranker |
| 4 | [`normal_dense_bm25_fusion_reranker.yaml`](normal_dense_bm25_fusion_reranker.yaml) | ✅ written | Full Normal RAG pipeline (current default) |
| 5 | [`normal_semantic_chunk.yaml`](normal_semantic_chunk.yaml) | ✅ written | Full pipeline + semantic chunking |
| 6 | [`normal_hierarchical_chunk.yaml`](normal_hierarchical_chunk.yaml) | ✅ written | Full pipeline + hierarchical chunking |
| 7 | [`graph_rag.yaml`](graph_rag.yaml) | ✅ written | The four-pillar vectorless Graph RAG stack |
| 8 | [`pageindex.yaml`](pageindex.yaml) | ✅ written | PageIndex multi-tree routing |
| 9 | [`full_context_stuffing.yaml`](full_context_stuffing.yaml) | ✅ written | Baseline — dump entire doc into LLM context |
| 10 | `hybrid_normal_graph.yaml` | 📌 **DEFERRED** | Depends on Pillar 7 (currently deferred — see [`../../mdfiles/02-decisions/2026-05-25_defer-pillar-7-hybrid-retriever.md`](../../mdfiles/02-decisions/2026-05-25_defer-pillar-7-hybrid-retriever.md)). Would explicitly break Graph RAG's vectorless invariant. |
| 11 | `hybrid_normal_pageindex.yaml` | ⏳ pending | No hybrid pipeline infrastructure yet. Defer until at least one hybrid path is built. |
| 12 | `agentic_routing.yaml` | ⏳ pending | Agentic layer is the *bonus* phase per CLAUDE.md — build LAST. Will need [`src/agentic/`](../../src/) implementation first. |

## Predicted winners (hypotheses to test, per archetype)

Per [`mdfiles/01-concepts/Query-Archetype-Taxonomy.md`](../../mdfiles/01-concepts/Query-Archetype-Taxonomy.md):

| Archetype | Predicted winner | Reason |
|---|---|---|
| local_fact          | Normal full pipeline (#4) | Dense semantic match + reranker focus on exact lookups |
| definitional        | Normal full pipeline (#4) | Same |
| relational          | Graph RAG (#7)            | PPR walks `:RELATES_TO` graph from BM25 seeds |
| multi_hop_synthesis | PageIndex (#8) or Graph (#7) | Tree-walk synthesis or graph traversal |
| cross_doc_disambiguation | Graph RAG (#7)         | Lexical-graph schema preserves per-doc mentions |
| negation_scope_sensitive | All paradigms struggle  | F3-untagged limit applies |
| unanswerable        | All paradigms should abstain | Tests honesty — `should_abstain` archetype |

The ablation run will validate or refute each prediction with per-archetype hit rates.

## Running the experiments (when the runner exists)

Planned interface:

```bash
# Run one config
python -m src.evaluation.experiment_manager --config config/experiments/graph_rag.yaml

# Run all configs in batch
python -m src.evaluation.experiment_manager --all
```

Until the runner is built, these YAMLs serve as documentation of intent + the design space the thesis ablation covers.
