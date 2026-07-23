"""Stage 1+2 of human-annotation pipeline (Professor Rec 2): independent,
full-corpus citation verification, done by GPT -- not by Claude reasoning in
chat, and not by trusting whatever the original RAG pipeline retrieved.

For every claim extracted from the 300 fresh answers (Stage 0), this:
  1. Retrieves candidate evidence for the claim TEXT ITSELF via the existing
     Normal RAG pipeline (dense+BM25+RRF+reranker, top_k=8) -- a full-corpus,
     all-12-document search, completely independent of which mode/pipeline
     produced the original answer and of what it originally cited.
  2. Asks GPT-5.4 for a GREEN/YELLOW/RED verdict (same taxonomy the system's
     own judge uses) against those candidates, 3 times independently
     (self-consistency), and takes the majority verdict.

Output feeds Stage 3 (build_review_queues.py) which builds the BLIND human
review queue -- the human never sees the original system grade, only the
claim and the independently-located best excerpt.
"""
import argparse
import json
import os
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv
from openai import AzureOpenAI

from src.evaluation.experiment_manager import CORPUS_CFG
from src.normal_rag.pipeline import NormalRAGPipeline

load_dotenv()

# Defaults = corpus 1 (unchanged). main() overrides for --corpus corpus2.
KEY_IN = Path("data/test_set/_human_annotation_answer_key.json")
OUT = Path("data/test_set/_citation_verification_results.json")
BM25_CHUNKS = None  # None -> NormalRAGPipeline default (corpus 1)

TOP_K = 8
ENSEMBLE_RUNS = 3

VERIFIER_SYSTEM = """You are independently fact-checking a single claim against candidate evidence passages retrieved from a document corpus. You do NOT know what any other system concluded about this claim -- judge it fresh.

Output a JSON object: {"verdict": "GREEN"|"YELLOW"|"RED", "best_candidate_num": <int or null>, "reason": "<one sentence>"}

verdict:
- GREEN  : at least one candidate passage directly and fully supports the claim.
- YELLOW : a candidate passage is related and partially supports the claim, but with a scope change, missing qualifier, or minor inaccuracy versus the claim.
- RED    : none of the candidates support the claim, or the claim contradicts every candidate.

best_candidate_num: the number (1-indexed) of the single candidate passage that most supports your verdict. null if verdict is RED and no candidate is even partially relevant.
reason: one short sentence citing what the chosen candidate actually says.
"""


def flatten_claims(answer_key):
    claims = []
    for ha_id, rec in answer_key.items():
        for ci, c in enumerate(rec.get("llm_citation_grades") or []):
            claims.append({
                "claim_id": f"{ha_id}-C{ci+1}",
                "ha_id": ha_id,
                "question_id": rec["question_id"],
                "mode": rec["mode"],
                "claim_text": c.get("claim", ""),
                "_original_source_num": c.get("source_num"),
                "_original_grade": c.get("grade"),
                "_original_reason": c.get("reason"),
            })
    return claims


def retrieve_candidates(pipe, claim_text, top_k=TOP_K):
    res = pipe.retrieve(claim_text, top_k=top_k)
    return [{"num": i, "doc_name": s.doc_name, "page_number": s.page_number,
              "section": s.section, "text": s.text}
            for i, s in enumerate(res.sources, 1)]


def format_candidates(candidates):
    return "\n\n".join(
        f"[Candidate {c['num']}]\nDocument: {c['doc_name']}\nPage: {c['page_number']} | Section: {c['section']}\nText: {c['text']}"
        for c in candidates
    )


def verify_once(llm, dep, claim_text, candidates):
    user_msg = f"CLAIM TO VERIFY:\n{claim_text}\n\nCANDIDATE PASSAGES:\n{format_candidates(candidates)}\n\nReturn only the JSON object."
    try:
        r = llm.chat.completions.create(
            model=dep,
            messages=[{"role": "system", "content": VERIFIER_SYSTEM},
                      {"role": "user", "content": user_msg}],
            temperature=0.3, max_completion_tokens=300)
        raw = r.choices[0].message.content.strip()
        start, end = raw.find("{"), raw.rfind("}")
        obj = json.loads(raw[start:end + 1]) if start >= 0 and end > start else {}
        v = (obj.get("verdict") or "RED").upper().strip()
        v = v if v in ("GREEN", "YELLOW", "RED") else "RED"
        bcn = obj.get("best_candidate_num")
        bcn = int(bcn) if isinstance(bcn, (int, float)) else None
        return {"verdict": v, "best_candidate_num": bcn, "reason": obj.get("reason", "")}
    except Exception as e:
        return {"verdict": "RED", "best_candidate_num": None, "reason": f"[verifier error] {e}"}


def majority(verdicts):
    counts = Counter(v["verdict"] for v in verdicts)
    top_verdict, top_n = counts.most_common(1)[0]
    disagreement = top_n < len(verdicts)
    agreeing = [v for v in verdicts if v["verdict"] == top_verdict]
    bcn_counts = Counter(v["best_candidate_num"] for v in agreeing if v["best_candidate_num"] is not None)
    chosen_num = bcn_counts.most_common(1)[0][0] if bcn_counts else None
    chosen_reason = next((v["reason"] for v in agreeing if v["best_candidate_num"] == chosen_num), agreeing[0]["reason"])
    return top_verdict, disagreement, chosen_num, chosen_reason


def main():
    global KEY_IN, OUT, BM25_CHUNKS
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", choices=["corpus1", "corpus2"], default="corpus1")
    args = ap.parse_args()
    if args.corpus == "corpus2":
        cfg = CORPUS_CFG["corpus2"]
        os.environ["QDRANT_COLLECTION"] = cfg["collection"]  # independent retrieval over corpus-2 store
        KEY_IN = Path("data/test_set/_human_annotation_answer_key_corpus2.json")
        OUT = Path("data/test_set/_citation_verification_results_corpus2.json")
        BM25_CHUNKS = cfg["bm25"]
    print(f"corpus={args.corpus}  key={KEY_IN.name}  out={OUT.name}")

    answer_key = json.loads(KEY_IN.read_text(encoding="utf-8"))
    claims = flatten_claims(answer_key)
    print(f"Flattened {len(claims)} claims from {len(answer_key)} answers")

    llm = AzureOpenAI(api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                       api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                       azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
                       timeout=90.0, max_retries=6)
    dep = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

    pipe = NormalRAGPipeline(use_dense=True, use_bm25=True, use_fusion=True,
                              use_reranker=True, candidate_k=20, final_top_k=TOP_K, rrf_k=60,
                              bm25_chunks_path=BM25_CHUNKS)

    results = []
    disagree_count = 0
    for i, claim in enumerate(claims, 1):
        try:
            candidates = retrieve_candidates(pipe, claim["claim_text"])
            verdicts = [verify_once(llm, dep, claim["claim_text"], candidates) for _ in range(ENSEMBLE_RUNS)]
            top_verdict, disagreement, chosen_num, chosen_reason = majority(verdicts)
            chosen = next((c for c in candidates if c["num"] == chosen_num), None) if chosen_num else None
            if disagreement:
                disagree_count += 1
            results.append({
                **claim,
                "candidates": candidates,
                "ensemble_verdicts": verdicts,
                "majority_verdict": top_verdict,
                "disagreement": disagreement,
                "chosen_excerpt": chosen,
                "chosen_reason": chosen_reason,
            })
            flag = " [DISAGREEMENT]" if disagreement else ""
            print(f"  [{i}/{len(claims)}] {claim['claim_id']} -> {top_verdict}{flag}")
        except Exception as e:
            print(f"  [{i}/{len(claims)}] {claim['claim_id']} -> ERROR {type(e).__name__}: {str(e)[:120]}")
            results.append({**claim, "error": str(e)})

        if i % 25 == 0:
            OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {len(results)} verification records to {OUT}")
    print(f"Ensemble disagreements: {disagree_count}/{len(results)} ({disagree_count/len(results)*100:.1f}%)")


if __name__ == "__main__":
    main()
