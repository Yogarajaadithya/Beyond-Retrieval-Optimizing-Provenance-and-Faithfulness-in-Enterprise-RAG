"""
_run_routing_eval.py — Phase 2 of the agentic-routing program.

Runs the FRESH 100-question v2 benchmark (test_questions_v2.json) across all 3
modes, FAIRLY (identical hardened prompt, only retrieval differs), and reports a
per-QUESTION-TYPE performance matrix — the empirical input for the routing agent.

Per (mode, question): correctness vs ground truth, abstention, G/Y/R, deterministic
retrieval Hit@5, latency, tokens/cost. Aggregated per the 9 query types.
Saves to data/test_set/_routing_eval_v2_results.json (crash-resume).
NO routing priors — the numbers decide.
"""

import argparse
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
TEST = Path("data/test_set/test_questions_v2.json")
# Default OUT unchanged (preserves old behaviour if run bare). Pass --out to
# target a new file — REQUIRED when re-running on a different model, since this
# OUT path holds the original gpt-5.4 headline numbers and the script's resume
# logic would otherwise silently skip everything already present in it.
OUT  = Path("data/test_set/_routing_eval_v2_results.json")
REQ_TIMEOUT = 90.0
PRICE_P, PRICE_C = 0.005/1000, 0.015/1000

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
- "CORRECT"   : conveys the same key fact(s) as the ground-truth answer (wording may differ).
- "PARTIAL"   : partially right — captures some of the ground truth but misses a key element, or adds a minor inaccuracy.
- "INCORRECT" : wrong, contradicts the ground truth, or fails to answer (including refusing when the answer was available).
reason: one short sentence. Judge ONLY on factual agreement with the ground truth."""


def detect_abstain(answer):
    if not answer or not answer.strip(): return True
    norm = re.sub(r"\s+", " ", re.sub(r"[*#`_]+", "", answer).lower()).strip()
    if any(c in norm for c in ("i don't have enough information in the provided sources",
                               "i do not have enough information in the provided sources")): return True
    if norm[:200].startswith(("i don't have enough information","i do not have enough information","i cannot answer",
                              "the provided sources do not","the sources do not","no information is available")): return True
    return "[source" not in answer.lower()


def correctness_judge(llm, dep, q, exp, ans):
    try:
        r = llm.chat.completions.create(model=dep, temperature=0.0, max_completion_tokens=300,
            messages=[{"role":"system","content":JUDGE_SYSTEM},
                      {"role":"user","content":f"QUESTION:\n{q}\n\nGROUND-TRUTH ANSWER:\n{exp}\n\nSYSTEM ANSWER:\n{ans}\n\nGrade the system answer. Return only the JSON object."}])
        m = re.search(r"\{.*\}", r.choices[0].message.content.strip(), re.DOTALL)
        g = (json.loads(m.group(0)).get("grade") or "INCORRECT").upper().strip() if m else "INCORRECT"
        return g if g in ("CORRECT","PARTIAL","INCORRECT") else "INCORRECT"
    except Exception as e:
        return "INCORRECT"


def _gen(llm, dep, q, ctx):
    r = llm.chat.completions.create(model=dep, temperature=0.0,
        messages=[{"role":"system","content":SHARED_PROMPT},{"role":"user","content":f"Question: {q}\n\nSources:\n{ctx}"}])
    a = r.choices[0].message.content.strip() if r.choices else ""
    u = r.usage
    return a, (u.prompt_tokens or 0 if u else 0), (u.completion_tokens or 0 if u else 0)


# deterministic retrieval hit@5
def _norm_doc(s): return re.sub(r"\s+"," ", re.sub(r"[^a-z0-9 ]+"," ",(s or "").lower())).strip()
def _doc_match(gt, got):
    a,b=_norm_doc(gt),_norm_doc(got)
    if not a or not b: return False
    s,l=(a,b) if len(a)<=len(b) else (b,a)
    return s[:8] in l or l[:8] in s
def _hit(pages, q):
    src=q.get("source",{})
    gp=src.get("page_number"); gd=src.get("doc_name")
    if q["category"]=="unanswerable" or gd in (None,"NONE") or gp in (None,0): return None
    for i,(doc,page) in enumerate(pages,1):
        if page is not None and abs((page or -999)-gp)<=1 and _doc_match(gd,doc): return i
    return 0


def ctx_normal(s): return "\n---\n".join(f"[Source {i}]\nDocument: {x.doc_name}\nPage: {x.page_number} | Section: {x.section}\nText: {x.text}\n" for i,x in enumerate(s,1))
def ctx_graph(s):  return "\n---\n".join(f"[Source {i}]\nDocument: {x.doc_name}\nPage: {x.page_number} | Section: {x.section}\nText: {x.text_span}\n" for i,x in enumerate(s,1))
def ctx_pi(s):     return "\n---\n".join(f"[Source {i}]\nDocument: {x.doc_name}\nSection: {x.section}\nPages: {x.start_page}-{x.end_page}\nText: {x.text}\n" for i,x in enumerate(s,1))


def main():
    global OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="override output path (required for a non-gpt-5.4 re-run)")
    args = ap.parse_args()
    if args.out:
        OUT = Path(args.out)

    questions = json.loads(TEST.read_text(encoding="utf-8"))["questions"]
    print(f"Loaded {len(questions)} v2 questions")
    llm = AzureOpenAI(api_key=os.getenv("AZURE_OPENAI_API_KEY"), api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                      azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"), timeout=REQ_TIMEOUT, max_retries=6)
    dep = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME","gpt-5.4")
    print(f"deployment={dep}  test={TEST.name}  out={OUT}")
    print("Init pipelines..."); npipe=NormalRAGPipeline(); gpipe=GraphRAGPipeline(top_k=5); ppipe=PageIndexPipeline(); print("Ready.")

    results = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else []
    done = {(r["paradigm"], r["id"]) for r in results}
    def save(): OUT.write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding="utf-8")

    def run(par, q):
        if par=="Normal":
            r=npipe.retrieve(q,top_k=5); ans,pt,ct=_gen(llm,dep,q,ctx_normal(r.sources))
            vs=[{"source_num":i,"text":x.text,"doc_name":x.doc_name,"page_number":x.page_number} for i,x in enumerate(r.sources,1)]
            pages=[(x.doc_name,x.page_number) for x in r.sources]
        elif par=="Graph":
            r=gpipe.retriever.retrieve(q); ans,pt,ct=_gen(llm,dep,q,ctx_graph(r.sources))
            vs=[{"source_num":i,"text":x.text_span,"doc_name":x.doc_name,"page_number":x.page_number} for i,x in enumerate(r.sources,1)]
            pages=[(x.doc_name,x.page_number) for x in r.sources]
        else:
            r=ppipe.retrieve(q,top_k=5); ans,pt,ct=_gen(llm,dep,q,ctx_pi(r.sources))
            vs=[{"source_num":i,"text":x.text,"doc_name":x.doc_name,"page_number":x.start_page} for i,x in enumerate(r.sources,1)]
            pages=[(x.doc_name,x.start_page) for x in r.sources]
        return ans,pt,ct,vs,pages

    total=len(questions)*3; idx=0
    try:
        for q in questions:
            qid,cat=q["id"],q["category"]; is_un=(cat=="unanswerable")
            for par in ["Normal","Graph","PageIndex"]:
                idx+=1
                if (par,qid) in done: print(f"[{idx}/{total}] skip {par}/{qid}"); continue
                print(f"[{idx}/{total}] {par}/{qid} ({cat})", end=" ", flush=True)
                t0=time.time(); row={"paradigm":par,"id":qid,"category":cat,"difficulty":q["difficulty"]}
                try:
                    ans,pt,ct,vs,pages=run(par,q["question"]); dt=time.time()-t0; abst=detect_abstain(ans)
                    if is_un: grade="CORRECT" if abst else "INCORRECT"
                    elif abst: grade="INCORRECT"
                    else: grade=correctness_judge(llm,dep,q["question"],q["expected_answer"],ans)
                    gyr = validate_citations(ans,vs) if (vs and not abst) else []
                    row.update({"correctness":grade,"abstained":abst,"citation_grades":gyr,"hit_rank":_hit(pages,q),
                                "latency_s":round(dt,1),"prompt_tokens":pt,"completion_tokens":ct,"error":None})
                    print(f"-> {grade} ab={abst} {dt:.0f}s")
                except Exception as e:
                    row.update({"correctness":"INCORRECT","error":f"{type(e).__name__}: {str(e)[:140]}"})
                    print(f"-> ERROR {type(e).__name__}")
                results.append(row); save()
    finally:
        save()
        try: gpipe.close()
        except Exception: pass
        report(results)


def report(results):
    print("\n"+"="*70+"\nROUTING EVAL v2 — per-type performance (100 fresh questions)\n"+"="*70)
    for par in ["Normal","Graph","PageIndex"]:
        rows=[r for r in results if r["paradigm"]==par]
        if not rows: continue
        c=Counter(r.get("correctness") for r in rows); ab=sum(1 for r in rows if r.get("abstained"))
        g=Counter()
        for r in rows:
            for x in (r.get("citation_grades") or []):
                gr=(x.get("grade") or x.get("label") or "").upper()
                if gr: g[gr]+=1
        tot=sum(g.values()); lat=[r.get("latency_s") or 0 for r in rows]
        print(f"\n{par}: CORRECT {c.get('CORRECT',0)} | PARTIAL {c.get('PARTIAL',0)} | INCORRECT {c.get('INCORRECT',0)} | abstain {ab} | "
              f"GREEN {100*g.get('GREEN',0)//max(1,tot)}% RED {100*g.get('RED',0)//max(1,tot)}% | avg {sum(lat)/len(lat):.1f}s")
        bt=defaultdict(lambda:[0,0])
        for r in rows:
            bt[r["category"]][1]+=1
            if r.get("correctness")=="CORRECT": bt[r["category"]][0]+=1
        print("  by type:", {k:f"{v[0]}/{v[1]}" for k,v in bt.items()})
    print("\nSaved", OUT)


if __name__ == "__main__":
    main()
