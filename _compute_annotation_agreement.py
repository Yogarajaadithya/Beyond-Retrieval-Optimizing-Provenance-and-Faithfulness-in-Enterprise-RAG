"""Stage 5 of the human-annotation pipeline (Professor Rec 2): once you've
graded items with _annotate.py, this computes:

  - How well the LLM correctness judge matches your grades (P/R/F1 per class).
  - How well the LLM citation (G/Y/R) judge matches your grades (P/R/F1 per class).
  - How well the independent full-corpus verifier (Stage 1+2) matches your
    grades -- a secondary check on whether that verifier itself is trustworthy.
  - Cohen's Kappa between annotators, if 2+ have graded overlapping items.

Run any time after you've graded at least a few items -- it only reports on
whatever's been graded so far, so you can check progress without finishing
the whole queue first.
"""
import argparse
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

from sklearn.metrics import cohen_kappa_score, precision_recall_fscore_support, confusion_matrix

# Defaults = corpus 1 (unchanged). --corpus corpus2 repoints these.
ANSWER_KEY = Path("data/test_set/_human_annotation_answer_key.json")
VERIFICATION = Path("data/test_set/_citation_verification_results.json")
HUMAN_CORRECTNESS = Path("data/test_set/human_annotations_correctness.json")
HUMAN_CITATIONS = Path("data/test_set/human_annotations_citations.json")
OUT = Path("results/human_annotation_agreement.json")


def _set_corpus(corpus):
    global ANSWER_KEY, VERIFICATION, HUMAN_CORRECTNESS, HUMAN_CITATIONS, OUT
    if corpus == "corpus2":
        ANSWER_KEY = Path("data/test_set/_human_annotation_answer_key_corpus2.json")
        VERIFICATION = Path("data/test_set/_citation_verification_results_corpus2.json")
        HUMAN_CORRECTNESS = Path("data/test_set/human_annotations_correctness_corpus2.json")
        HUMAN_CITATIONS = Path("data/test_set/human_annotations_citations_corpus2.json")
        OUT = Path("results/human_annotation_agreement_corpus2.json")

CORRECTNESS_LABELS = ["CORRECT", "PARTIAL", "INCORRECT"]
CITATION_LABELS = ["GREEN", "YELLOW", "RED"]


def load(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def report_vs_system(name, human_labels, system_labels, classes):
    if not human_labels:
        return None
    p, r, f1, support = precision_recall_fscore_support(
        system_labels, human_labels, labels=classes, zero_division=0)
    cm = confusion_matrix(system_labels, human_labels, labels=classes).tolist()
    agreement = sum(1 for h, s in zip(human_labels, system_labels) if h == s) / len(human_labels)
    return {
        "comparison": name,
        "n": len(human_labels),
        "agreement_rate": round(agreement, 3),
        "confusion_matrix": {"rows": "system (true)", "cols": "human (pred)", "labels": classes, "matrix": cm},
        "per_class": {c: {"precision": round(float(p[i]), 3), "recall": round(float(r[i]), 3),
                            "f1": round(float(f1[i]), 3), "support": int(support[i])}
                       for i, c in enumerate(classes)},
    }


def pairwise_kappa(annotations_by_annotator, classes):
    names = sorted(annotations_by_annotator.keys())
    out = []
    for a, b in combinations(names, 2):
        common = sorted(set(annotations_by_annotator[a]) & set(annotations_by_annotator[b]))
        if len(common) < 2:
            continue
        ya = [annotations_by_annotator[a][i] for i in common]
        yb = [annotations_by_annotator[b][i] for i in common]
        kappa = cohen_kappa_score(ya, yb, labels=classes)
        out.append({"annotators": [a, b], "n_overlap": len(common), "cohen_kappa": round(float(kappa), 3)})
    return out


def correctness_section():
    answer_key = load(ANSWER_KEY)
    human = load(HUMAN_CORRECTNESS)
    llm_by_id = {ha_id: rec["llm_correctness"] for ha_id, rec in answer_key.items()}

    # pool all annotators together for the vs-system comparison (more data = more stable estimate)
    pooled_human, pooled_system = [], []
    for annotator, grades in human.items():
        for item_id, g in grades.items():
            if item_id in llm_by_id:
                pooled_human.append(g)
                pooled_system.append(llm_by_id[item_id])

    vs_system = report_vs_system("LLM correctness judge vs human", pooled_human, pooled_system, CORRECTNESS_LABELS)
    kappas = pairwise_kappa(human, CORRECTNESS_LABELS)
    n_graded_by = {a: len(g) for a, g in human.items()}
    return {"n_graded_by_annotator": n_graded_by, "vs_system": vs_system, "inter_annotator_kappa": kappas}


def citations_section():
    answer_key = load(ANSWER_KEY)
    human = load(HUMAN_CITATIONS)
    verification = load(VERIFICATION) if VERIFICATION.exists() else []

    llm_by_claim = {}
    for ha_id, rec in answer_key.items():
        for ci, c in enumerate(rec.get("llm_citation_grades") or []):
            llm_by_claim[f"{ha_id}-C{ci+1}"] = (c.get("grade") or "RED").upper()

    verifier_by_claim = {v["claim_id"]: v["majority_verdict"] for v in verification if not v.get("error")}

    pooled_human_vs_llm, pooled_llm = [], []
    pooled_human_vs_verifier, pooled_verifier = [], []
    for annotator, grades in human.items():
        for claim_id, g in grades.items():
            if claim_id in llm_by_claim:
                pooled_human_vs_llm.append(g)
                pooled_llm.append(llm_by_claim[claim_id])
            if claim_id in verifier_by_claim:
                pooled_human_vs_verifier.append(g)
                pooled_verifier.append(verifier_by_claim[claim_id])

    vs_system = report_vs_system("LLM citation (G/Y/R) judge vs human", pooled_human_vs_llm, pooled_llm, CITATION_LABELS)
    vs_verifier = report_vs_system("Independent full-corpus verifier vs human", pooled_human_vs_verifier, pooled_verifier, CITATION_LABELS)
    kappas = pairwise_kappa(human, CITATION_LABELS)
    n_graded_by = {a: len(g) for a, g in human.items()}
    return {"n_graded_by_annotator": n_graded_by, "vs_system": vs_system,
            "vs_independent_verifier": vs_verifier, "inter_annotator_kappa": kappas}


def print_report(report):
    for section_name, section in report.items():
        print(f"\n{'=' * 70}\n{section_name.upper()}\n{'=' * 70}")
        print(f"Graded so far: {section['n_graded_by_annotator']}")
        for key in ("vs_system", "vs_independent_verifier"):
            r = section.get(key)
            if not r:
                continue
            print(f"\n  {r['comparison']}  (n={r['n']}, agreement={r['agreement_rate']:.1%})")
            for cls, m in r["per_class"].items():
                print(f"    {cls:<10} precision={m['precision']:.3f}  recall={m['recall']:.3f}  f1={m['f1']:.3f}  (n={m['support']})")
        if section["inter_annotator_kappa"]:
            print("\n  Inter-annotator agreement:")
            for k in section["inter_annotator_kappa"]:
                print(f"    {' vs '.join(k['annotators'])}: kappa={k['cohen_kappa']:.3f} (n={k['n_overlap']})")
        else:
            print("\n  Inter-annotator agreement: only 1 annotator so far -- add a second to compute Kappa.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", choices=["corpus1", "corpus2"], default="corpus1")
    _set_corpus(ap.parse_args().corpus)
    report = {"correctness": correctness_section(), "citations": citations_section()}
    if not any(report[k]["n_graded_by_annotator"] for k in report):
        print("No annotations found yet. Run _annotate.py first.")
        return
    print_report(report)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote full report to {OUT}")


if __name__ == "__main__":
    main()
