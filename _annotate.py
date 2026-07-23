"""Stage 4 of the human-annotation pipeline (Professor Rec 2): the CLI tool
YOU actually use to grade items blind.

Usage:
    python _annotate.py --queue correctness --annotator yogi
    python _annotate.py --queue citations   --annotator yogi

Shows one item at a time, saves your grade immediately (resumable -- safe to
Ctrl+C and restart later; already-graded items for this --annotator are
skipped). Never shows the system's own grade.
"""
import argparse
import json
from pathlib import Path

QUEUES = {
    "correctness": Path("data/test_set/_review_queue_correctness.json"),
    "citations": Path("data/test_set/_review_queue_citations.json"),
}
OUT_FILES = {
    "correctness": Path("data/test_set/human_annotations_correctness.json"),
    "citations": Path("data/test_set/human_annotations_citations.json"),
}
QUEUES_C2 = {
    "correctness": Path("data/test_set/_review_queue_correctness_corpus2.json"),
    "citations": Path("data/test_set/_review_queue_citations_corpus2.json"),
}
OUT_FILES_C2 = {
    "correctness": Path("data/test_set/human_annotations_correctness_corpus2.json"),
    "citations": Path("data/test_set/human_annotations_citations_corpus2.json"),
}
GRADE_KEYS = {
    "correctness": {"c": "CORRECT", "p": "PARTIAL", "i": "INCORRECT"},
    "citations": {"g": "GREEN", "y": "YELLOW", "r": "RED"},
}


def load_annotations(path):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def save_annotations(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def show_correctness_item(item, idx, total):
    print("\n" + "=" * 80)
    print(f"ITEM {idx}/{total}  [{item['id']}]")
    print("=" * 80)
    print(f"\nQUESTION:\n{item['question']}")
    print(f"\nEXPECTED (ground truth):\n{item['expected_answer']}")
    print(f"\nSYSTEM ANSWER:\n{item['system_answer']}")
    print()


def show_citation_item(item, idx, total):
    print("\n" + "=" * 80)
    print(f"ITEM {idx}/{total}  [{item['id']}]")
    print("=" * 80)
    print(f"\nCLAIM TO VERIFY:\n{item['claim']}")
    ex = item.get("candidate_excerpt")
    if ex:
        print(f"\nBEST CANDIDATE EVIDENCE FOUND IN CORPUS:")
        print(f"  Document: {ex['doc_name']}")
        print(f"  Page: {ex['page_number']} | Section: {ex['section']}")
        print(f"  Text: {ex['text']}")
    else:
        print("\nNO SUPPORTING EVIDENCE WAS FOUND ANYWHERE IN THE CORPUS for this claim.")
    print()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--queue", choices=["correctness", "citations"], required=True)
    ap.add_argument("--annotator", required=True, help="your name/id, kept separate per annotator")
    ap.add_argument("--corpus", choices=["corpus1", "corpus2"], default="corpus1")
    args = ap.parse_args()

    queues = QUEUES_C2 if args.corpus == "corpus2" else QUEUES
    out_files = OUT_FILES_C2 if args.corpus == "corpus2" else OUT_FILES
    queue_path = queues[args.queue]
    out_path = out_files[args.queue]
    keys = GRADE_KEYS[args.queue]

    items = json.loads(queue_path.read_text(encoding="utf-8"))
    all_annotations = load_annotations(out_path)
    mine = all_annotations.setdefault(args.annotator, {})

    remaining = [it for it in items if it["id"] not in mine]
    print(f"Queue '{args.queue}': {len(items)} total, {len(mine)} already graded by '{args.annotator}', "
          f"{len(remaining)} remaining.")
    if not remaining:
        print("Nothing left to grade. Done!")
        return

    prompt_keys = "/".join(f"({k.upper()}){v[1:].lower()}" for k, v in keys.items())
    show_fn = show_correctness_item if args.queue == "correctness" else show_citation_item

    for i, item in enumerate(remaining, 1):
        show_fn(item, i, len(remaining))
        while True:
            ans = input(f"Grade [{prompt_keys} / (S)kip / (Q)uit]: ").strip().lower()
            if ans == "q":
                save_annotations(out_path, all_annotations)
                print(f"\nSaved. {len(mine)} items graded so far by '{args.annotator}'. Resume anytime with the same command.")
                return
            if ans == "s":
                break
            if ans in keys:
                mine[item["id"]] = keys[ans]
                save_annotations(out_path, all_annotations)
                break
            print(f"  Unrecognized input '{ans}' -- please enter one of: {prompt_keys}, S, Q")

    save_annotations(out_path, all_annotations)
    print(f"\nAll done! {len(mine)} items graded by '{args.annotator}'.")


if __name__ == "__main__":
    main()
