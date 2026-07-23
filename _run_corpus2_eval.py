"""Phase 4 — evaluate the 3 retrieval paradigms on corpus 2 (Nestlé), for the
generalization comparison against corpus 1. Fair: identical hardened prompt +
identical grading; only retrieval differs. Reuses experiment_manager's grading
helpers so grades are directly comparable to corpus 1.

Corpus-2 targeting: QDRANT_COLLECTION/NEO4J_DATABASE env (set below) + PageIndex
tree_dir/docs_root args.

    python _run_corpus2_eval.py            # all 62 Q x 3 modes
    python _run_corpus2_eval.py --limit 5  # smoke
"""
import argparse
import json
import os
import time
from collections import Counter, defaultdict

os.environ["QDRANT_COLLECTION"] = "nestle_corpus2"
os.environ["NEO4J_DATABASE"] = "corpus2"

from dotenv import load_dotenv
from openai import AzureOpenAI

from src.evaluation.experiment_manager import (
    SHARED_PROMPT, generate, correctness_judge, detect_abstain, _hit_rank,
    PRICE_PROMPT, PRICE_COMPLETION,
)
from src.validation.citation_validator import validate_citations

load_dotenv()

TEST = "data/test_set/test_questions_corpus2.json"
TOP_K = 5          # retrieval budget; overridden by --top-k
CANDIDATE_K = 10   # pre-rerank candidate pool; overridden by --candidate-k
OUT = "results/corpus2_eval.json"

llm = AzureOpenAI(api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                   api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                   azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
                   timeout=120, max_retries=6)
DEP = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")


def retrieve_normal(pipe, q):
    res = pipe.retrieve(q, top_k=TOP_K)
    ctx = "\n---\n".join(
        f"[Source {i}]\nDocument: {s.doc_name}\nPage: {s.page_number} | Section: {s.section}\nText: {s.text}\n"
        for i, s in enumerate(res.sources, 1))
    vs = [{"source_num": i, "text": s.text, "doc_name": s.doc_name, "page_number": s.page_number}
          for i, s in enumerate(res.sources, 1)]
    pages = [(s.doc_name, s.page_number) for s in res.sources]
    return ctx, vs, pages


def retrieve_graph(pipe, q):
    ret = pipe.retrieve(q)
    ctx = "\n---\n".join(
        f"[Source {i}]\nDocument: {s.doc_name}\nPage: {s.page_number} | Section: {s.section}\nText: {s.text_span}\n"
        for i, s in enumerate(ret.sources, 1))
    vs = [{"source_num": i, "text": s.text_span, "doc_name": s.doc_name, "page_number": s.page_number}
          for i, s in enumerate(ret.sources, 1)]
    pages = [(s.doc_name, s.page_number) for s in ret.sources]
    return ctx, vs, pages


def retrieve_pageindex(pipe, q):
    res = pipe.retrieve(q, top_k=TOP_K)
    ctx = "\n---\n".join(
        f"[Source {i}]\nDocument: {s.doc_name}\nSection: {s.section}\nPages: {s.start_page}-{s.end_page}\nText: {s.text}\n"
        for i, s in enumerate(res.sources, 1))
    vs = [{"source_num": i, "text": s.text, "doc_name": s.doc_name, "page_number": s.start_page}
          for i, s in enumerate(res.sources, 1)]
    pages = [(s.doc_name, s.start_page) for s in res.sources]
    return ctx, vs, pages


def eval_mode(name, pipe, retriever, questions):
    per_q = []
    for i, q in enumerate(questions, 1):
        qid, cat = q["id"], q["category"]
        is_unans = (cat == "unanswerable")
        t0 = time.time()
        try:
            ctx, vs, pages = retriever(pipe, q["question"])
            ans, pt, ct = generate(llm, DEP, q["question"], ctx)
            dt = time.time() - t0
            abst = detect_abstain(ans)
            if is_unans:
                grade = "CORRECT" if abst else "INCORRECT"
            elif abst:
                grade = "INCORRECT"
            else:
                grade, _ = correctness_judge(llm, DEP, q["question"], q["expected_answer"], ans)
            gyr = validate_citations(ans, vs) if (vs and not abst) else []
            rank = _hit_rank(pages, q) if pages is not None else None
            per_q.append({"id": qid, "category": cat, "correctness": grade, "abstained": abst,
                          "citation_grades": gyr, "latency_s": round(dt, 1),
                          "prompt_tokens": pt, "completion_tokens": ct, "hit_rank": rank})
            print(f"  [{name} {i}/{len(questions)}] {qid} ({cat}) -> {grade} abstain={abst} {dt:.0f}s")
        except Exception as e:
            per_q.append({"id": qid, "category": cat, "correctness": "INCORRECT",
                          "error": f"{type(e).__name__}: {str(e)[:140]}"})
            print(f"  [{name} {i}/{len(questions)}] {qid} -> ERROR {str(e)[:100]}")
    return per_q


def aggregate(per_q):
    n = len(per_q)
    c = Counter(r.get("correctness") for r in per_q)
    ab = sum(1 for r in per_q if r.get("abstained"))
    g = Counter()
    for r in per_q:
        for x in (r.get("citation_grades") or []):
            gr = (x.get("grade") or "").upper()
            if gr: g[gr] += 1
    claims = sum(g.values())
    ranked = [r["hit_rank"] for r in per_q if r.get("hit_rank") is not None]
    hits = sum(1 for x in ranked if x and x > 0)
    lat = [r.get("latency_s") or 0 for r in per_q]
    pt = [r.get("prompt_tokens") or 0 for r in per_q]
    ct = [r.get("completion_tokens") or 0 for r in per_q]
    cost = sum(p * PRICE_PROMPT + c2 * PRICE_COMPLETION for p, c2 in zip(pt, ct))
    bycat = defaultdict(lambda: [0, 0])
    for r in per_q:
        bycat[r["category"]][1] += 1
        if r.get("correctness") == "CORRECT":
            bycat[r["category"]][0] += 1
    return {
        "n": n, "correct": c.get("CORRECT", 0), "partial": c.get("PARTIAL", 0),
        "incorrect": c.get("INCORRECT", 0), "accuracy": round(c.get("CORRECT", 0) / n, 3),
        "abstention_rate": round(ab / n, 3),
        "green_rate": round(g.get("GREEN", 0) / claims, 3) if claims else None,
        "red_rate": round(g.get("RED", 0) / claims, 3) if claims else None,
        "retrieval_hit_at_5": round(hits / len(ranked), 3) if ranked else None,
        "avg_latency_s": round(sum(lat) / n, 2), "max_latency_s": round(max(lat), 1) if lat else 0,
        "est_cost_usd": round(cost, 4),
        "by_category": {k: {"correct": v[0], "total": v[1]} for k, v in bycat.items()},
    }


def main():
    global TEST, OUT, TOP_K, CANDIDATE_K
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--test", default=TEST, help="test-set JSON path")
    ap.add_argument("--out", default=OUT, help="results JSON path")
    ap.add_argument("--collection", default=None, help="override Qdrant collection (Normal)")
    ap.add_argument("--bm25", default="data/processed/chunks_corpus2.json", help="BM25 chunks file")
    ap.add_argument("--modes", default="Normal,Graph,PageIndex", help="comma-separated modes to run")
    ap.add_argument("--top-k", type=int, default=5, dest="top_k")
    ap.add_argument("--candidate-k", type=int, default=10, dest="candidate_k")
    args = ap.parse_args()
    TEST, OUT = args.test, args.out
    if args.collection:
        os.environ["QDRANT_COLLECTION"] = args.collection
    want = {m.strip() for m in args.modes.split(",")}
    TOP_K, CANDIDATE_K = args.top_k, args.candidate_k
    print(f"retrieval budget: top_k={TOP_K} candidate_k={CANDIDATE_K}")

    questions = json.loads(open(TEST, encoding="utf-8").read())["questions"]
    if args.limit:
        questions = questions[:args.limit]
    print(f"Evaluating {len(questions)} corpus-2 questions x 3 modes...")

    from src.normal_rag.pipeline import NormalRAGPipeline
    from src.graph_rag.graph_retriever import GraphRetriever
    from src.pageindex_rag.pipeline import PageIndexPipeline

    results = {}
    if "Normal" in want:
        # Normal (full pipeline, matches corpus-1 v2 head-to-head)
        normal = NormalRAGPipeline(use_dense=True, use_bm25=True, use_fusion=True, use_reranker=True,
                                    candidate_k=CANDIDATE_K, final_top_k=TOP_K,
                                    bm25_chunks_path=args.bm25)
        results["Normal"] = eval_mode("Normal", normal, retrieve_normal, questions)
        _save(results, questions)
    if "Graph" in want:
        # Graph (full stack + metadata-boost fix, corpus-2 only)
        graph = GraphRetriever(top_k=TOP_K, metadata_boost=True)
        results["Graph"] = eval_mode("Graph", graph, retrieve_graph, questions)
        try: graph.close()
        except Exception: pass
        _save(results, questions)
    if "PageIndex" in want:
        # PageIndex (full depth, corpus-2 trees)
        pageindex = PageIndexPipeline(tree_dir="data/pageindex_corpus2", docs_root="data/document2")
        results["PageIndex"] = eval_mode("PageIndex", pageindex, retrieve_pageindex, questions)
        _save(results, questions)

    print("\n" + "=" * 70)
    for mode in [m for m in ("Normal", "Graph", "PageIndex") if m in results]:
        m = aggregate(results[mode])
        print(f"{mode:<10} acc={m['accuracy']:.2f} ({m['correct']}/{m['n']})  abstain={m['abstention_rate']:.2f}  "
              f"GREEN={m['green_rate']}  RED={m['red_rate']}  Hit@5={m['retrieval_hit_at_5']}  "
              f"lat={m['avg_latency_s']}s  cost=${m['est_cost_usd']}")
    print("=" * 70)


def _save(results, questions):
    out = {"benchmark": TEST,
           "model": DEP,
           "n": len(questions),
           "aggregate": {m: aggregate(r) for m, r in results.items()},
           "per_question": results}
    os.makedirs("results", exist_ok=True)
    open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
