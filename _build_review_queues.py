"""Stage 3 of the human-annotation pipeline (Professor Rec 2): build the two
BLIND review queues a human annotator will actually see.

Correctness queue: question + ground-truth expected answer + system's
generated answer. The system's own correctness grade is never included.

Citation queue: a claim + the independently-located best-supporting excerpt
(from _verify_citations_independently.py). Neither the system's own G/Y/R
grade nor what it originally cited is included.

Both queues are pre-shuffled so grading order doesn't correlate with mode or
question order (avoids the annotator unconsciously learning a pattern).
"""
import argparse
import json
import random
from pathlib import Path

# Defaults = corpus 1 (unchanged). --corpus corpus2 repoints these.
TEST = Path("data/test_set/test_questions.json")
QUEUE_IN = Path("data/test_set/_human_annotation_queue.json")
CITATION_VERIFICATION_IN = Path("data/test_set/_citation_verification_results.json")

CORRECTNESS_QUEUE_OUT = Path("data/test_set/_review_queue_correctness.json")
CITATION_QUEUE_OUT = Path("data/test_set/_review_queue_citations.json")

SEED = 7


def _set_corpus(corpus):
    global TEST, QUEUE_IN, CITATION_VERIFICATION_IN, CORRECTNESS_QUEUE_OUT, CITATION_QUEUE_OUT
    if corpus == "corpus2":
        TEST = Path("data/test_set/test_questions_corpus2_v2.json")
        QUEUE_IN = Path("data/test_set/_human_annotation_queue_corpus2.json")
        CITATION_VERIFICATION_IN = Path("data/test_set/_citation_verification_results_corpus2.json")
        CORRECTNESS_QUEUE_OUT = Path("data/test_set/_review_queue_correctness_corpus2.json")
        CITATION_QUEUE_OUT = Path("data/test_set/_review_queue_citations_corpus2.json")


def build_correctness_queue():
    questions = {q["id"]: q for q in json.loads(TEST.read_text(encoding="utf-8"))["questions"]}
    answers = json.loads(QUEUE_IN.read_text(encoding="utf-8"))
    items = []
    for rec in answers:
        q = questions.get(rec["question_id"])
        if not q:
            continue
        items.append({
            "id": rec["id"],
            "question": rec["question"],
            "expected_answer": q["expected_answer"],
            "system_answer": rec["answer"],
        })
    rng = random.Random(SEED)
    rng.shuffle(items)
    CORRECTNESS_QUEUE_OUT.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Correctness queue: {len(items)} items -> {CORRECTNESS_QUEUE_OUT}")


def build_citation_queue():
    if not CITATION_VERIFICATION_IN.exists():
        print(f"SKIP citation queue: {CITATION_VERIFICATION_IN} not found yet (run "
              f"_verify_citations_independently.py first)")
        return
    verified = json.loads(CITATION_VERIFICATION_IN.read_text(encoding="utf-8"))
    items = []
    for v in verified:
        if v.get("error"):
            continue
        excerpt = v.get("chosen_excerpt")
        items.append({
            "id": v["claim_id"],
            "claim": v["claim_text"],
            "candidate_excerpt": ({
                "doc_name": excerpt["doc_name"],
                "page_number": excerpt["page_number"],
                "section": excerpt["section"],
                "text": excerpt["text"],
            } if excerpt else None),
        })
    rng = random.Random(SEED + 1)
    rng.shuffle(items)
    CITATION_QUEUE_OUT.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    n_no_excerpt = sum(1 for x in items if x["candidate_excerpt"] is None)
    print(f"Citation queue: {len(items)} items ({n_no_excerpt} with no located excerpt -> RED by default) -> {CITATION_QUEUE_OUT}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", choices=["corpus1", "corpus2"], default="corpus1")
    _set_corpus(ap.parse_args().corpus)
    build_correctness_queue()
    build_citation_queue()
