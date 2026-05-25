# PageIndex Pipeline (Implementation)

**Tags**: #implementation #multi-doc

## Overview

The PageIndex pipeline is our implementation of the [[PageIndex-Paradigm]] — a vectorless, reasoning-based retrieval method that builds a hierarchical tree (LLM-generated TOC) per document and reasons over it at query time.

Main files:
- [`src/pageindex_rag/pipeline.py`](../../src/pageindex_rag/pipeline.py) — orchestration + multi-tree routing
- [`src/pageindex_rag/tree_builder.py`](../../src/pageindex_rag/tree_builder.py) — see [[Tree-Builder]]
- [`src/pageindex_rag/tree_retriever.py`](../../src/pageindex_rag/tree_retriever.py) — LLM tree-walk
- [`src/pageindex_rag/page_index/`](../../src/pageindex_rag/page_index/) — VectifyAI's reference library

## Multi-tree routing (our extension to vanilla PageIndex)

Vanilla PageIndex supports one tree per pipeline instance. We extended `PageIndexPipeline` to handle the multi-doc case via [[Multi-Tree-Routing]].

```python
class PageIndexPipeline:
    def __init__(self, pdf_path: str | None = None, force_rebuild: bool = False):
        self.trees: dict[str, dict] = {}      # doc_name → tree
        self.pdf_paths: dict[str, str] = {}   # doc_name → PDF path
        
        if pdf_path is not None:
            # Single-tree mode (backward compat / CLI)
            ...
        else:
            # Multi-tree mode (default): discover all cached trees
            self._discover_all_trees()
        
        self.retriever = TreeRetriever()
    
    def retrieve(self, query: str, top_k: int = 5) -> PageIndexResult:
        # Step A — LLM picks tree(s)
        selected_docs = self._select_trees(query) if len(self.trees) > 1 else list(self.trees)
        
        # Step B — tree-walk each with per-doc allocation
        per_doc_k = max(1, (top_k + len(selected_docs) - 1) // len(selected_docs))
        raw_results = []
        for doc_name in selected_docs:
            per_doc = self.retriever.search(
                query=query,
                tree=self.trees[doc_name],
                pdf_path=self.pdf_paths[doc_name],
                top_k=per_doc_k,
            )
            raw_results.extend(per_doc)
        
        # Step C — clip to top_k overall
        return PageIndexResult(sources=raw_results[:top_k], ...)
```

## Step A — Tree selection LLM prompt

`_select_trees(query)` constructs a brief description of each doc (first top-level node's summary) and asks GPT-5.4:

```
Given the user question and the list of available documents, decide which 
document(s) most likely contain the answer. Pick 1 or up to 2 docs.

User question:
{query}

Available documents:
- Faculty Handbook
  This page of the Faculty Handbook for the Ann Arbor campus presents...
- Export Control Policy
  This partial document is an Export Control Program Manual...
- Procurement Policy
  ...

Return ONLY this JSON: {"docs": ["doc name 1", ...]}
Use the exact doc name from the list above.
```

Returns selected doc_names.

## Step B — Per-doc allocation (Fix #5)

Critical multi-doc fix from [[2026-05-11_diagnostic-suite-fixes]]. Originally `top_k=top_k` was passed to each tree-walk, then concatenated and clipped — first-selected doc would dominate. Fix: allocate `ceil(top_k / N_selected)` per doc.

For top_k=5 and 2 docs selected: per_doc_k = 3. Each tree returns up to 3, total up to 6, clip to 5 — gives 3+2 balanced.

## Step C — Tree walk via TreeRetriever

The actual tree-walk uses VectifyAI's algorithm (in `src/pageindex_rag/page_index/`). For each tree, an LLM navigates the hierarchy by progressively answering "which child node is most relevant?" until reaching leaf nodes (pages or sections). Returns the raw text of selected pages.

Tree-walk LLM cost scales with tree depth and breadth — see Latency below.

## Data structures

```python
@dataclass
class PageIndexSource:
    node_id: str         # PageIndex tree node identifier
    doc_name: str
    section: str
    summary: str
    page_number: int
    start_page: int
    end_page: int
    text: str            # raw page text from the PDF

@dataclass
class PageIndexResult:
    query: str
    sources: list[PageIndexSource]
    selected_docs: list[str]
    latency_select_ms: float = 0.0
    latency_tree_ms: float = 0.0
    latency_total_ms: float = 0.0
```

## Latency characteristics

Per-query latency by tree size:

| Tree | Top-level nodes | Tree-walk latency |
|---|---|---|
| Procurement Policy | 36 | ~3 s |
| Export Control Policy | 36 | ~3 s |
| Faculty Handbook | 185 | **~100 s** ⚠️ |

Tree-walk time scales with tree size — FH's 185 top-level nodes make queries that route to FH significantly slower. This is a property of the underlying VectifyAI algorithm, not our multi-tree wrapper.

Tree selection (Step A) is fast: 1 LLM call, ~1–2 s.

Total per-query latency:
- Both small trees (ECP + Procurement): ~5 s
- One small + one large (e.g., ECP + FH): ~100 s
- FH alone: ~100 s

Optimization candidate (not implemented): parallelize tree-walks across selected trees via `asyncio.gather`. Would help when 2+ trees are picked.

## CLI entry point

[`ask_pageindex.py`](../../ask_pageindex.py) at project root — interactive REPL. Loads pipeline (defaults to multi-tree mode), runs queries with citation validation.

## Why this implementation matters

PageIndex is the **third paradigm** in the thesis comparison and the one most differentiated from the other two. It uses LLM reasoning where Vector and Graph use embedding similarity / graph traversal. Our implementation is the first published evaluation of PageIndex against Vector RAG and Graph RAG in a multi-doc enterprise setting.

The multi-tree routing is our extension — vanilla PageIndex didn't support it. This is itself a contribution: multi-doc support for vectorless reasoning-based retrieval.

## Related concepts

- [[PageIndex-Paradigm]]
- [[Multi-Tree-Routing]] (the doc routing logic)
- [[Body-Text-Rule-Limitation]] (PageIndex avoids by structural reasoning)
- [[VectifyAI-PageIndex]] (the underlying library citation)

## See also

- Implementation: [[Tree-Builder]] (tree construction)
- Decision: [[2026-05-11_multi-tree-routing-change-c]] (deferred entry — discussed in upgrade.md §4 Change #3)
