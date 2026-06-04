"""
_run_eval_50.py — FAIR cross-paradigm eval on a stratified 50-question sample.

Differs from _run_full_eval_100.py in one important way: ALL THREE modes use the
IDENTICAL (C1-hardened) generation prompt, with only RETRIEVAL differing. The
prior 100-Q run let Graph use its own pipeline prompt while Normal/PageIndex used
a different shared prompt — a confound. Here every mode: retrieve with its own
pipeline -> generate with the same SHARED_PROMPT -> grade identically. This is
the methodologically clean paradigm comparison (only the retrieval method varies).

Stratified 50 = first 15 factual + 15 relational + 10 multi_hop + 5 ambiguous +
5 unanswerable (deterministic, representative).

Grades each (mode, question): correctness vs ground truth (CORRECT/PARTIAL/
INCORRECT), abstention (hardened detector), G/Y/R citation faithfulness.
Saves to data/test_set/_eval_50_3modes.json (crash-resume).
"""

import json, os, re, time, traceback
from collections import Counter, defaultdict
from pathlib import Path
from dotenv import load_dotenv
from openai import AzureOpenAI

from src.normal_rag.pipeline import NormalRAGPipeline
from src.graph_rag.pipeline import GraphRAGPipeline
from src.pageindex_rag.pipeline import PageIndexPipeline
from src.validation.citation_validator import validate_citations

load_dotenv()

TEST = Path("data/test_set/test_questions.json")
OUT = Path("data/test_set/_eval_50_3modes.json")
REQ_TIMEOUT = 90.0

# IDENTICAL hardened generation prompt for ALL three modes (ports the Phase C C1
# abstention discipline into the shared prompt so the comparison is fair).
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

STRATA = {"factual": 15, "relational": 15, "multi_hop": 10, "ambiguous": 5, "unanswerable": 5}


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


def _gen(llm, dep, q, ctx):
    r = llm.chat.completions.create(
        model=dep,
        messages=[{"role": "system", "content": SHARED_PROMPT},
                  {"role": "user", "content": f"Question: {q}\n\nSources:\n{ctx}"}],
        temperature=0.0)
    return r.choices[0].message.content.strip() if r.choices else ""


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


def ctx_normal(sources):
    return "\n---\n".join(
        f"[Source {i}]\nDocument: {s.doc_name}\nPage: {s.page_number} | Section: {s.section}\nText: {s.text}\n"
        for i, s in enumerate(sources, 1))


def ctx_graph(sources):  # sources = list[GraphSource]
    return "\n---\n".join(
        f"[Source {i}]\nDocument: {s.doc_name}\nPage: {s.page_number} | Section: {s.section}\nText: {s.text_span}\n"
        for i, s in enumerate(sources, 1))


def ctx_pageindex(sources):
    return "\n---\n".join(
        f"[Source {i}]\nDocument: {s.doc_name}\nSection: {s.section}\nPages: {s.start_page}-{s.end_page}\nText: {s.text}\n"
        for i, s in enumerate(sources, 1))


def main():
    allq = json.loads(TEST.read_text(encoding="utf-8"))["questions"]
    bycat = defaultdict(list)
    for q in allq:
        bycat[q["category"]].append(q)
    questions = []
    for cat, n in STRATA.items():
        questions.extend(bycat[cat][:n])
    print(f"Stratified sample: {len(questions)} questions ({dict(Counter(q['category'] for q in questions))})")

    llm = AzureOpenAI(api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                      api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                      azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
                      timeout=REQ_TIMEOUT, max_retries=2)
    dep = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

    print("Init pipelines...")
    npipe = NormalRAGPipeline()
    gpipe = GraphRAGPipeline(top_k=5)
    ppipe = PageIndexPipeline()
    print("Ready.")

    if OUT.exists():
        results = json.loads(OUT.read_text(encoding="utf-8"))
        done = {(r["paradigm"], r["id"]) for r in results}
    else:
        results, done = [], set()

    def save():
        OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    def retrieve_and_gen(par, q):
        if par == "Normal":
            r = npipe.retrieve(q, top_k=5)
            ans = _gen(llm, dep, q, ctx_normal(r.sources))
            vs = [{"source_num": i, "text": s.text, "doc_name": s.doc_name, "page_number": s.page_number}
                  for i, s in enumerate(r.sources, 1)]
            return ans, vs
        if par == "Graph":
            ret = gpipe.retriever.retrieve(q)      # Phase A/C retrieval
            ans = _gen(llm, dep, q, ctx_graph(ret.sources))   # SHARED prompt (fair)
            vs = [{"source_num": i, "text": s.text_span, "doc_name": s.doc_name, "page_number": s.page_number}
                  for i, s in enumerate(ret.sources, 1)]
            return ans, vs
        r = ppipe.retrieve(q, top_k=5)
        ans = _gen(llm, dep, q, ctx_pageindex(r.sources))
        vs = [{"source_num": i, "text": s.text, "doc_name": s.doc_name, "page_number": s.start_page}
              for i, s in enumerate(r.sources, 1)]
        return ans, vs

    paradigms = ["Normal", "Graph", "PageIndex"]
    total = len(questions) * 3
    idx = 0
    try:
        for q in questions:
            qid, cat = q["id"], q["category"]
            text, expected = q["question"], q["expected_answer"]
            is_unans = (cat == "unanswerable")
            for par in paradigms:
                idx += 1
                if (par, qid) in done:
                    print(f"[{idx}/{total}] skip {par}/{qid}"); continue
                print(f"[{idx}/{total}] {par}/{qid} ({cat})", end=" ", flush=True)
                t0 = time.time()
                row = {"paradigm": par, "id": qid, "category": cat, "difficulty": q["difficulty"],
                       "question": text, "expected_answer": expected}
                try:
                    ans, vs = retrieve_and_gen(par, text)
                    dt = time.time() - t0
                    abst = detect_abstain(ans)
                    if is_unans:
                        grade = "CORRECT" if abst else "INCORRECT"
                        reason = "correctly abstained" if abst else "confabulated"
                    elif abst:
                        grade, reason = "INCORRECT", "abstained when answer available"
                    else:
                        grade, reason = correctness_judge(llm, dep, text, expected, ans)
                    gyr = [] if abst else validate_citations(ans, vs)
                    row.update({"answer": ans, "abstained": abst, "correctness": grade,
                                "correctness_reason": reason, "citation_grades": gyr,
                                "latency_s": round(dt, 1),
                                "source_docs": dict(Counter(s.get("doc_name", "?")[:28] for s in vs)),
                                "error": None})
                    print(f"-> {grade} abstain={abst} {dt:.0f}s")
                except Exception as e:
                    row.update({"error": f"{type(e).__name__}: {str(e)[:160]}",
                                "traceback": traceback.format_exc()[:800],
                                "correctness": "INCORRECT", "abstained": None})
                    print(f"-> ERROR {row['error']}")
                results.append(row); save()
    finally:
        save()
        try: gpipe.close()
        except Exception: pass
        report(results)


def report(results):
    print("\n" + "=" * 64)
    print("FAIR 50-QUESTION CROSS-PARADIGM EVAL (identical hardened prompt)")
    print("=" * 64)
    for par in ["Normal", "Graph", "PageIndex"]:
        rows = [r for r in results if r["paradigm"] == par]
        if not rows: continue
        c = Counter(r.get("correctness") for r in rows)
        ab = sum(1 for r in rows if r.get("abstained"))
        g = Counter()
        for r in rows:
            for x in (r.get("citation_grades") or []):
                gr = (x.get("grade") or x.get("label") or "").upper()
                if gr: g[gr] += 1
        tot = sum(g.values())
        lat = [r.get("latency_s") or 0 for r in rows]
        print(f"\n{par}: CORRECT {c.get('CORRECT',0)} | PARTIAL {c.get('PARTIAL',0)} | INCORRECT {c.get('INCORRECT',0)} | abstain {ab}")
        print(f"  GYR%: {{ {', '.join(f'{k} {100*v/tot:.0f}%' for k,v in g.items())} }} ({tot} claims) | avg {sum(lat)/len(lat):.1f}s max {max(lat):.0f}s")
        bycat = defaultdict(lambda: [0, 0])
        for r in rows:
            bycat[r["category"]][1] += 1
            if r.get("correctness") == "CORRECT": bycat[r["category"]][0] += 1
        print("  by cat:", {k: f"{v[0]}/{v[1]}" for k, v in bycat.items()})
    print("\nSaved to", OUT)


if __name__ == "__main__":
    main()
