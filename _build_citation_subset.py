"""Build a stratified ~130-item subset of the 881-item citation review queue for
human grading (Professor Rec 2, Piece 1).

Random sampling would yield ~110 GREEN / ~12 YELLOW / ~4 RED — too few of the hard
classes to estimate per-class F1. So we OVERSAMPLE the informative cases:
  - ALL RED verdicts (rare, high-stakes: is the judge right when it says "unsupported"?)
  - ALL 3x-ensemble disagreements (the genuinely ambiguous claims)
  - a strong slice of YELLOW (the hard boundary class)
  - a GREEN sample to confirm the easy case isn't over-trusted

This is a stratified VALIDATION sample: overall agreement on it is not
population-representative, but per-class P/R/F1 is far more reliable. The
independent verifier's majority_verdict (Stage 1+2) is the stratification key,
since that determines the excerpt the human sees. Stage 5 (_compute_annotation_
agreement.py) still joins by claim_id, so no downstream change is needed.

Backs up the full 881-item queue, then writes the subset to the same path so
`_annotate.py --queue citations` picks it up unchanged.
"""
import argparse
import json
import random
from pathlib import Path

# Defaults = corpus 1 (unchanged). --corpus corpus2 repoints these.
VERIF = Path("data/test_set/_citation_verification_results.json")
QUEUE = Path("data/test_set/_review_queue_citations.json")
BACKUP = Path("data/test_set/_review_queue_citations.full881.json")

SEED = 13
TARGET_YELLOW = 55   # of ~104
TARGET_GREEN = 30    # of ~746


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", choices=["corpus1", "corpus2"], default="corpus1")
    if ap.parse_args().corpus == "corpus2":
        global VERIF, QUEUE, BACKUP
        VERIF = Path("data/test_set/_citation_verification_results_corpus2.json")
        QUEUE = Path("data/test_set/_review_queue_citations_corpus2.json")
        BACKUP = Path("data/test_set/_review_queue_citations_corpus2.full.json")

    verif = {v["claim_id"]: v for v in json.loads(VERIF.read_text(encoding="utf-8"))
             if not v.get("error")}
    full_queue = json.loads(QUEUE.read_text(encoding="utf-8"))

    by_verdict = {"GREEN": [], "YELLOW": [], "RED": []}
    disagreements = []
    for item in full_queue:
        v = verif.get(item["id"])
        if not v:
            continue
        by_verdict.setdefault(v["majority_verdict"], []).append(item["id"])
        if v.get("disagreement"):
            disagreements.append(item["id"])

    rng = random.Random(SEED)
    chosen = set()
    chosen.update(by_verdict.get("RED", []))              # all RED
    chosen.update(disagreements)                          # all disagreements
    yellow = by_verdict.get("YELLOW", [])
    chosen.update(rng.sample(yellow, min(TARGET_YELLOW, len(yellow))))
    green = by_verdict.get("GREEN", [])
    chosen.update(rng.sample(green, min(TARGET_GREEN, len(green))))

    subset = [it for it in full_queue if it["id"] in chosen]
    rng.shuffle(subset)

    # composition report (by independent-verifier verdict)
    comp = {"GREEN": 0, "YELLOW": 0, "RED": 0}
    for it in subset:
        comp[verif[it["id"]]["majority_verdict"]] += 1
    n_dis = sum(1 for it in subset if verif[it["id"]].get("disagreement"))

    if not BACKUP.exists():
        BACKUP.write_text(json.dumps(full_queue, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Backed up full {len(full_queue)}-item queue -> {BACKUP}")
    QUEUE.write_text(json.dumps(subset, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote stratified subset of {len(subset)} items -> {QUEUE}")
    print(f"  composition (by independent verifier verdict): {comp}")
    print(f"  includes all {comp['RED']} RED, all {n_dis} disagreements, "
          f"{comp['YELLOW']} YELLOW, {comp['GREEN']} GREEN")
    print(f"\nGrade with:  .\\.venv\\Scripts\\python.exe _annotate.py --queue citations --annotator yourname")
    print(f"Restore full 881 later with:  copy {BACKUP} -> {QUEUE}")


if __name__ == "__main__":
    main()
