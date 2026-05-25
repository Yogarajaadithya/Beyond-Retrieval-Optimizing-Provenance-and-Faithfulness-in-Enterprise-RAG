"""
_smoketest_pageindex.py  (throwaway — safe to delete)

PageIndex-only latency + routing check across 6 questions, after the
2026-05-18 "titles-only tree-walk" change in tree_retriever.py
(summaries removed from the tree-walk prompt to reduce reasoning-token
variance on the 185-node Faculty Handbook tree).

For each query prints: selected docs, select+tree latency, top section titles.
No answer generation — keeps the focus on retrieval/routing/latency.

Run:
    python _smoketest_pageindex.py
"""

import time
import traceback
from src.pageindex_rag.pipeline import PageIndexPipeline

QUERIES = [
    # 4 canonical diagnostic queries (Q1-Q4 from run_diagnostics.py)
    ("Q1  ECP-only fact",
     "What is the Bureau of Industry and Security (BIS) and what does it regulate?",
     "ECP"),
    ("Q2  Shared entity (ORSP)",
     "What role does the Office of Research and Sponsored Projects play at the University?",
     "FH+ECP"),
    ("Q3  Cross-doc synthesis",
     "What compliance responsibilities do UM faculty have for both research integrity and export controls?",
     "FH+ECP"),
    ("Q4  Conflict probe",
     "What are the conditions for sharing research outputs with international colleagues?",
     "FH+ECP"),
    # 2 extras (regression + FH-only stress test)
    ("Q5  2/3-vote (multi-doc, FH walked)",
     "What vote of the Board of Regents is required to enter a contract with a supplier affiliated with a university employee?",
     "Procurement+FH"),
    ("Q6  FH-only stress (forces FH tree walk)",
     "What is the policy on faculty sabbatical leave?",
     "FH"),
]


def main() -> None:
    print("Initializing PageIndex pipeline (one-time)...")
    pipe = PageIndexPipeline()
    print()

    rows = []

    for label, query, expected in QUERIES:
        print("=" * 78)
        print(f"{label}")
        print(f"  Expected docs: {expected}")
        print(f"  Query: {query}")
        print("=" * 78)
        try:
            t = time.time()
            result = pipe.retrieve(query, top_k=5)
            dt = time.time() - t

            selected = result.selected_docs
            sel_ms = result.latency_select_ms
            tree_ms = result.latency_tree_ms
            doc_counts: dict[str, int] = {}
            for s in result.sources:
                doc_counts[s.doc_name] = doc_counts.get(s.doc_name, 0) + 1

            print(f"  Selected docs:  {selected}")
            print(f"  Sources:        {doc_counts}")
            print(f"  Latency:        select={sel_ms:.0f}ms  tree={tree_ms:.0f}ms  total={dt*1000:.0f}ms")
            print(f"  Top sections:")
            for i, s in enumerate(result.sources, 1):
                short_doc = s.doc_name.split(" ")[0] + ("..." if len(s.doc_name.split(" ")) > 1 else "")
                print(f"    [{i}] {short_doc} p{s.start_page}-{s.end_page} | {s.section[:70]}")
            print()

            rows.append({
                "label": label,
                "expected": expected,
                "selected": selected,
                "doc_counts": doc_counts,
                "sel_ms": sel_ms,
                "tree_ms": tree_ms,
                "total_ms": dt * 1000,
            })
        except Exception:
            print(f"  [FAILED]")
            traceback.print_exc()
            print()

    # Summary table
    print()
    print("=" * 78)
    print("SUMMARY")
    print("=" * 78)
    print(f"{'Query':<42} {'Selected':<22} {'select':>7} {'tree':>9} {'total':>9}")
    print("-" * 92)
    for r in rows:
        sel = "+".join(s.split(" ")[0] for s in r["selected"])
        print(f"{r['label']:<42} {sel:<22} {r['sel_ms']:>5.0f}ms {r['tree_ms']:>7.0f}ms {r['total_ms']:>7.0f}ms")


if __name__ == "__main__":
    main()
