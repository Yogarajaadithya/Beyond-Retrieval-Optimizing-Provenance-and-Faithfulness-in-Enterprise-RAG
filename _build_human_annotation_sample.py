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
import json
import os
import random
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv
from openai import AzureOpenAI

from src.evaluation.experiment_manager import (
    SHARED_PROMPT, ExperimentRunner, correctness_judge, detect_abstain, generate,
)
from src.validation.citation_validator import validate_citations

load_dotenv()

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
    questions = json.loads(TEST.read_text(encoding="utf-8"))["questions"]
    sample = stratified_sample(questions, SAMPLE_FRACTION, SEED)
    cat_counts = Counter(q["category"] for q in sample)
    breakdown = ", ".join(f"{c}={n}" for c, n in sorted(cat_counts.items()))
    print(f"Sampled {len(sample)} of {len(questions)} questions ({breakdown})")

    llm = AzureOpenAI(api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                       api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                       azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
                       timeout=90.0, max_retries=2)
    dep = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

    queue, answer_key = [], {}
    item_no = 0

    for label, config in MODE_CONFIGS.items():
        print(f"\n=== mode {label} ({config['mode']}) — {len(sample)} questions ===")
        runner = ExperimentRunner(config)
        try:
            for i, q in enumerate(sample, 1):
                item_no += 1
                ha_id = f"HA-{item_no:03d}"
                cat = q["category"]
                is_unans = (cat == "unanswerable")
                try:
                    ctx, vs, _pages = runner.retrieve(q["question"])
                    ans, pt, ct = generate(llm, dep, q["question"], ctx)
                    abst = detect_abstain(ans)
                    if is_unans:
                        grade = "CORRECT" if abst else "INCORRECT"
                        reason = "unanswerable: graded on correct abstention"
                    elif abst:
                        grade, reason = "INCORRECT", "abstained on an answerable question"
                    else:
                        grade, reason = correctness_judge(llm, dep, q["question"], q["expected_answer"], ans)
                    gyr = validate_citations(ans, vs) if (vs and not abst) else []

                    queue.append({
                        "id": ha_id, "question_id": q["id"], "category": cat,
                        "question": q["question"], "answer": ans,
                        "sources": vs,
                    })
                    answer_key[ha_id] = {
                        "question_id": q["id"], "category": cat, "mode_label": label, "mode": config["mode"],
                        "llm_correctness": grade, "llm_correctness_reason": reason,
                        "llm_citation_grades": gyr, "abstained": abst,
                        "expected_answer": q["expected_answer"],
                    }
                    print(f"  [{i}/{len(sample)}] {ha_id} ({q['id']}, {cat}) -> {grade} abstain={abst}")
                except Exception as e:
                    print(f"  [{i}/{len(sample)}] {q['id']} -> ERROR {type(e).__name__}: {str(e)[:120]}")
        finally:
            runner.close()

    rng = random.Random(SEED + 1)
    rng.shuffle(queue)  # blind ordering -- don't group by mode, avoid anchoring

    QUEUE_OUT.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")
    KEY_OUT.write_text(json.dumps(answer_key, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {len(queue)} blind items to {QUEUE_OUT}")
    print(f"Wrote answer key (hidden during annotation) to {KEY_OUT}")


if __name__ == "__main__":
    main()
