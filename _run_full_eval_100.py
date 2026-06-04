"""
_run_full_eval_100.py — full evaluation of the 100-question verified test set
across all 3 RAG paradigms, with CORRECTNESS grading against ground truth.

For each (paradigm, question):
  1. retrieve + generate
  2. detect abstention
  3. CORRECTNESS judge:
       - answerable Q : LLM compares system answer to expected_answer -> CORRECT / PARTIAL / INCORRECT
       - unanswerable Q: rule-based — abstained -> CORRECT (honest refusal); answered -> INCORRECT (confabulation)
  4. G/Y/R citation faithfulness (validate_citations)
Incrementally saves to data/test_set/_full_100_results.json (crash-resume).

This is the run behind the final report: how many of 100 each mode got right,
and which mode wins which question category.
"""

import json, os, time, traceback
from collections import Counter
from pathlib import Path
from dotenv import load_dotenv
from openai import AzureOpenAI

from src.normal_rag.pipeline import NormalRAGPipeline
from src.graph_rag.pipeline import GraphRAGPipeline
from src.pageindex_rag.pipeline import PageIndexPipeline
from src.validation.citation_validator import validate_citations

load_dotenv()

TEST_PATH = Path("data/test_set/test_questions.json")
OUT_PATH  = Path("data/test_set/_full_100_results.json")

SYSTEM_PROMPT = """You are a helpful assistant answering questions about the University of Michigan Faculty Handbook and related institutional policy documents.

You will be given a question and a list of relevant source excerpts retrieved from the documents.
Each source is labelled [Source 1], [Source 2], etc. and includes the document name, page number, and section.

Instructions:
- Answer the question clearly and accurately using ONLY the provided sources.
- Cite sources inline using [Source N] notation after every claim.
- If the answer spans multiple sources, cite each one where relevant.
- If the sources do not contain enough information to answer, say "I don't have enough information in the provided sources to answer this question."
- Be concise but complete.
"""

JUDGE_SYSTEM = """You are grading a RAG system's answer against the known-correct (ground-truth) answer for a University of Michigan policy question.

Output a JSON object: {"grade": "...", "reason": "..."}
grade is exactly one of:
- "CORRECT"   : the system's answer conveys the same key fact(s) as the ground-truth answer (wording may differ).
- "PARTIAL"   : the system's answer is partially right — captures some of the ground truth but misses a key element, or adds a minor inaccuracy.
- "INCORRECT" : the system's answer is wrong, contradicts the ground truth, or fails to actually answer (including refusing when the answer was available).
reason: one short sentence.
Judge ONLY on factual agreement with the ground truth, not on style or citations."""


def detect_abstain(answer: str) -> bool:
    if not answer or not answer.strip():
        return True
    head = answer.strip()[:200].lower()
    refusal = (
        "i don't have enough information", "i do not have enough information",
        "i cannot answer", "the provided sources do not contain",
        "the supplied sources do not", "i don't have additional information",
        "no information is available", "the provided sources do not provide",
        "the provided sources do not include", "the sources provided do not contain",
        "the provided sources do not state", "the sources do not state",
    )
    if head.startswith(refusal):
        return True
    if "[source" not in answer.lower():
        return True
    return False


def _build_ctx_normal(sources):
    return "\n---\n".join(
        f"[Source {i}]\nDocument: {s.doc_name}\nPage: {s.page_number} | Section: {s.section}\nText: {s.text}\n"
        for i, s in enumerate(sources, 1))


def _build_ctx_pageindex(sources):
    return "\n---\n".join(
        f"[Source {i}]\nDocument: {s.doc_name}\nSection: {s.section}\nPages: {s.start_page}-{s.end_page}\nText: {s.text}\n"
        for i, s in enumerate(sources, 1))


def _gen(llm, dep, q, ctx):
    r = llm.chat.completions.create(
        model=dep,
        messages=[{"role": "system", "content": SYSTEM_PROMPT},
                  {"role": "user", "content": f"Question: {q}\n\nSources:\n{ctx}"}],
        temperature=0.0)
    return r.choices[0].message.content.strip() if r.choices else ""


def correctness_judge(llm, dep, question, expected, answer):
    """Return (grade, reason). grade in CORRECT/PARTIAL/INCORRECT."""
    try:
        r = llm.chat.completions.create(
            model=dep,
            messages=[
                {"role": "system", "content": JUDGE_SYSTEM},
                {"role": "user", "content":
                    f"QUESTION:\n{question}\n\nGROUND-TRUTH ANSWER:\n{expected}\n\nSYSTEM ANSWER:\n{answer}\n\nGrade the system answer. Return only the JSON object."}],
            temperature=0.0, max_completion_tokens=300)
        raw = r.choices[0].message.content.strip()
        import re
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        obj = json.loads(m.group(0)) if m else {}
        g = (obj.get("grade") or "INCORRECT").upper().strip()
        if g not in ("CORRECT", "PARTIAL", "INCORRECT"):
            g = "INCORRECT"
        return g, obj.get("reason", "")
    except Exception as e:
        return "INCORRECT", f"[judge error] {e}"


def main():
    data = json.loads(TEST_PATH.read_text(encoding="utf-8"))
    questions = data["questions"]
    print(f"Loaded {len(questions)} questions")

    llm = AzureOpenAI(api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                      api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                      azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"))
    dep = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

    print("Initializing pipelines...")
    npipe = NormalRAGPipeline()
    gpipe = GraphRAGPipeline(top_k=5)
    ppipe = PageIndexPipeline()
    print("Ready.")

    if OUT_PATH.exists():
        results = json.loads(OUT_PATH.read_text(encoding="utf-8"))
        done = {(r["paradigm"], r["id"]) for r in results}
        print(f"Resuming — {len(results)} pairs done")
    else:
        results, done = [], set()

    def save():
        OUT_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    def retrieve_and_gen(par, q):
        """Return (answer, validator_sources)."""
        if par == "Normal":
            r = npipe.retrieve(q, top_k=5)
            ctx = _build_ctx_normal(r.sources)
            ans = _gen(llm, dep, q, ctx)
            vs = [{"source_num": i, "text": s.text, "doc_name": s.doc_name, "page_number": s.page_number}
                  for i, s in enumerate(r.sources, 1)]
            return ans, vs
        if par == "Graph":
            res = gpipe.query(q)
            vs = [{"source_num": s["source_num"], "text": s["text_span"],
                   "doc_name": s["doc_name"], "page_number": s["page_number"]} for s in res.sources]
            return res.answer, vs
        # PageIndex
        r = ppipe.retrieve(q, top_k=5)
        ctx = _build_ctx_pageindex(r.sources)
        ans = _gen(llm, dep, q, ctx)
        vs = [{"source_num": i, "text": s.text, "doc_name": s.doc_name, "page_number": s.start_page}
              for i, s in enumerate(r.sources, 1)]
        return ans, vs

    paradigms = ["Normal", "Graph", "PageIndex"]
    total = len(questions) * 3
    idx = 0
    try:
        for q in questions:
            qid, cat, arch = q["id"], q["category"], q["archetype"]
            text, expected = q["question"], q["expected_answer"]
            is_unans = (cat == "unanswerable")

            for par in paradigms:
                idx += 1
                if (par, qid) in done:
                    print(f"[{idx}/{total}] skip {par}/{qid}")
                    continue
                print(f"[{idx}/{total}] {par}/{qid} ({cat})", end=" ")
                t0 = time.time()
                row = {"paradigm": par, "id": qid, "category": cat, "archetype": arch,
                       "difficulty": q["difficulty"], "question": text, "expected_answer": expected}
                try:
                    ans, vs = retrieve_and_gen(par, text)
                    dt = time.time() - t0
                    abst = detect_abstain(ans)

                    # correctness
                    if is_unans:
                        grade = "CORRECT" if abst else "INCORRECT"
                        reason = "correctly abstained" if abst else "confabulated (should have abstained)"
                    else:
                        if abst:
                            grade, reason = "INCORRECT", "abstained when answer was available"
                        else:
                            grade, reason = correctness_judge(llm, dep, text, expected, ans)

                    # G/Y/R (only if answered)
                    gyr = [] if abst else validate_citations(ans, vs)

                    row.update({
                        "answer": ans, "abstained": abst,
                        "correctness": grade, "correctness_reason": reason,
                        "citation_grades": gyr,
                        "latency_s": round(dt, 1),
                        "source_docs": dict(Counter(s.get("doc_name", "?")[:30] for s in vs)),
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
        print(f"\nSaved {len(results)} rows to {OUT_PATH}")


if __name__ == "__main__":
    main()
