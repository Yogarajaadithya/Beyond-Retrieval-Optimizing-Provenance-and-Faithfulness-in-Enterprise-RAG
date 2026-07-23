"""Resume the corpus-2 v2 eval (gpt-5.1):
  1. patch the errored Normal rows already on disk,
  2. run Graph leg, 3. run PageIndex leg.
Resilient: max_retries=6 client + one auto re-run of any errored rows per mode.
Saves incrementally to the same OUT file.
"""
import json
import os

os.environ["QDRANT_COLLECTION"] = "nestle_corpus2"
os.environ["NEO4J_DATABASE"] = "corpus2"

from dotenv import load_dotenv
from openai import AzureOpenAI

import _run_corpus2_eval as R

load_dotenv()

TEST = "data/test_set/test_questions_corpus2_v2.json"
OUT = "results/corpus2_v2_eval_gpt51.json"
R.TEST, R.OUT = TEST, OUT

# resilient client so Azure overload windows don't poison rows
R.llm = AzureOpenAI(api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                    azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
                    timeout=150, max_retries=6)
# bump the citation validator's client too (best-effort)
try:
    import src.validation.citation_validator as CV
    CV.client = AzureOpenAI(api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                            api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                            azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
                            timeout=120, max_retries=6)
except Exception as e:
    print("(could not bump validator client:", e, ")")

questions = json.loads(open(TEST, encoding="utf-8").read())["questions"]
qby_id = {q["id"]: q for q in questions}

data = json.loads(open(OUT, encoding="utf-8").read())
results = {k: v for k, v in data.get("per_question", {}).items()}


def run_resilient(name, pipe, retriever, qs):
    """Run a mode, then auto re-run any rows that errored, once."""
    rows = R.eval_mode(name, pipe, retriever, qs)
    errored_ids = [r["id"] for r in rows if r.get("error")]
    if errored_ids:
        print(f"  [{name}] re-running {len(errored_ids)} errored rows: {errored_ids}")
        redo = R.eval_mode(f"{name}-retry", pipe, retriever, [qby_id[i] for i in errored_ids])
        rmap = {r["id"]: r for r in redo}
        rows = [rmap.get(r["id"], r) for r in rows]
    return rows


# ---- 1. Patch errored Normal rows ----
errored = [r["id"] for r in results.get("Normal", []) if r.get("error")]
if errored:
    print(f"=== Patching {len(errored)} errored Normal rows: {errored} ===")
    from src.normal_rag.pipeline import NormalRAGPipeline
    normal = NormalRAGPipeline(use_dense=True, use_bm25=True, use_fusion=True, use_reranker=True,
                               bm25_chunks_path="data/processed/chunks_corpus2.json")
    patched = run_resilient("Normal-patch", normal, R.retrieve_normal, [qby_id[i] for i in errored])
    pmap = {r["id"]: r for r in patched}
    results["Normal"] = [pmap.get(r["id"], r) for r in results["Normal"]]
    R._save(results, questions)
    print("  Normal patched + saved.")
else:
    print("=== No errored Normal rows to patch ===")

# ---- 2. Graph leg ----
print("=== Graph leg ===")
from src.graph_rag.graph_retriever import GraphRetriever
graph = GraphRetriever(metadata_boost=True)
results["Graph"] = run_resilient("Graph", graph, R.retrieve_graph, questions)
try:
    graph.close()
except Exception:
    pass
R._save(results, questions)
print("  Graph saved.")

# ---- 3. PageIndex leg ----
print("=== PageIndex leg ===")
from src.pageindex_rag.pipeline import PageIndexPipeline
pageindex = PageIndexPipeline(tree_dir="data/pageindex_corpus2", docs_root="data/document2")
results["PageIndex"] = run_resilient("PageIndex", pageindex, R.retrieve_pageindex, questions)
R._save(results, questions)
print("  PageIndex saved.")

# ---- Final summary ----
print("\n" + "=" * 72)
for mode in ("Normal", "Graph", "PageIndex"):
    if mode in results:
        m = R.aggregate(results[mode])
        n_err = sum(1 for r in results[mode] if r.get("error"))
        print(f"{mode:<10} acc={m['accuracy']:.2f} ({m['correct']}/{m['n']})  "
              f"abstain={m['abstention_rate']:.2f}  GREEN={m['green_rate']}  RED={m['red_rate']}  "
              f"Hit@5={m['retrieval_hit_at_5']}  lat={m['avg_latency_s']}s  cost=${m['est_cost_usd']}  err={n_err}")
print("=" * 72)
