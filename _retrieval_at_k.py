"""
_retrieval_at_k.py — DETERMINISTIC retrieval-quality metric for Graph RAG.

Phase C rigor upgrade. Generation is nondeterministic run-to-run, but Graph RAG
RETRIEVAL (BM25 + GDS PageRank + RRF) is fully deterministic. So Hit@k / MRR
against the test set's ground-truth source pages is a NOISE-FREE measure of
whether Phase A's multi-channel retrieval surfaces the right evidence — the
robust number to lead with in the thesis, alongside the (noisy) correctness eval.

Compares two configs on every ANSWERABLE question:
  - entity_only : use_chunk_direct=False, use_chunk_ppr=False  (≈ pre-Phase-A path)
  - phaseA_full : all channels + floor                          (current code)

A retrieved source "hits" if its doc + page match the ground-truth source
(doc normalized + page within ±1, to allow chunk/section boundary drift).
"""

import json, re
from collections import defaultdict
from pathlib import Path
from src.graph_rag.graph_retriever import GraphRetriever

TEST = Path("data/test_set/test_questions.json")
OUT = Path("data/test_set/_retrieval_at_k.json")
TOP_K = 5


def norm_doc(s: str) -> str:
    s = (s or "").lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def doc_match(gt: str, got: str) -> bool:
    a, b = norm_doc(gt), norm_doc(got)
    if not a or not b:
        return False
    # match on the shorter name being a prefix/substring of the longer (first 8 chars)
    short, long = (a, b) if len(a) <= len(b) else (b, a)
    return short[:8] in long or long[:8] in short


def hit_rank(sources, gt_doc, gt_page):
    """Return 1-based rank of the first source matching (gt_doc, gt_page), else 0."""
    for i, s in enumerate(sources, 1):
        if gt_page is not None and abs((s.page_number or -999) - gt_page) <= 1 and doc_match(gt_doc, s.doc_name):
            return i
    return 0


def gt_targets(q):
    """List of (doc, page) ground-truth targets (primary + secondary)."""
    targets = []
    for key in ("source", "source_secondary"):
        src = q.get(key)
        if isinstance(src, dict) and src.get("page_number") is not None:
            targets.append((src.get("doc_name", ""), src.get("page_number")))
    return targets


def eval_config(retriever, questions):
    hits = 0
    rr_sum = 0.0
    n = 0
    bycat = defaultdict(lambda: [0, 0])
    detail = []
    for q in questions:
        if q["category"] == "unanswerable":
            continue
        targets = gt_targets(q)
        if not targets:
            continue
        n += 1
        res = retriever.retrieve(q["question"])
        # best (lowest) rank across all GT targets
        best = 0
        for gt_doc, gt_page in targets:
            r = hit_rank(res.sources, gt_doc, gt_page)
            if r and (best == 0 or r < best):
                best = r
        hit = 1 if best else 0
        hits += hit
        rr_sum += (1.0 / best) if best else 0.0
        bycat[q["category"]][1] += 1
        bycat[q["category"]][0] += hit
        detail.append({"id": q["id"], "category": q["category"], "rank": best})
    return {
        "n": n,
        "hit_at_k": hits,
        "hit_rate": round(hits / n, 3) if n else 0.0,
        "mrr": round(rr_sum / n, 3) if n else 0.0,
        "by_category": {k: {"hit": v[0], "total": v[1], "rate": round(v[0] / v[1], 3) if v[1] else 0.0}
                        for k, v in bycat.items()},
        "detail": detail,
    }


def main():
    questions = json.loads(TEST.read_text(encoding="utf-8"))["questions"]
    answerable = [q for q in questions if q["category"] != "unanswerable"]
    print(f"Answerable questions with ground-truth pages: {len(answerable)} (top_k={TOP_K})")

    configs = {
        "entity_only": dict(use_chunk_direct=False, use_chunk_ppr=False),
        "phaseA_full": dict(),  # all channels + floor (defaults)
    }
    results = {}
    for name, kw in configs.items():
        print(f"\n--- {name} ---")
        r = GraphRetriever(top_k=TOP_K, **kw)
        try:
            results[name] = eval_config(r, questions)
        finally:
            r.close()
        m = results[name]
        print(f"  Hit@{TOP_K}: {m['hit_at_k']}/{m['n']} = {m['hit_rate']:.1%} | MRR: {m['mrr']:.3f}")
        for cat, c in m["by_category"].items():
            print(f"    {cat:12}: {c['hit']}/{c['total']} ({c['rate']:.0%})")

    OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    eo, pa = results["entity_only"], results["phaseA_full"]
    print("\n" + "=" * 56)
    print("DETERMINISTIC RETRIEVAL QUALITY (noise-free)")
    print(f"  Hit@{TOP_K}:  entity_only {eo['hit_rate']:.1%}  ->  Phase A {pa['hit_rate']:.1%}  ({pa['hit_at_k']-eo['hit_at_k']:+d} pages)")
    print(f"  MRR:    entity_only {eo['mrr']:.3f}  ->  Phase A {pa['mrr']:.3f}")
    print("Saved to", OUT)


if __name__ == "__main__":
    main()
