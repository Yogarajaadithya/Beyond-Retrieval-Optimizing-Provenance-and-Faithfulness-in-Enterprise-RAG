"""Diagnose WHY the gold evidence chunk fails to reach the generator.

Follows the 2026-07-22 erratum: page-level Hit@k said retrieval was healthy, but
the CHUNK passed to the model often lacked the fact. This separates the causes:

  (A) COVERAGE   - is the gold anchor present in ANY indexed chunk at all?
                   (if not -> ingestion/chunking loss; retrieval depth cannot help)
  (B) DEPTH      - anchor-recall@k for k = 5/10/20/50 (does more depth fix it?)
  (C) RANKING    - where does the gold chunk actually rank? (below cut vs not found)

Deterministic + retrieval-only (embeddings + BM25). No generation, no judging.

    python _diagnose_retrieval_precision.py --corpus corpus2
    python _diagnose_retrieval_precision.py --corpus corpus1
"""
import argparse
import json
import os
import re
from collections import Counter
from pathlib import Path

CORPORA = {
    "corpus2": {
        "collection": "nestle_corpus2",
        "chunks": "data/processed/chunks_corpus2.json",
        "test": "data/test_set/test_questions_corpus2_v2.json",
        "out": "results/retrieval_precision_diag_corpus2.json",
    },
    "corpus1": {
        "collection": "faculty_handbook",
        "chunks": "data/processed/chunks_corpus1.json",
        "test": "data/test_set/test_questions_v2.json",
        "out": "results/retrieval_precision_diag_corpus1.json",
    },
}

PROBE_LEN = 60      # distinctive slice of the anchor used for substring matching
DEEP_K = 50         # retrieve this deep to measure true rank


def canon(x: str) -> str:
    x = re.sub(r"\s+", " ", x or "")
    return (x.replace("’", "'").replace("‘", "'")
             .replace("“", '"').replace("”", '"')
             .replace("–", "-").replace("—", "-").strip().lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", choices=["corpus1", "corpus2"], default="corpus2")
    args = ap.parse_args()
    cfg = CORPORA[args.corpus]
    os.environ["QDRANT_COLLECTION"] = cfg["collection"]

    from dotenv import load_dotenv
    load_dotenv()
    from src.normal_rag.pipeline import NormalRAGPipeline

    questions = json.loads(Path(cfg["test"]).read_text(encoding="utf-8"))["questions"]
    answerable = [q for q in questions if q["category"] != "unanswerable" and q.get("verbatim_source_text")]
    chunks = json.loads(Path(cfg["chunks"]).read_text(encoding="utf-8"))
    chunk_texts = [canon(c.get("text", "")) for c in chunks]
    print(f"corpus={args.corpus}  answerable_qs={len(answerable)}  indexed_chunks={len(chunks)}")

    # ---- (A) COVERAGE: is the gold anchor inside any indexed chunk? ----
    covered, uncovered = [], []
    gold_chunk_idx = {}
    for q in answerable:
        probe = canon(q["verbatim_source_text"])[:PROBE_LEN]
        hits = [i for i, ct in enumerate(chunk_texts) if probe and probe in ct]
        if hits:
            covered.append(q["id"]); gold_chunk_idx[q["id"]] = hits
        else:
            uncovered.append(q["id"])
    print(f"\n(A) COVERAGE — gold anchor present in >=1 indexed chunk:")
    print(f"    covered   : {len(covered)}/{len(answerable)} ({len(covered)/len(answerable):.0%})")
    print(f"    UNCOVERED : {len(uncovered)}/{len(answerable)}  <- lost at ingestion/chunking; retrieval cannot fix")

    # ---- (B)+(C) DEPTH / RANKING for the covered subset ----
    pipe = NormalRAGPipeline(use_dense=True, use_bm25=True, use_fusion=True, use_reranker=True,
                             candidate_k=DEEP_K, final_top_k=DEEP_K,
                             bm25_chunks_path=cfg["chunks"])
    ranks = {}
    for n, q in enumerate([q for q in answerable if q["id"] in gold_chunk_idx], 1):
        probe = canon(q["verbatim_source_text"])[:PROBE_LEN]
        res = pipe.retrieve(q["question"], top_k=DEEP_K)
        rank = None
        for i, s in enumerate(res.sources, 1):
            if probe in canon(s.text):
                rank = i
                break
        ranks[q["id"]] = rank
        if n % 20 == 0:
            print(f"    ...{n} questions probed")

    found = [r for r in ranks.values() if r is not None]
    def rec_at(k):
        return sum(1 for r in found if r <= k)
    N = len(answerable)
    print(f"\n(B) ANCHOR-RECALL@k  (denominator = all {N} answerable questions)")
    for k in (5, 10, 20, DEEP_K):
        c = rec_at(k)
        print(f"    recall@{k:<3}: {c}/{N} ({c/N:.0%})")
    print(f"    never found in top-{DEEP_K}: {len(ranks)-len(found)} of the {len(ranks)} covered")

    print(f"\n(C) RANK DISTRIBUTION of the gold chunk (covered questions)")
    buckets = Counter()
    for r in ranks.values():
        if r is None: buckets["not in top-50"] += 1
        elif r <= 5: buckets["1-5 (in context today)"] += 1
        elif r <= 10: buckets["6-10"] += 1
        elif r <= 20: buckets["11-20"] += 1
        else: buckets["21-50"] += 1
    for b in ["1-5 (in context today)", "6-10", "11-20", "21-50", "not in top-50"]:
        if buckets.get(b):
            print(f"    {b:<26}: {buckets[b]}")

    # ---- verdict ----
    gain_10 = rec_at(10) - rec_at(5)
    gain_20 = rec_at(20) - rec_at(5)
    print(f"\n=== VERDICT ===")
    print(f"  lost at ingestion (uncovered)        : {len(uncovered)}/{N}")
    print(f"  covered but never retrieved (top-{DEEP_K}) : {len(ranks)-len(found)}/{N}  <- ranking/embedding failure")
    print(f"  recoverable by raising top_k 5->10   : +{gain_10}")
    print(f"  recoverable by raising top_k 5->20   : +{gain_20}")

    out = {
        "corpus": args.corpus, "n_answerable": N, "n_indexed_chunks": len(chunks),
        "coverage": {"covered": len(covered), "uncovered": len(uncovered), "uncovered_ids": uncovered},
        "anchor_recall": {f"@{k}": rec_at(k) for k in (5, 10, 20, DEEP_K)},
        "rank_buckets": dict(buckets),
        "ranks": ranks,
    }
    Path(cfg["out"]).write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nWrote {cfg['out']}")


if __name__ == "__main__":
    main()
