"""
_v1_per_type_breakdown.py

Produces the per-type question breakdown for the v1 benchmark (test_questions.json).
Uses the existing `archetype` field — no GPT calls needed.

Outputs:
  - Table 1: Baseline correctness per type (all 3 modes)
  - Table 2: Graph RAG improvement per type (baseline vs Phase C)
  - data/test_set/_v1_per_type_breakdown.json  (machine-readable)
"""

import json
from collections import defaultdict

# ── archetype rename (only one difference vs v2 category names) ──────────────
ARCH_MAP = {
    "negation_scope_sensitive": "negation_scope",
}

def normalize(arch: str) -> str:
    return ARCH_MAP.get(arch, arch)

# ── load data ─────────────────────────────────────────────────────────────────
with open("data/test_set/_full_100_results.json", encoding="utf-8") as f:
    baseline = json.load(f)   # 300 rows: Normal + Graph + PageIndex

with open("data/test_set/_graph_phaseC_results.json", encoding="utf-8") as f:
    phase_c = json.load(f)    # 100 rows: Graph RAG after Phase A + Phase C

# ── helpers ───────────────────────────────────────────────────────────────────
ORDERED_TYPES = [
    "local_fact",
    "relational",
    "multi_hop_synthesis",
    "cross_doc_disambiguation",
    "negation_scope",
    "definitional",
    "unanswerable",
]

PARADIGMS = ["Normal", "Graph", "PageIndex"]


def tally(rows, paradigm_filter=None):
    """Return {archetype: {correct, partial, incorrect, total, green, red}}"""
    data = defaultdict(lambda: dict(correct=0, partial=0, incorrect=0, total=0,
                                    green=0, yellow=0, red=0, citations=0))
    for r in rows:
        if paradigm_filter and r.get("paradigm") != paradigm_filter:
            continue
        arch = normalize(r.get("archetype", "unknown"))
        d = data[arch]
        d["total"] += 1
        c = (r.get("correctness") or "").upper()
        if c == "CORRECT":
            d["correct"] += 1
        elif c == "PARTIAL":
            d["partial"] += 1
        else:
            d["incorrect"] += 1
        for g in (r.get("citation_grades") or []):
            grade = (g.get("grade") or "").upper()
            d["citations"] += 1
            if grade == "GREEN":   d["green"] += 1
            elif grade == "YELLOW": d["yellow"] += 1
            elif grade == "RED":    d["red"] += 1
    return data


def pct(num, den):
    return f"{100*num//den}%" if den else "—"


def print_table1(baseline_rows):
    """Table 1 — Baseline correctness per type, all 3 modes."""
    tallies = {p: tally(baseline_rows, p) for p in PARADIGMS}

    print("\n" + "=" * 72)
    print("TABLE 1 -- v1 Baseline: Correctness by Question Type (all 3 modes)")
    print("=" * 72)
    header = f"{'Type':<28} {'n':>3}  {'Normal':>14}  {'Graph':>14}  {'PageIndex':>14}"
    print(header)
    print("-" * 72)

    totals = {p: dict(correct=0, partial=0, total=0) for p in PARADIGMS}

    for arch in ORDERED_TYPES:
        n = tallies["Normal"][arch]["total"]
        if n == 0:
            continue
        row = f"{arch:<28} {n:>3}"
        for p in PARADIGMS:
            d = tallies[p][arch]
            c, pt, tot = d["correct"], d["partial"], d["total"]
            row += f"  {c}/{tot} ({pct(c,tot):>4}) +{pt}p"
            totals[p]["correct"] += c
            totals[p]["partial"] += pt
            totals[p]["total"]   += tot
        print(row)

    print("-" * 72)
    row = f"{'TOTAL':<28} {totals['Normal']['total']:>3}"
    for p in PARADIGMS:
        t = totals[p]
        row += f"  {t['correct']}/{t['total']} ({pct(t['correct'],t['total']):>4}) +{t['partial']}p"
    print(row)
    print()
    print("Legend: X/N = correct/total  +Yp = partial answers  (%) = correctness rate")


def print_table2(baseline_rows, phase_c_rows):
    """Table 2 — Graph RAG improvement arc per question type."""
    base_g  = tally(baseline_rows, "Graph")
    phase_g = tally(phase_c_rows)   # Graph-only file, no paradigm field

    print("\n" + "=" * 72)
    print("TABLE 2 -- Graph RAG Improvement Arc by Question Type")
    print("         (Baseline 48/100  ->  Phase A+C  68/100)")
    print("=" * 72)
    header = f"{'Type':<28} {'n':>3}  {'Baseline':>12}  {'Phase A+C':>12}  {'Delta':>6}"
    print(header)
    print("-" * 72)

    total_base = total_phase = total_n = 0

    for arch in ORDERED_TYPES:
        n = base_g[arch]["total"]
        if n == 0:
            continue
        b = base_g[arch]["correct"]
        p = phase_g[arch]["correct"]
        delta = p - b
        sign = "+" if delta >= 0 else ""
        row = (f"{arch:<28} {n:>3}"
               f"  {b}/{n} ({pct(b,n):>4})"
               f"  {p}/{n} ({pct(p,n):>4})"
               f"  {sign}{delta:>3}")
        print(row)
        total_base  += b
        total_phase += p
        total_n     += n

    print("-" * 72)
    delta = total_phase - total_base
    sign = "+" if delta >= 0 else ""
    print(f"{'TOTAL':<28} {total_n:>3}"
          f"  {total_base}/{total_n} ({pct(total_base,total_n):>4})"
          f"  {total_phase}/{total_n} ({pct(total_phase,total_n):>4})"
          f"  {sign}{delta:>3}")
    print()
    print("Phase A = multi-channel retrieval (chunk-direct BM25 + chunk-in-PPR + floor)")
    print("Phase C = abstention hardening (clean refusal when fact absent)")


def save_json(baseline_rows, phase_c_rows):
    """Save machine-readable breakdown to data/test_set/_v1_per_type_breakdown.json"""
    tallies = {p: tally(baseline_rows, p) for p in PARADIGMS}
    phase_g  = tally(phase_c_rows)

    output = {"baseline": {}, "graph_phase_c": {}}

    for arch in ORDERED_TYPES:
        n = tallies["Normal"][arch]["total"]
        if n == 0:
            continue
        output["baseline"][arch] = {
            p: {
                "n": tallies[p][arch]["total"],
                "correct": tallies[p][arch]["correct"],
                "partial": tallies[p][arch]["partial"],
                "incorrect": tallies[p][arch]["incorrect"],
            }
            for p in PARADIGMS
        }
        output["graph_phase_c"][arch] = {
            "n": phase_g[arch]["total"],
            "correct": phase_g[arch]["correct"],
            "partial": phase_g[arch]["partial"],
            "incorrect": phase_g[arch]["incorrect"],
        }

    path = "data/test_set/_v1_per_type_breakdown.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"\nSaved -> {path}")


# ── run ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print_table1(baseline)
    print_table2(baseline, phase_c)
    save_json(baseline, phase_c)
