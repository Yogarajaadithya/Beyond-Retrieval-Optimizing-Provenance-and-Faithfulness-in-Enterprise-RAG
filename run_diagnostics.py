"""
run_diagnostics.py — Run the 4 upgrade.md §8 diagnostic queries against
all 3 retrieval modes (Normal RAG, Graph RAG, PageIndex).

Captures per-query, per-mode:
  - which doc(s) each mode pulled from
  - source titles/sections
  - mode-specific timing

Output is a structured comparison vs the predictions in upgrade.md §8.
This script does NOT run citation validation or RAGAS — those are end-user-run
concerns. Diagnostics just need retrieval truth.
"""

import time
from collections import Counter

from src.normal_rag.pipeline import NormalRAGPipeline
from src.graph_rag.graph_retriever import GraphRetriever
from src.pageindex_rag.pipeline import PageIndexPipeline


QUERIES = [
    {
        "id": "Q1",
        "type": "Doc-2-only fact",
        "query": "What is the Bureau of Industry and Security (BIS) and what does it regulate?",
        "predicted_docs": ["Export Control Policy — U-M Export Control Program Manual"],
        "rationale": "BIS is pure ECP territory; FH has no reason to mention it",
    },
    {
        "id": "Q2",
        "type": "Shared entity",
        "query": "What role does the Office of Research and Sponsored Projects play at the University?",
        "predicted_docs": ["Faculty Handbook", "Export Control Policy — U-M Export Control Program Manual"],
        "rationale": "Both docs reference research offices; Graph RAG should show predicted provenance collapse",
    },
    {
        "id": "Q3",
        "type": "Cross-doc synthesis",
        "query": "What compliance responsibilities do UM faculty have for both research integrity and export controls?",
        "predicted_docs": ["Faculty Handbook", "Export Control Policy — U-M Export Control Program Manual"],
        "rationale": "Forces system to look at FH (faculty responsibilities) AND ECP (export compliance)",
    },
    {
        "id": "Q4",
        "type": "Conflict probe",
        "query": "What are the conditions for sharing research outputs with international colleagues?",
        "predicted_docs": ["Faculty Handbook", "Export Control Policy — U-M Export Control Program Manual"],
        "rationale": "FH may emphasize academic freedom; ECP imposes export controls; tension visible if both retrieved",
    },
]


def doc_breakdown(doc_names: list[str]) -> str:
    """Compact counter of which docs sources came from."""
    c = Counter(doc_names)
    parts = []
    for doc, n in c.most_common():
        short = "FH" if "Faculty Handbook" == doc else "ECP" if "Export Control" in doc else doc[:20]
        parts.append(f"{short}:{n}")
    return ", ".join(parts) if parts else "(none)"


def normal_run(pipe, query: str) -> dict:
    t0 = time.time()
    r = pipe.retrieve(query, top_k=5)
    t = (time.time() - t0) * 1000
    docs = [s.doc_name for s in r.sources]
    return {
        "mode": "Normal RAG",
        "latency_ms": round(t),
        "doc_breakdown": doc_breakdown(docs),
        "sources": [(s.doc_name, s.page_number, s.section[:60]) for s in r.sources],
    }


def graph_run(retriever, query: str) -> dict:
    t0 = time.time()
    r = retriever.retrieve(query)
    t = (time.time() - t0) * 1000
    docs = [s.doc_name for s in r.sources]
    return {
        "mode": "Graph RAG",
        "latency_ms": round(t),
        "doc_breakdown": doc_breakdown(docs),
        "sources": [(s.doc_name, s.page_number, f"{s.entity_name} ({s.entity_type})"[:60]) for s in r.sources],
        "keywords": r.keywords,
    }


def pageindex_run(pipe, query: str) -> dict:
    t0 = time.time()
    r = pipe.retrieve(query, top_k=5)
    t = (time.time() - t0) * 1000
    docs = [s.doc_name for s in r.sources]
    return {
        "mode": "PageIndex",
        "latency_ms": round(t),
        "doc_breakdown": doc_breakdown(docs),
        "sources": [(s.doc_name, f"{s.start_page}-{s.end_page}", s.section[:60]) for s in r.sources],
        "selected_docs": r.selected_docs,
        "latency_select_ms": round(r.latency_select_ms),
        "latency_tree_ms": round(r.latency_tree_ms),
    }


def main() -> None:
    print("=" * 80)
    print("Initializing all 3 pipelines (one-time)...")
    print("=" * 80)
    normal = NormalRAGPipeline(use_bm25=True, use_fusion=True, use_reranker=True, candidate_k=10, final_top_k=5)
    graph = GraphRetriever(top_k=5)
    pageindex = PageIndexPipeline()

    for q in QUERIES:
        print()
        print("=" * 80)
        print(f"{q['id']} — {q['type']}")
        print(f"Query: {q['query']}")
        print(f"Rationale: {q['rationale']}")
        print(f"Predicted docs: {', '.join('FH' if 'Faculty Handbook' == d else 'ECP' for d in q['predicted_docs'])}")
        print("=" * 80)

        for runner, pipeline_arg in [(normal_run, normal), (graph_run, graph), (pageindex_run, pageindex)]:
            try:
                result = runner(pipeline_arg, q["query"])
            except Exception as e:
                print(f"\n[{runner.__name__}] ERROR: {type(e).__name__}: {e}")
                continue
            print(f"\n--- {result['mode']} ({result['latency_ms']}ms) ---")
            print(f"doc breakdown: {result['doc_breakdown']}")
            if "selected_docs" in result:
                selected_short = ["FH" if "Faculty Handbook" == d else "ECP" if "Export Control" in d else d[:20] for d in result["selected_docs"]]
                print(f"selected docs: {selected_short} (select={result['latency_select_ms']}ms, tree={result['latency_tree_ms']}ms)")
            if "keywords" in result:
                print(f"keywords: {result['keywords'][:8]}")
            print("sources:")
            for src in result["sources"]:
                doc, page, label = src
                short = "FH" if "Faculty Handbook" == doc else "ECP" if "Export Control" in doc else doc[:20]
                print(f"  [{short}] p{page} | {label}")


if __name__ == "__main__":
    main()
