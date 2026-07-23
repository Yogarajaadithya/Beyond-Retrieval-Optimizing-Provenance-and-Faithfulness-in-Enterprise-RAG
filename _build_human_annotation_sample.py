"""Build a fresh, full-source-text sample for human annotation (Professor Rec 2).

Existing ablation/eval logs store the system's own grades but not the retrieved
source text per citation, so a human can't independently judge citation
faithfulness from them. This script re-runs a stratified sample of questions
through all 3 production pipelines (Normal full pipeline, Graph full stack,
PageIndex full depth) to capture question + answer + full cited source text +
the system's own grades (kept in a SEPARATE answer-key file, hidden from the
annotation queue, so grading stays blind).

Full coverage: all 100 v1 questions x 3 modes = 300 answers, same hardened
prompt + grading logic as experiment_manager.py, so results are directly
comparable to the existing ablation numbers.

Outputs:
  data/test_set/_human_annotation_queue.json       -- blind: id, question, sources, answer
  data/test_set/_human_annotation_answer_key.json  -- hidden: id -> system's own grades
"""
import argparse
import concurrent.futures
import json
import os
import random
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv
from openai import AzureOpenAI

from src.evaluation.experiment_manager import (
    SHARED_PROMPT, ExperimentRunner, correctness_judge, detect_abstain, generate,
    CORPUS_CFG, _inject_corpus,
)
from src.validation.citation_validator import validate_citations

load_dotenv()

# Defaults = corpus 1 (unchanged). main() overrides for --corpus corpus2.
TEST = Path("data/test_set/test_questions.json")
QUEUE_OUT = Path("data/test_set/_human_annotation_queue.json")
KEY_OUT = Path("data/test_set/_human_annotation_answer_key.json")

SAMPLE_FRACTION = 1.0  # full coverage -- all 100 questions, not a sample
SEED = 42

MODE_CONFIGS = {
    "A": {"mode": "normal", "normal_rag": {"use_dense": True, "use_bm25": True,
                                            "use_fusion": True, "use_reranker": True}},
    "B": {"mode": "graph", "graph_rag": {}},
    "C": {"mode": "pageindex", "pageindex": {"max_depth": None}},
}


def stratified_sample(questions, fraction, seed):
    by_cat = {}
    for q in questions:
        by_cat.setdefault(q["category"], []).append(q)
    rng = random.Random(seed)
    sample = []
    for cat, qs in by_cat.items():
        k = max(1, round(len(qs) * fraction))
        sample.extend(rng.sample(qs, k))
    rng.shuffle(sample)
    return sample


def main():
    global TEST, QUEUE_OUT, KEY_OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", choices=["corpus1", "corpus2"], default="corpus1")
    args = ap.parse_args()
    corpus = args.corpus
    if corpus == "corpus2":
        cfg = CORPUS_CFG["corpus2"]
        os.environ["QDRANT_COLLECTION"] = cfg["collection"]
        os.environ["NEO4J_DATABASE"] = cfg["database"]
        TEST = Path("data/test_set/test_questions_corpus2_v2.json")
        QUEUE_OUT = Path("data/test_set/_human_annotation_queue_corpus2.json")
        KEY_OUT = Path("data/test_set/_human_annotation_answer_key_corpus2.json")
    # inject per-corpus store/pipeline params into each mode config
    for config in MODE_CONFIGS.values():
        _inject_corpus(config, corpus)
    print(f"corpus={corpus}  test={TEST.name}  out={QUEUE_OUT.name}")

    questions = json.loads(TEST.read_text(encoding="utf-8"))["questions"]
    sample = stratified_sample(questions, SAMPLE_FRACTION, SEED)
    cat_counts = Counter(q["category"] for q in sample)
    breakdown = ", ".join(f"{c}={n}" for c, n in sorted(cat_counts.items()))
    print(f"Sampled {len(sample)} of {len(questions)} questions ({breakdown})")

    llm = AzureOpenAI(api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                       api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                       azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
                       timeout=90.0, max_retries=6)
    dep = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

    # ---- resume: load whatever a prior (interrupted) run already produced ----
    queue = json.loads(QUEUE_OUT.read_text(encoding="utf-8")) if QUEUE_OUT.exists() else []
    answer_key = json.loads(KEY_OUT.read_text(encoding="utf-8")) if KEY_OUT.exists() else {}
    done = {(rec["mode_label"], rec["question_id"]) for rec in answer_key.values()}
    if done:
        print(f"Resuming: {len(done)}/{len(sample)*len(MODE_CONFIGS)} items already done — skipping them.")

    def save():
        QUEUE_OUT.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")
        KEY_OUT.write_text(json.dumps(answer_key, indent=2, ensure_ascii=False), encoding="utf-8")

    def process_item(runner, q, is_unans):
        ctx, vs, _pages = runner.retrieve(q["question"])
        ans, _pt, _ct = generate(llm, dep, q["question"], ctx)
        abst = detect_abstain(ans)
        if is_unans:
            grade, reason = ("CORRECT" if abst else "INCORRECT"), "unanswerable: graded on correct abstention"
        elif abst:
            grade, reason = "INCORRECT", "abstained on an answerable question"
        else:
            grade, reason = correctness_judge(llm, dep, q["question"], q["expected_answer"], ans)
        gyr = validate_citations(ans, vs) if (vs and not abst) else []
        return ans, vs, grade, reason, gyr, abst

    ITEM_TIMEOUT = 200  # per-item wall-clock cap; a stuck Azure call is skipped, not fatal
    mode_labels = list(MODE_CONFIGS)

    for label, config in MODE_CONFIGS.items():
        mode_index = mode_labels.index(label)
        print(f"\n=== mode {label} ({config['mode']}) — {len(sample)} questions ===")
        runner = ExperimentRunner(config)
        try:
            for i, q in enumerate(sample, 1):
                if (label, q["id"]) in done:
                    continue
                ha_id = f"HA-{mode_index * len(sample) + i:03d}"  # deterministic -> stable across resumes
                cat = q["category"]
                is_unans = (cat == "unanswerable")
                # fresh single-worker executor per item so a hung thread is abandoned, not blocking
                ex = concurrent.futures.ThreadPoolExecutor(max_workers=1)
                try:
                    fut = ex.submit(process_item, runner, q, is_unans)
                    ans, vs, grade, reason, gyr, abst = fut.result(timeout=ITEM_TIMEOUT)
                except concurrent.futures.TimeoutError:
                    ex.shutdown(wait=False)  # abandon the stuck thread, keep going
                    print(f"  [{i}/{len(sample)}] {ha_id} ({q['id']}) -> TIMEOUT after {ITEM_TIMEOUT}s — skipped")
                    continue
                except Exception as e:
                    ex.shutdown(wait=False)
                    print(f"  [{i}/{len(sample)}] {q['id']} -> ERROR {type(e).__name__}: {str(e)[:120]}")
                    continue
                ex.shutdown(wait=False)
                queue.append({"id": ha_id, "question_id": q["id"], "category": cat,
                              "question": q["question"], "answer": ans, "sources": vs})
                answer_key[ha_id] = {
                    "question_id": q["id"], "category": cat, "mode_label": label, "mode": config["mode"],
                    "llm_correctness": grade, "llm_correctness_reason": reason,
                    "llm_citation_grades": gyr, "abstained": abst,
                    "expected_answer": q["expected_answer"],
                }
                done.add((label, q["id"]))
                save()  # incremental — safe to Ctrl+C / kill and re-run; resumes here
                print(f"  [{i}/{len(sample)}] {ha_id} ({q['id']}, {cat}) -> {grade} abstain={abst}")
        finally:
            runner.close()

    save()
    print(f"\nWrote {len(queue)} items to {QUEUE_OUT} (blinding shuffle happens in Stage 3)")
    print(f"Wrote answer key (hidden during annotation) to {KEY_OUT}")


if __name__ == "__main__":
    main()
