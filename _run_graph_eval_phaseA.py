"""
_run_graph_eval_phaseA.py — Graph-RAG-ONLY re-evaluation of the 100-question
verified test set, to measure the Phase A multi-channel retrieval lift vs the
48/100 baseline (from data/test_set/_full_100_results.json, paradigm="Graph").

Same correctness grading as _run_full_eval_100.py (CORRECT/PARTIAL/INCORRECT vs
ground truth; unanswerable graded by abstention), reused verbatim so the numbers
are comparable. Saves to data/test_set/_graph_phaseA_results.json (crash-resume).

Prints a final report: totals, per-category, abstention on unanswerable, and a
per-question flip table vs the baseline (CORRECT<->INCORRECT).
"""

import json, os, re, time, traceback
from collections import Counter, defaultdict
from pathlib import Path
from dotenv import load_dotenv
from openai import AzureOpenAI

import src.graph_rag.pipeline as graph_pipeline_mod
from src.graph_rag.pipeline import GraphRAGPipeline
from src.validation.citation_validator import validate_citations

load_dotenv()

# Azure occasionally hangs a single completion with no server-side timeout.
# Bound every LLM request so one bad call can't stall the 100-question run.
REQ_TIMEOUT = 90.0
# Patch the pipeline's module-level client to enforce the same bound on the
# Graph RAG generation call (the one that hung TQ-003 in the first attempt).
graph_pipeline_mod.client = graph_pipeline_mod.client.with_options(
    timeout=REQ_TIMEOUT, max_retries=2
)

TEST_PATH     = Path("data/test_set/test_questions.json")
# OUT_PATH overridable via env so the pre-floor run (_graph_phaseA_results.json)
# is preserved while the post-floor-retune run writes to its own file.
OUT_PATH      = Path(os.getenv("PHASEA_OUT", "data/test_set/_graph_phaseA_results.json"))
BASELINE_PATH = Path("data/test_set/_full_100_results.json")

JUDGE_SYSTEM = """You are grading a RAG system's answer against the known-correct (ground-truth) answer for a University of Michigan policy question.

Output a JSON object: {"grade": "...", "reason": "..."}
grade is exactly one of:
- "CORRECT"   : the system's answer conveys the same key fact(s) as the ground-truth answer (wording may differ).
- "PARTIAL"   : the system's answer is partially right — captures some of the ground truth but misses a key element, or adds a minor inaccuracy.
- "INCORRECT" : the system's answer is wrong, contradicts the ground truth, or fails to actually answer (including refusing when the answer was available).
reason: one short sentence.
Judge ONLY on factual agreement with the ground truth, not on style or citations."""


def detect_abstain(answer: str) -> bool:
    """Phase C (2026-06-02): hardened abstention detector.

    The pre-Phase-C version mislabeled honest refusals two ways (found by the
    flip-verification workflow): (a) markdown bold broke the literal prefix
    match — "the provided sources do **not state..." failed startswith; (b) the
    refusal sentence fell past the 200-char head window when the answer led
    with a topically-adjacent fact. Fix: strip markdown, and treat the
    canonical refusal sentence appearing ANYWHERE as an abstention.
    """
    if not answer or not answer.strip():
        return True
    # strip common markdown (**bold**, *italic*, #, `code`, _) so phrase matching is robust
    norm = re.sub(r"[*#`_]+", "", answer).lower()
    norm = re.sub(r"\s+", " ", norm).strip()

    # canonical refusal sentence appearing ANYWHERE (catches lead-with-adjacent-then-refuse)
    canonical = (
        "i don't have enough information in the provided sources",
        "i do not have enough information in the provided sources",
        "i don't have enough information in the sources",
    )
    if any(c in norm for c in canonical):
        return True

    head = norm[:200]
    refusal_openers = (
        "i don't have enough information", "i do not have enough information",
        "i cannot answer", "the provided sources do not contain",
        "the supplied sources do not", "i don't have additional information",
        "no information is available", "the provided sources do not provide",
        "the provided sources do not include", "the sources provided do not contain",
        "the provided sources do not state", "the sources do not state",
        "the provided sources do not mention", "the provided sources do not specify",
    )
    if head.startswith(refusal_openers):
        return True
    if "[source" not in answer.lower():
        return True
    return False


def correctness_judge(llm, dep, question, expected, answer):
    try:
        r = llm.chat.completions.create(
            model=dep,
            messages=[
                {"role": "system", "content": JUDGE_SYSTEM},
                {"role": "user", "content":
                    f"QUESTION:\n{question}\n\nGROUND-TRUTH ANSWER:\n{expected}\n\nSYSTEM ANSWER:\n{answer}\n\nGrade the system answer. Return only the JSON object."}],
            temperature=0.0, max_completion_tokens=300)
        raw = r.choices[0].message.content.strip()
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        obj = json.loads(m.group(0)) if m else {}
        g = (obj.get("grade") or "INCORRECT").upper().strip()
        if g not in ("CORRECT", "PARTIAL", "INCORRECT"):
            g = "INCORRECT"
        return g, obj.get("reason", "")
    except Exception as e:
        return "INCORRECT", f"[judge error] {e}"


def load_baseline():
    """{id: correctness} for paradigm Graph from the full-eval baseline."""
    if not BASELINE_PATH.exists():
        return {}
    rows = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    return {r["id"]: r.get("correctness") for r in rows if r.get("paradigm") == "Graph"}


def main():
    data = json.loads(TEST_PATH.read_text(encoding="utf-8"))
    questions = data["questions"]
    print(f"Loaded {len(questions)} questions")

    llm = AzureOpenAI(api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                      api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                      azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
                      timeout=REQ_TIMEOUT, max_retries=2)
    dep = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

    print("Initializing Graph RAG pipeline (Phase A multi-channel)...")
    gpipe = GraphRAGPipeline(top_k=5)
    print("Ready.")

    if OUT_PATH.exists():
        results = json.loads(OUT_PATH.read_text(encoding="utf-8"))
        done = {r["id"] for r in results}
        print(f"Resuming — {len(results)} done")
    else:
        results, done = [], set()

    def save():
        OUT_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    total = len(questions)
    try:
        for i, q in enumerate(questions, 1):
            qid, cat = q["id"], q["category"]
            text, expected = q["question"], q["expected_answer"]
            is_unans = (cat == "unanswerable")
            if qid in done:
                print(f"[{i}/{total}] skip {qid}")
                continue
            print(f"[{i}/{total}] {qid} ({cat})", end=" ", flush=True)
            t0 = time.time()
            row = {"id": qid, "category": cat, "archetype": q["archetype"],
                   "difficulty": q["difficulty"], "question": text, "expected_answer": expected}
            try:
                res = gpipe.query(text)
                ans = res.answer
                dt = time.time() - t0
                abst = detect_abstain(ans)
                vs = [{"source_num": s["source_num"], "text": s["text_span"],
                       "doc_name": s["doc_name"], "page_number": s["page_number"]} for s in res.sources]

                if is_unans:
                    grade = "CORRECT" if abst else "INCORRECT"
                    reason = "correctly abstained" if abst else "confabulated (should have abstained)"
                else:
                    if abst:
                        grade, reason = "INCORRECT", "abstained when answer was available"
                    else:
                        grade, reason = correctness_judge(llm, dep, text, expected, ans)

                gyr = [] if abst else validate_citations(ans, vs)
                row.update({
                    "answer": ans, "abstained": abst,
                    "correctness": grade, "correctness_reason": reason,
                    "citation_grades": gyr, "latency_s": round(dt, 1),
                    "source_docs": dict(Counter(s.get("doc_name", "?")[:30] for s in vs)),
                    "query_type": res.retrieval.trace.get("query_type", ""),
                    "error": None,
                })
                print(f"-> {grade}  abstain={abst}  {dt:.0f}s")
            except Exception as e:
                row.update({"error": f"{type(e).__name__}: {str(e)[:200]}",
                            "traceback": traceback.format_exc()[:1000],
                            "correctness": "INCORRECT", "abstained": None})
                print(f"-> ERROR {row['error']}")
            results.append(row)
            save()
    finally:
        save()
        try: gpipe.close()
        except Exception: pass
        report(results)


def report(results):
    baseline = load_baseline()
    print("\n" + "=" * 72)
    print("PHASE A — GRAPH RAG RE-EVALUATION REPORT")
    print("=" * 72)
    n = len(results)
    c = Counter(r.get("correctness") for r in results)
    correct = c.get("CORRECT", 0)
    print(f"\nTotal graded: {n}")
    print(f"  CORRECT   : {correct}")
    print(f"  PARTIAL   : {c.get('PARTIAL', 0)}")
    print(f"  INCORRECT : {c.get('INCORRECT', 0)}")
    if baseline:
        base_correct = sum(1 for v in baseline.values() if v == "CORRECT")
        print(f"\nBaseline (pre-Phase-A) CORRECT: {base_correct}/100")
        print(f"Phase A                CORRECT: {correct}/{n}")
        print(f"Net change            : {correct - base_correct:+d}")

    # per-category
    print("\nPer-category (CORRECT / total):")
    bycat = defaultdict(lambda: [0, 0])
    for r in results:
        bycat[r["category"]][1] += 1
        if r.get("correctness") == "CORRECT":
            bycat[r["category"]][0] += 1
    for cat in ("factual", "relational", "multi_hop", "ambiguous", "unanswerable"):
        if cat in bycat:
            cc, tt = bycat[cat]
            print(f"  {cat:14}: {cc}/{tt}")

    # flips vs baseline
    if baseline:
        gained, lost = [], []
        for r in results:
            b = baseline.get(r["id"])
            now = r.get("correctness")
            was_c = (b == "CORRECT")
            now_c = (now == "CORRECT")
            if now_c and not was_c:
                gained.append((r["id"], r["category"], b))
            elif was_c and not now_c:
                lost.append((r["id"], r["category"], now))
        print(f"\nGAINED (now CORRECT, was not): {len(gained)}")
        for qid, cat, b in gained:
            print(f"  + {qid} ({cat}) was {b}")
        print(f"\nLOST (was CORRECT, now not): {len(lost)}")
        for qid, cat, now in lost:
            print(f"  - {qid} ({cat}) now {now}")

    print("\nSaved to", OUT_PATH)


if __name__ == "__main__":
    main()
