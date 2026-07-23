"""
experiment_manager.py — the ablation runner.

Iterates the declarative YAML configs in config/experiments/, runs the verified
test set through the matching pipeline with the config's component flags, grades
every answer identically, and dumps unified results to
results/ablation_results.json + results/comparison_table.csv.

Design choices (so the ablation is a FAIR component comparison):
  - ALL configs use the IDENTICAL hardened generation prompt (SHARED_PROMPT);
    only RETRIEVAL differs across configs. This isolates the retrieval-component
    effect, which is the whole point of an ablation.
  - Metrics computed: correctness vs ground truth (CORRECT/PARTIAL/INCORRECT),
    abstention rate, G/Y/R citation faithfulness, DETERMINISTIC retrieval Hit@5 +
    MRR (noise-free, retrieval modes only), latency, prompt/completion tokens,
    est. USD cost, and per-category breakdown.
  - The fuller metric list in the YAMLs (RAGAS faithfulness/relevancy, citation
    precision/recall, context_rot_index, pillar_attribution) is NOT yet wired —
    those need extra infrastructure; this runner covers the core comparison axes.

Runnable configs (7 of 9): normal_dense_only, normal_dense_bm25,
normal_dense_bm25_fusion, normal_dense_bm25_fusion_reranker, graph_rag,
pageindex, full_context_stuffing. The two chunking configs (normal_semantic_chunk,
normal_hierarchical_chunk) need re-ingested Qdrant collections that don't exist —
they are SKIPPED with an explicit "needs re-ingestion" note rather than faked.

Usage:
    python -m src.evaluation.experiment_manager --config config/experiments/graph_rag.yaml
    python -m src.evaluation.experiment_manager --all
    python -m src.evaluation.experiment_manager --all --limit 5     # quick smoke
"""

import argparse
import concurrent.futures
import csv
import json
import os
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

import yaml
from dotenv import load_dotenv
from openai import AzureOpenAI

from src.validation.citation_validator import validate_citations

load_dotenv()

TEST = Path("data/test_set/test_questions.json")
EXP_DIR = Path("config/experiments")
RESULTS_DIR = Path("results")
REQ_TIMEOUT = 90.0
QUESTION_TIMEOUT = 180  # per-question wall-clock cap (seconds); protects against hung API calls
LIVE_CHUNK_STRATEGY = "hierarchical"   # the strategy the live Qdrant collection was built with

# Per-corpus store/pipeline routing (mirrors api/routes/query.py CORPUS_CONFIG).
# corpus1 values equal the historical hardcoded defaults, so an unspecified
# --corpus (default corpus1) reproduces prior corpus-1 ablation behaviour exactly.
CORPUS_CFG = {
    "corpus1": {"collection": "faculty_handbook", "database": "thesis-mdv2",
                "tree_dir": "data/pageindex", "docs_root": "data/document1",
                "bm25": "data/processed/chunks_corpus1.json", "metadata_boost": False},
    "corpus2": {"collection": "nestle_corpus2", "database": "corpus2",
                "tree_dir": "data/pageindex_corpus2", "docs_root": "data/document2",
                "bm25": "data/processed/chunks_corpus2.json", "metadata_boost": True},
}
# output filenames — main() overrides these per corpus so corpus-2 runs never
# clobber corpus-1's ablation_results.json / comparison_table.csv.
OUT_JSON = "ablation_results.json"
OUT_CSV = "comparison_table.csv"

# Azure GPT pricing (same hardcoded rates as api/routes/query.py)
PRICE_PROMPT = 0.005 / 1000
PRICE_COMPLETION = 0.015 / 1000

# IDENTICAL hardened generation prompt for every config (ports the Phase C C1
# abstention discipline). Only retrieval varies across configs.
SHARED_PROMPT = """You are a helpful assistant answering questions about the University of Michigan Faculty Handbook and related institutional policy documents.

You will be given a question and a list of relevant source excerpts. Each source is labelled [Source 1], [Source 2], etc. and includes the document name, page number, and section.

FIRST, decide whether the sources actually contain the SPECIFIC fact the question asks for.
- If they do NOT, reply with ONLY this exact sentence and nothing else:
  "I don't have enough information in the provided sources to answer this question."
  Do not describe related, adjacent, or partial information when the specific answer is absent.

If, and only if, the sources DO contain the specific answer:
- Answer thoroughly using ONLY the provided sources.
- Cite sources inline using [Source N] notation after every claim.
- If the answer spans multiple sources, cite each one where relevant.
- Use bullet points or structured formatting when listing multiple facts.
"""

JUDGE_SYSTEM = """You are grading a RAG system's answer against the known-correct (ground-truth) answer for a University of Michigan policy question.

Output a JSON object: {"grade": "...", "reason": "..."}
grade is exactly one of:
- "CORRECT"   : the system's answer conveys the same key fact(s) as the ground-truth answer (wording may differ).
- "PARTIAL"   : partially right — captures some of the ground truth but misses a key element, or adds a minor inaccuracy.
- "INCORRECT" : wrong, contradicts the ground truth, or fails to answer (including refusing when the answer was available).
reason: one short sentence.
Judge ONLY on factual agreement with the ground truth, not on style or citations."""


# ---------------------------------------------------------------------------
# Shared grading helpers (consistent with _run_eval_50.py / Phase C)
# ---------------------------------------------------------------------------

def detect_abstain(answer: str) -> bool:
    if not answer or not answer.strip():
        return True
    norm = re.sub(r"[*#`_]+", "", answer).lower()
    norm = re.sub(r"\s+", " ", norm).strip()
    canonical = ("i don't have enough information in the provided sources",
                 "i do not have enough information in the provided sources")
    if any(c in norm for c in canonical):
        return True
    head = norm[:200]
    openers = ("i don't have enough information", "i do not have enough information",
               "i cannot answer", "the provided sources do not", "the sources do not",
               "no information is available", "the sources provided do not")
    if head.startswith(openers):
        return True
    if "[source" not in answer.lower():
        return True
    return False


def correctness_judge(llm, dep, question, expected, answer):
    try:
        r = llm.chat.completions.create(
            model=dep,
            messages=[{"role": "system", "content": JUDGE_SYSTEM},
                      {"role": "user", "content":
                       f"QUESTION:\n{question}\n\nGROUND-TRUTH ANSWER:\n{expected}\n\nSYSTEM ANSWER:\n{answer}\n\nGrade the system answer. Return only the JSON object."}],
            temperature=0.0, max_completion_tokens=300)
        raw = r.choices[0].message.content.strip()
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        obj = json.loads(m.group(0)) if m else {}
        g = (obj.get("grade") or "INCORRECT").upper().strip()
        return (g if g in ("CORRECT", "PARTIAL", "INCORRECT") else "INCORRECT"), obj.get("reason", "")
    except Exception as e:
        return "INCORRECT", f"[judge error] {e}"


def generate(llm, dep, question, ctx):
    """Generate an answer with the shared prompt; return (answer, prompt_tok, completion_tok)."""
    r = llm.chat.completions.create(
        model=dep,
        messages=[{"role": "system", "content": SHARED_PROMPT},
                  {"role": "user", "content": f"Question: {question}\n\nSources:\n{ctx}"}],
        temperature=0.0)
    ans = r.choices[0].message.content.strip() if r.choices else ""
    pt = (r.usage.prompt_tokens or 0) if r.usage else 0
    ct = (r.usage.completion_tokens or 0) if r.usage else 0
    return ans, pt, ct


# ---------------------------------------------------------------------------
# Deterministic retrieval@k matching (noise-free; retrieval modes only)
# ---------------------------------------------------------------------------

def _norm_doc(s):
    s = re.sub(r"[^a-z0-9 ]+", " ", (s or "").lower())
    return re.sub(r"\s+", " ", s).strip()


def _doc_match(gt, got):
    a, b = _norm_doc(gt), _norm_doc(got)
    if not a or not b:
        return False
    short, long = (a, b) if len(a) <= len(b) else (b, a)
    return short[:8] in long or long[:8] in short


def _gt_targets(q):
    targets = []
    for key in ("source", "source_secondary"):
        src = q.get(key)
        if isinstance(src, dict) and src.get("page_number") is not None:
            targets.append((src.get("doc_name", ""), src.get("page_number")))
    return targets


def _hit_rank(sources, q):
    """1-based rank of the first retrieved source matching any GT target, else 0.
    `sources` = list of (doc_name, page_number)."""
    targets = _gt_targets(q)
    if not targets:
        return None  # no ground-truth page (unanswerable) — excluded from hit@k
    best = 0
    for gt_doc, gt_page in targets:
        for i, (doc, page) in enumerate(sources, 1):
            if page is not None and abs((page or -999) - gt_page) <= 1 and _doc_match(gt_doc, doc):
                if best == 0 or i < best:
                    best = i
                break
    return best


# ---------------------------------------------------------------------------
# Per-mode pipeline runner: builds the pipeline from config, returns a
# (ctx, validation_sources, retrieval_pages) tuple per question.
# ---------------------------------------------------------------------------

class ExperimentRunner:
    def __init__(self, config):
        self.config = config
        self.mode = config["mode"]
        self._closers = []
        if self.mode == "normal":
            from src.normal_rag.pipeline import NormalRAGPipeline
            nr = config.get("normal_rag", {})
            self.pipe = NormalRAGPipeline(
                use_dense=nr.get("use_dense", True),
                use_bm25=nr.get("use_bm25", True),
                use_fusion=nr.get("use_fusion", True),
                use_reranker=nr.get("use_reranker", True),
                candidate_k=nr.get("candidate_k", 10),
                final_top_k=nr.get("final_top_k", 5),
                rrf_k=nr.get("rrf_k", 60),
                bm25_chunks_path=nr.get("bm25_chunks_path"),
            )
        elif self.mode == "graph":
            from src.graph_rag.graph_retriever import GraphRetriever
            gr = config.get("graph_rag", {})
            self.pipe = GraphRetriever(
                top_k=gr.get("top_k", 5),
                use_entity=gr.get("use_entity", True),
                use_ppr=gr.get("use_ppr", True),
                use_chunk_direct=gr.get("use_chunk_direct", True),
                use_chunk_ppr=gr.get("use_chunk_ppr", True),
                ppr_seed_count=gr.get("ppr_seed_count", 5),
                metadata_boost=gr.get("metadata_boost", False),
            )
            self._closers.append(self.pipe.close)
        elif self.mode == "pageindex":
            from src.pageindex_rag.pipeline import PageIndexPipeline
            pi = config.get("pageindex", {})
            self.pipe = PageIndexPipeline(max_depth=pi.get("max_depth", None),
                                          tree_dir=pi.get("tree_dir"),
                                          docs_root=pi.get("docs_root"))
            self.top_k = pi.get("top_k", 5)
        elif self.mode == "full_context":
            self.fc_ctx = self._load_full_context(config.get("full_context", {}))
        else:
            raise ValueError(f"Unsupported mode: {self.mode}")

    def _load_full_context(self, fc):
        """Load the whole corpus from Neo4j chunks, numbered [Source N], truncated to max_tokens."""
        from src.graph_rag.graph_store import GraphStore
        store = GraphStore()
        try:
            with store.driver.session(database=store.database) as s:
                recs = s.run(
                    "MATCH (c:Chunk)-[:PART_OF]->(d:Document) "
                    "RETURN d.doc_name AS doc, c.page_number AS page, c.section AS section, c.text AS text "
                    "ORDER BY d.doc_name, c.page_number")
                rows = [dict(r) for r in recs]
        finally:
            store.close()
        max_chars = int(fc.get("max_tokens", 128000)) * 4  # ~4 chars/token
        blocks, total = [], 0
        for i, r in enumerate(rows, 1):
            blk = f"[Source {i}]\nDocument: {r['doc']}\nPage: {r['page']} | Section: {r['section']}\nText: {r['text']}\n"
            if total + len(blk) > max_chars:
                break
            blocks.append(blk)
            total += len(blk)
        return "\n---\n".join(blocks)

    def retrieve(self, question):
        """Return (ctx_string, validation_sources, retrieval_pages).
        validation_sources = list of {source_num, text, doc_name, page_number} for G/Y/R.
        retrieval_pages = list of (doc_name, page_number) for deterministic hit@k (None for full_context)."""
        if self.mode == "normal":
            res = self.pipe.retrieve(question, top_k=self.config.get("normal_rag", {}).get("final_top_k", 5))
            ctx = "\n---\n".join(
                f"[Source {i}]\nDocument: {s.doc_name}\nPage: {s.page_number} | Section: {s.section}\nText: {s.text}\n"
                for i, s in enumerate(res.sources, 1))
            vs = [{"source_num": i, "text": s.text, "doc_name": s.doc_name, "page_number": s.page_number}
                  for i, s in enumerate(res.sources, 1)]
            pages = [(s.doc_name, s.page_number) for s in res.sources]
            return ctx, vs, pages
        if self.mode == "graph":
            ret = self.pipe.retrieve(question)
            ctx = "\n---\n".join(
                f"[Source {i}]\nDocument: {s.doc_name}\nPage: {s.page_number} | Section: {s.section}\nText: {s.text_span}\n"
                for i, s in enumerate(ret.sources, 1))
            vs = [{"source_num": i, "text": s.text_span, "doc_name": s.doc_name, "page_number": s.page_number}
                  for i, s in enumerate(ret.sources, 1)]
            pages = [(s.doc_name, s.page_number) for s in ret.sources]
            return ctx, vs, pages
        if self.mode == "pageindex":
            res = self.pipe.retrieve(question, top_k=self.top_k)
            ctx = "\n---\n".join(
                f"[Source {i}]\nDocument: {s.doc_name}\nSection: {s.section}\nPages: {s.start_page}-{s.end_page}\nText: {s.text}\n"
                for i, s in enumerate(res.sources, 1))
            vs = [{"source_num": i, "text": s.text, "doc_name": s.doc_name, "page_number": s.start_page}
                  for i, s in enumerate(res.sources, 1)]
            pages = [(s.doc_name, s.start_page) for s in res.sources]
            return ctx, vs, pages
        # full_context
        return self.fc_ctx, [], None

    def close(self):
        for c in self._closers:
            try: c()
            except Exception: pass


# ---------------------------------------------------------------------------
# Run one experiment over the question set
# ---------------------------------------------------------------------------

def is_blocked(config):
    """Return a reason string if this config can't run with current infra, else None."""
    if config["mode"] == "normal":
        strat = config.get("normal_rag", {}).get("chunk_strategy", LIVE_CHUNK_STRATEGY)
        if strat != LIVE_CHUNK_STRATEGY:
            return (f"needs a Qdrant collection re-ingested with chunk_strategy='{strat}' "
                    f"(live collection is '{LIVE_CHUNK_STRATEGY}'); not built")
    if config["mode"] in ("hybrid", "agentic"):
        return f"mode '{config['mode']}' has no pipeline (deferred)"
    return None


def run_experiment(config, questions, llm, dep, limit=None):
    qs = questions[:limit] if limit else questions
    eid = config["experiment"]["id"]
    blocked = is_blocked(config)
    if blocked:
        print(f"  SKIP {eid}: {blocked}")
        return {"experiment_id": eid, "name": config["experiment"]["name"], "mode": config["mode"],
                "status": "blocked", "reason": blocked, "metrics": {}, "per_question": []}

    print(f"\n=== {eid} ({config['mode']}) — {len(qs)} questions ===")
    runner = ExperimentRunner(config)
    per_q = []
    try:
        _executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        for i, q in enumerate(qs, 1):
            qid, cat = q["id"], q["category"]
            is_unans = (cat == "unanswerable")
            t0 = time.time()
            try:
                fut = _executor.submit(runner.retrieve, q["question"])
                try:
                    ctx, vs, pages = fut.result(timeout=QUESTION_TIMEOUT)
                except concurrent.futures.TimeoutError:
                    dt = time.time() - t0
                    per_q.append({"id": qid, "category": cat, "correctness": "INCORRECT",
                                  "abstained": False, "citation_grades": [], "latency_s": round(dt, 1),
                                  "prompt_tokens": 0, "completion_tokens": 0, "hit_rank": None,
                                  "error": f"TIMEOUT after {dt:.0f}s"})
                    print(f"  [{i}/{len(qs)}] {qid} ({cat}) -> TIMEOUT after {dt:.0f}s — skipping")
                    continue
                ans, pt, ct = generate(llm, dep, q["question"], ctx)
                dt = time.time() - t0
                abst = detect_abstain(ans)
                if is_unans:
                    grade = "CORRECT" if abst else "INCORRECT"
                elif abst:
                    grade = "INCORRECT"
                else:
                    grade, _ = correctness_judge(llm, dep, q["question"], q["expected_answer"], ans)
                # full_context returns no per-[Source N] structure (vs == []), so skip
                # G/Y/R there rather than grading real citations against an empty source
                # block (which the judge would systematically mark RED — meaningless).
                gyr = validate_citations(ans, vs) if (vs and not abst) else []
                rank = _hit_rank(pages, q) if pages is not None else None
                per_q.append({"id": qid, "category": cat, "correctness": grade, "abstained": abst,
                              "citation_grades": gyr, "latency_s": round(dt, 1),
                              "prompt_tokens": pt, "completion_tokens": ct, "hit_rank": rank})
                print(f"  [{i}/{len(qs)}] {qid} ({cat}) -> {grade} abstain={abst} {dt:.0f}s")
            except Exception as e:
                per_q.append({"id": qid, "category": cat, "correctness": "INCORRECT",
                              "error": f"{type(e).__name__}: {str(e)[:160]}"})
                print(f"  [{i}/{len(qs)}] {qid} -> ERROR {type(e).__name__}: {str(e)[:120]}")
        _executor.shutdown(wait=False)
    finally:
        runner.close()

    return {"experiment_id": eid, "name": config["experiment"]["name"], "mode": config["mode"],
            "status": "done", "config": config.get(config["mode"], config.get("normal_rag", {})),
            "metrics": aggregate(per_q), "per_question": per_q}


def aggregate(per_q):
    n = len(per_q)
    if not n:
        return {}
    c = Counter(r.get("correctness") for r in per_q)
    ab = sum(1 for r in per_q if r.get("abstained"))
    g = Counter()
    for r in per_q:
        for x in (r.get("citation_grades") or []):
            gr = (x.get("grade") or x.get("label") or "").upper()
            if gr: g[gr] += 1
    claims = sum(g.values())
    # deterministic retrieval hit@5 / mrr over questions with a ground-truth page
    ranked = [r["hit_rank"] for r in per_q if r.get("hit_rank") is not None]
    hits = sum(1 for x in ranked if x and x > 0)
    mrr = sum((1.0 / x) for x in ranked if x and x > 0) / len(ranked) if ranked else None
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
        "n": n,
        "correct": c.get("CORRECT", 0), "partial": c.get("PARTIAL", 0), "incorrect": c.get("INCORRECT", 0),
        "accuracy": round(c.get("CORRECT", 0) / n, 3),
        "abstention_rate": round(ab / n, 3),
        "green_rate": round(g.get("GREEN", 0) / claims, 3) if claims else None,
        "yellow_rate": round(g.get("YELLOW", 0) / claims, 3) if claims else None,
        "red_rate": round(g.get("RED", 0) / claims, 3) if claims else None,
        "n_claims": claims,
        "retrieval_hit_at_5": round(hits / len(ranked), 3) if ranked else None,
        "retrieval_mrr": round(mrr, 3) if mrr is not None else None,
        "avg_latency_s": round(sum(lat) / n, 2),
        "max_latency_s": round(max(lat), 1) if lat else 0,
        "avg_prompt_tokens": round(sum(pt) / n),
        "avg_completion_tokens": round(sum(ct) / n),
        "est_cost_usd": round(cost, 4),
        "by_category": {k: {"correct": v[0], "total": v[1]} for k, v in bycat.items()},
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def write_outputs(results):
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / OUT_JSON).write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    # comparison_table.csv — one row per experiment
    cols = ["experiment_id", "mode", "status", "n", "accuracy", "correct", "partial", "incorrect",
            "abstention_rate", "green_rate", "red_rate", "retrieval_hit_at_5", "retrieval_mrr",
            "avg_latency_s", "max_latency_s", "avg_prompt_tokens", "est_cost_usd"]
    with (RESULTS_DIR / OUT_CSV).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in results:
            m = r.get("metrics", {})
            w.writerow([r["experiment_id"], r["mode"], r["status"]] +
                       [m.get(k, "") for k in cols[3:]])
    print(f"\nWrote {RESULTS_DIR/OUT_JSON} + {RESULTS_DIR/OUT_CSV}")


def print_table(results):
    print("\n" + "=" * 96)
    print(f"{'experiment':<36}{'acc':>6}{'abst':>6}{'GREEN':>7}{'RED':>6}{'Hit@5':>7}{'lat':>7}{'cost$':>8}")
    print("-" * 96)
    for r in results:
        if r["status"] != "done":
            print(f"{r['experiment_id']:<36}  SKIPPED ({r.get('reason','')[:44]})")
            continue
        m = r["metrics"]
        def f(x, p=""): return (f"{x}{p}" if x is not None else "—")
        print(f"{r['experiment_id']:<36}{f(m.get('accuracy')):>6}{f(m.get('abstention_rate')):>6}"
              f"{f(m.get('green_rate')):>7}{f(m.get('red_rate')):>6}{f(m.get('retrieval_hit_at_5')):>7}"
              f"{f(m.get('avg_latency_s'),'s'):>7}{f(m.get('est_cost_usd')):>8}")
    print("=" * 96)


def _inject_corpus(config, corpus):
    """Inject per-corpus store/pipeline params into a loaded config (in place).
    corpus1 injects the historical defaults, so behaviour is unchanged there."""
    cfg = CORPUS_CFG[corpus]
    mode = config.get("mode")
    if mode == "normal":
        config.setdefault("normal_rag", {})["bm25_chunks_path"] = cfg["bm25"]
    elif mode == "graph":
        config.setdefault("graph_rag", {})["metadata_boost"] = cfg["metadata_boost"]
    elif mode == "pageindex":
        pi = config.setdefault("pageindex", {})
        pi["tree_dir"] = cfg["tree_dir"]
        pi["docs_root"] = cfg["docs_root"]
    # full_context reads Neo4j via NEO4J_DATABASE env (set below) — no config inject needed
    return config


def main():
    global TEST, OUT_JSON, OUT_CSV
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", help="path to a single experiment YAML")
    ap.add_argument("--all", action="store_true", help="run every config in config/experiments/")
    ap.add_argument("--limit", type=int, default=None, help="run only the first N questions (smoke)")
    ap.add_argument("--corpus", choices=["corpus1", "corpus2"], default="corpus1",
                    help="which corpus's stores to target (default corpus1 = historical behaviour)")
    ap.add_argument("--test", default=None, help="override test-set JSON path")
    ap.add_argument("--out", default=None, help="output basename stem (writes <stem>.json + <stem>.csv)")
    args = ap.parse_args()

    if not args.config and not args.all:
        ap.error("pass --config <path> or --all")

    # Corpus routing: env vars drive Qdrant collection + Neo4j database (read at
    # pipeline construction); test-set + output paths chosen per corpus.
    cfg = CORPUS_CFG[args.corpus]
    os.environ["QDRANT_COLLECTION"] = cfg["collection"]
    os.environ["NEO4J_DATABASE"] = cfg["database"]
    if args.test:
        TEST = Path(args.test)
    elif args.corpus == "corpus2":
        TEST = Path("data/test_set/test_questions_corpus2_v2.json")
    if args.out:
        OUT_JSON, OUT_CSV = f"{args.out}.json", f"{args.out}.csv"
    elif args.corpus == "corpus2":
        OUT_JSON, OUT_CSV = "ablation_results_corpus2.json", "comparison_table_corpus2.csv"
    print(f"CORPUS={args.corpus}  collection={cfg['collection']}  db={cfg['database']}  "
          f"test={TEST.name}  out={OUT_JSON}")

    questions = json.loads(TEST.read_text(encoding="utf-8"))["questions"]
    llm = AzureOpenAI(api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                      api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                      azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
                      timeout=REQ_TIMEOUT, max_retries=6)
    dep = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

    if args.all:
        config_paths = sorted(EXP_DIR.glob("*.yaml"))
    else:
        config_paths = [Path(args.config)]

    # Load any previously-written results so single runs merge rather than overwrite.
    results_path = RESULTS_DIR / OUT_JSON
    if results_path.exists():
        try:
            existing = json.loads(results_path.read_text(encoding="utf-8"))
            results = existing if isinstance(existing, list) else []
        except Exception:
            results = []
    else:
        results = []

    for p in config_paths:
        config = yaml.safe_load(p.read_text(encoding="utf-8"))
        if "experiment" not in config or "mode" not in config:
            print(f"  skip {p.name}: not an experiment config")
            continue
        _inject_corpus(config, args.corpus)
        eid = config.get("experiment", {}).get("id", p.stem)
        # Remove stale entry for this experiment so we replace it cleanly.
        results = [r for r in results if r.get("experiment_id") != eid]
        results.append(run_experiment(config, questions, llm, dep, limit=args.limit))
        write_outputs(results)  # incremental save (crash-resume of the batch)

    print_table(results)
    write_outputs(results)


if __name__ == "__main__":
    main()
