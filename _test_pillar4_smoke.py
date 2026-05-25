"""
_test_pillar4_smoke.py (throwaway)

Focused smoke test of Pillar 4 (PPR + RRF fusion) on a known relational
query. Compare the BM25-only retrieval (raw) vs the BM25+PPR fused list
to see which entities PPR newly promoted.
"""

from src.graph_rag.graph_retriever import _extract_keywords, _rrf_fuse
from src.graph_rag.graph_store import GraphStore

Q31 = ("Which institutional official is responsible for oversight of "
       "research, sponsored projects, and technology transfer agreements at U-M?")

print("Query:", Q31)
print()
keywords = _extract_keywords(Q31)
print("Keywords:", keywords)
print()

gs = GraphStore()
try:
    bm25 = gs.search_by_keywords(keywords, top_k=20)
    print(f"BM25 top 10 entities:")
    for i, r in enumerate(bm25[:10], 1):
        print(f"  [{i}] {r['entity']['name']!r}  bm25={r['bm25_score']:.3f}")
    print()

    ppr_seeds = [r["entity"]["name"] for r in bm25[:5]]
    print(f"PPR seeds (top-5 BM25): {ppr_seeds}")
    print()
    ppr = gs.search_by_ppr(ppr_seeds, top_k=20)
    print(f"PPR top 10 entities:")
    for i, r in enumerate(ppr[:10], 1):
        print(f"  [{i}] {r['entity']['name']!r}  ppr={r['ppr_score']:.4f}")
    print()

    fused = _rrf_fuse(bm25, ppr, k=60)
    print(f"RRF-fused top 10:")
    for i, r in enumerate(fused[:10], 1):
        in_bm25 = "Y" if r.get("bm25_score", 0) > 0 else "."
        in_ppr  = "Y" if r.get("ppr_score", 0) > 0 else "."
        print(f"  [{i}] {r['entity']['name']!r}  rrf={r['rrf_score']:.4f}  bm25={in_bm25} ppr={in_ppr}")
finally:
    gs.close()
