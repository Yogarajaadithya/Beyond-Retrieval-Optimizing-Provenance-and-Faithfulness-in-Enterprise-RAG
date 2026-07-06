# Ablation Experiment Configs

One YAML file per experiment. Each is a declarative override on top of [`../default.yaml`](../default.yaml). The `experiment_manager.py` runner (see [CLAUDE.md](../../CLAUDE.md) pending tasks) will iterate these configs, run the test questions through each pipeline, and dump unified results to `results/ablation_results.json` + `results/comparison_table.csv`.

Schema (every config has these keys):

```yaml
experiment:           # metadata
  id:                 # filename stem (used as the row key in results)
  name:               # human-readable label
  description:        # 2–3 lines on what this experiment isolates

mode:                 # normal | graph | pageindex | full_context

# Mode-specific overrides — only the relevant block per mode is read
normal_rag:           # Vector RAG variants
  use_dense:          # bool — enable Qdrant dense retrieval (default true)
  use_bm25:           # bool — enable BM25 sparse retrieval
  use_fusion:         # bool — RRF on dense + BM25
  use_reranker:       # bool — cross-encoder reranking
  chunk_strategy:     # fixed | section | hierarchical | semantic
  candidate_k:        # candidates fetched per retriever
  final_top_k:        # results after reranking

graph_rag:            # Graph RAG multi-channel stack
  use_entity:         # bool — Channel 1: entity-mediated BM25 + RRF (was use_bm25)
  use_ppr:            # bool — Channel 1: Personalized PageRank seeded on BM25 top-K
  use_chunk_direct:   # bool — Channel 2: always-on BM25 on chunk text + floor guarantee
  use_chunk_ppr:      # bool — Channel 3: chunk-in-PPR structural recall (Phase A)
  use_acronym_keywords: # bool — Pillar 1.5: acronym-aware keyword extraction
  ppr_seed_count:     # int  — Pillar 4 seed pool size
  rrf_k:              # int  — RRF constant for BM25 + PPR fusion
  top_k:              # int

pageindex:
  multi_tree:         # bool — multi-document tree routing
  top_k:              # int — max nodes returned
  max_depth:          # int | null — max tree depth shown to LLM (null = unlimited)
  reasoning_model:    # str — LLM deployment for tree-walk reasoning

full_context:
  max_tokens:         # ceiling on the dumped context

evaluation:
  metrics:            # list — what to compute on every question

notes: |              # free-form thesis-shape rationale
```

---

## Status of every config

### Normal RAG axis — component ablation

| # | File | Status | What it isolates |
|---|---|---|---|
| 1 | [`normal_dense_only.yaml`](normal_dense_only.yaml) | ✅ written | Dense-only lower bound (no BM25, no fusion, no reranker) |
| 2 | [`normal_bm25_only.yaml`](normal_bm25_only.yaml) | ✅ written | BM25-only (no dense) — sparse-only lower bound |
| 3 | [`normal_dense_bm25.yaml`](normal_dense_bm25.yaml) | ✅ written | Dense + BM25, no fusion — combined candidates, unordered |
| 4 | [`normal_dense_bm25_fusion.yaml`](normal_dense_bm25_fusion.yaml) | ✅ written | + RRF fusion — principled rank merging |
| 5 | [`normal_dense_bm25_fusion_reranker.yaml`](normal_dense_bm25_fusion_reranker.yaml) | ✅ written | Full pipeline — current production Normal RAG |

### Normal RAG axis — chunking strategy

| # | File | Status | What it isolates |
|---|---|---|---|
| 6 | [`normal_semantic_chunk.yaml`](normal_semantic_chunk.yaml) | ✅ written | Full pipeline + semantic chunking (embedding-based breakpoints) |
| 7 | [`normal_hierarchical_chunk.yaml`](normal_hierarchical_chunk.yaml) | ✅ written | Full pipeline + hierarchical chunking (respects doc structure) |

### Graph RAG axis — incremental channel ablation

| # | File | Status | What it isolates |
|---|---|---|---|
| 8 | [`graph_entity_bm25_only.yaml`](graph_entity_bm25_only.yaml) | ✅ written | Entity BM25 only — Channel 1, no PPR, no chunk channels |
| 9 | [`graph_entity_chunk_bm25.yaml`](graph_entity_chunk_bm25.yaml) | ✅ written | + chunk BM25 (Channel 2) — direct prose fact recall |
| 10 | [`graph_entity_chunk_bm25_ppr.yaml`](graph_entity_chunk_bm25_ppr.yaml) | ✅ written | + Personalized PageRank — graph-structural relational recall |
| 11 | [`graph_rag.yaml`](graph_rag.yaml) | ✅ written | + chunk-in-PPR (Channel 3) — full Phase A stack, all 4 channels |

### PageIndex axis — tree depth / retrieval budget

| # | File | Status | What it isolates |
|---|---|---|---|
| 12 | [`pageindex_shallow.yaml`](pageindex_shallow.yaml) | ✅ written | max_depth=1, top_k=3 — low budget, fastest, cheapest |
| 13 | [`pageindex_medium.yaml`](pageindex_medium.yaml) | ✅ written | max_depth=3, top_k=4 — mid budget, latency/cost midpoint |
| 14 | [`pageindex.yaml`](pageindex.yaml) | ✅ written | max_depth=None, top_k=5 — full depth, current production default |

### Cross-paradigm baselines

| # | File | Status | What it isolates |
|---|---|---|---|
| 15 | [`full_context_stuffing.yaml`](full_context_stuffing.yaml) | ✅ written | Entire corpus in context — upper-bound baseline, no retrieval |

### Deferred configs

| # | File | Status | Reason |
|---|---|---|---|
| — | `hybrid_normal_graph.yaml` | 📌 DEFERRED | Requires Pillar 7 implementation — breaks Graph RAG vectorless invariant. See [`../../mdfiles/02-decisions/2026-05-25_defer-pillar-7-hybrid-retriever.md`](../../mdfiles/02-decisions/2026-05-25_defer-pillar-7-hybrid-retriever.md) |
| — | `hybrid_normal_pageindex.yaml` | 📌 DEFERRED | No hybrid pipeline infrastructure yet |
| — | `agentic_routing.yaml` | 📌 DEFERRED | Bonus phase — requires `src/agentic/` implementation first |

---

## What each axis answers

| Axis | Research question |
|---|---|
| Normal RAG component (1–5) | What is the marginal contribution of BM25, RRF, and the reranker over dense-only retrieval? |
| BM25-only vs dense-only (1+2) | Which retrieval signal is stronger in isolation — semantic similarity or keyword matching? |
| Chunking strategy (6–7) | How much does chunking strategy affect retrieval quality and provenance coverage? |
| Graph RAG channels (8–11) | What is the per-channel contribution of entity BM25, direct chunk BM25, PPR, and chunk-in-PPR? |
| PageIndex depth/budget (12–14) | Does PageIndex accuracy depend on tree depth? Where is the accuracy-cost knee? |
| Full-context baseline (15) | Is retrieval even necessary, or does context stuffing match retrieval-based approaches? |

---

## Running the experiments (when the runner exists)

Planned interface:

```bash
# Run one config
python -m src.evaluation.experiment_manager --config config/experiments/graph_rag.yaml

# Run all configs in batch
python -m src.evaluation.experiment_manager --all

# Run only a specific axis
python -m src.evaluation.experiment_manager --axis normal
python -m src.evaluation.experiment_manager --axis graph
python -m src.evaluation.experiment_manager --axis pageindex
```

Output files:
- `results/ablation_results.json` — one record per (question, experiment)
- `results/comparison_table.csv` — one row per experiment with aggregated metrics
- `results/per_type_ablation.json` — per-question-type breakdown per experiment
