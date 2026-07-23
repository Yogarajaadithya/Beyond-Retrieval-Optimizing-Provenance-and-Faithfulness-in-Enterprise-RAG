"""Statistical significance tests for ablation + cross-paradigm comparisons (Professor Rec 5).

Every comparison here is between two systems answering the SAME question set (paired
design), so we use:
  - McNemar's exact test on correctness (binary CORRECT vs not, paired by question id)
  - Paired Wilcoxon signed-rank test on latency and citation green-rate
  - Paired bootstrap (10,000 resamples, seeded) confidence intervals for all three deltas

Sources:
  - results/ablation_results.json   -> within-mode ablation ladders (v1 100Q test set, paired)
  - data/test_set/_routing_eval_v2_results.json -> cross-paradigm comparison (v2 100Q, paired)

Outputs:
  - results/significance_tests.json   (full numeric results)
  - results/significance_tests_summary.md (human-readable tables)
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy import stats

# Defaults = corpus 1 (unchanged). main() overrides these per --corpus.
ABLATION = Path("results/ablation_results.json")
ROUTING_V2 = Path("data/test_set/_routing_eval_v2_results.json")
OUT_JSON = Path("results/significance_tests.json")
OUT_MD = Path("results/significance_tests_summary.md")
CROSS_FMT = "flat"  # "flat" = corpus-1 routing file (paradigm-tagged rows);
                    # "bymode" = corpus-2 eval file (per_question keyed by mode)

N_BOOT = 10000
SEED = 42


def is_correct(rec):
    return rec.get("correctness") == "CORRECT"


def green_rate(rec):
    grades = rec.get("citation_grades") or []
    if not grades:
        return None
    greens = sum(1 for g in grades if g.get("grade") == "GREEN")
    return greens / len(grades)


def paired_by_id(records_a, records_b):
    by_id_a = {r["id"]: r for r in records_a}
    by_id_b = {r["id"]: r for r in records_b}
    ids = sorted(set(by_id_a) & set(by_id_b))
    return [(i, by_id_a[i], by_id_b[i]) for i in ids]


def mcnemar_exact(a_correct, b_correct):
    b = sum(1 for x, y in zip(a_correct, b_correct) if x and not y)
    c = sum(1 for x, y in zip(a_correct, b_correct) if not x and y)
    n_discordant = b + c
    if n_discordant == 0:
        return {"b": b, "c": c, "n_discordant": 0, "p_value": 1.0}
    p = stats.binomtest(min(b, c), n_discordant, 0.5).pvalue
    return {"b": b, "c": c, "n_discordant": n_discordant, "p_value": float(p)}


def bootstrap_ci_mean_diff(a, b, n_boot=N_BOOT, seed=SEED):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    n = len(a)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    diffs = a[idx].mean(axis=1) - b[idx].mean(axis=1)
    point = float(a.mean() - b.mean())
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return {"diff": point, "ci_low": float(lo), "ci_high": float(hi)}


def wilcoxon_paired(a, b):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if np.all(a == b):
        return {"statistic": None, "p_value": 1.0}
    try:
        stat, p = stats.wilcoxon(a, b, zero_method="wilcox")
    except ValueError:
        stat, p = stats.wilcoxon(a, b, zero_method="zsplit")
    return {"statistic": float(stat), "p_value": float(p)}


def compare(name_a, name_b, records_a, records_b):
    pairs = paired_by_id(records_a, records_b)
    n = len(pairs)
    a_correct = [is_correct(ra) for _, ra, rb in pairs]
    b_correct = [is_correct(rb) for _, ra, rb in pairs]

    lat_pairs = [(ra["latency_s"], rb["latency_s"]) for _, ra, rb in pairs
                 if ra.get("latency_s") is not None and rb.get("latency_s") is not None]
    a_lat = [x for x, _ in lat_pairs]
    b_lat = [y for _, y in lat_pairs]

    green_pairs = []
    for _, ra, rb in pairs:
        ga, gb = green_rate(ra), green_rate(rb)
        if ga is not None and gb is not None:
            green_pairs.append((ga, gb))
    a_green = [x for x, _ in green_pairs]
    b_green = [y for _, y in green_pairs]

    return {
        "comparison": f"{name_a} vs {name_b}",
        "n_paired_questions": n,
        "accuracy": {
            name_a: sum(a_correct) / n,
            name_b: sum(b_correct) / n,
            "mcnemar": mcnemar_exact(a_correct, b_correct),
            "bootstrap_ci_diff": bootstrap_ci_mean_diff(a_correct, b_correct),
        },
        "latency_s": {
            "n": len(a_lat),
            name_a: float(np.mean(a_lat)) if a_lat else None,
            name_b: float(np.mean(b_lat)) if b_lat else None,
            "wilcoxon": wilcoxon_paired(a_lat, b_lat) if a_lat else None,
            "bootstrap_ci_diff": bootstrap_ci_mean_diff(a_lat, b_lat) if a_lat else None,
        },
        "citation_green_rate": {
            "n": len(a_green),
            name_a: float(np.mean(a_green)) if a_green else None,
            name_b: float(np.mean(b_green)) if b_green else None,
            "wilcoxon": wilcoxon_paired(a_green, b_green) if a_green else None,
            "bootstrap_ci_diff": bootstrap_ci_mean_diff(a_green, b_green) if a_green else None,
        },
    }


def load_ablation_per_question():
    data = json.loads(ABLATION.read_text(encoding="utf-8"))
    by_exp = {}
    for exp in data:
        if exp.get("status") == "done":
            by_exp[exp["experiment_id"]] = exp["per_question"]
    return by_exp


def load_v2_by_paradigm():
    data = json.loads(ROUTING_V2.read_text(encoding="utf-8"))
    if CROSS_FMT == "bymode":
        # corpus-2 eval file: {"per_question": {"Normal": [...], "Graph": [...], "PageIndex": [...]}}
        return {mode: rows for mode, rows in data["per_question"].items()}
    # corpus-1 routing file: flat list of rows, each tagged with a "paradigm"
    by_paradigm = {}
    for r in data:
        by_paradigm.setdefault(r["paradigm"], []).append(r)
    return by_paradigm


def fmt_p(p):
    if p < 0.001:
        return "p<0.001"
    return f"p={p:.3f}"


def fmt_ci(ci, decimals=2):
    if ci is None:
        return "—"
    fmt = f"{{:+.{decimals}f}}"
    return f"{fmt.format(ci['diff'])} [{fmt.format(ci['ci_low'])}, {fmt.format(ci['ci_high'])}]"


def fmt_wilcoxon(w):
    if w is None:
        return "—"
    return fmt_p(w["p_value"])


def main():
    global ABLATION, ROUTING_V2, OUT_JSON, OUT_MD, CROSS_FMT
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", choices=["corpus1", "corpus2"], default="corpus1")
    args = ap.parse_args()
    if args.corpus == "corpus2":
        ABLATION = Path("results/ablation_results_corpus2.json")
        ROUTING_V2 = Path("results/corpus2_v2_eval_gpt51.json")
        OUT_JSON = Path("results/significance_tests_corpus2.json")
        OUT_MD = Path("results/significance_tests_corpus2_summary.md")
        CROSS_FMT = "bymode"
    print(f"corpus={args.corpus}  ablation={ABLATION.name}  cross={ROUTING_V2.name}  out={OUT_JSON.name}")

    by_exp = load_ablation_per_question()
    by_paradigm = load_v2_by_paradigm()

    plan = []

    # 1. Cross-paradigm comparison (v2 benchmark, the headline result)
    if {"Normal", "Graph", "PageIndex"} <= set(by_paradigm):
        plan += [
            ("v2: Normal", "v2: Graph", by_paradigm["Normal"], by_paradigm["Graph"]),
            ("v2: Normal", "v2: PageIndex", by_paradigm["Normal"], by_paradigm["PageIndex"]),
            ("v2: Graph", "v2: PageIndex", by_paradigm["Graph"], by_paradigm["PageIndex"]),
        ]

    # 2. Normal RAG component ablation ladder (v1 100Q, paired)
    normal_ladder = ["normal_bm25_only", "normal_dense_only", "normal_dense_bm25",
                      "normal_dense_bm25_fusion", "normal_dense_bm25_fusion_reranker"]
    for a, b in zip(normal_ladder, normal_ladder[1:]):
        if a in by_exp and b in by_exp:
            plan.append((a, b, by_exp[a], by_exp[b]))
    if "normal_dense_bm25_fusion_reranker" in by_exp and "normal_hierarchical_chunk" in by_exp:
        plan.append(("normal_dense_bm25_fusion_reranker", "normal_hierarchical_chunk",
                      by_exp["normal_dense_bm25_fusion_reranker"], by_exp["normal_hierarchical_chunk"]))

    # 3. Graph RAG pillar ablation ladder (v1 100Q, paired)
    graph_ladder = ["graph_entity_bm25_only", "graph_entity_chunk_bm25",
                     "graph_entity_chunk_bm25_ppr", "graph_rag"]
    for a, b in zip(graph_ladder, graph_ladder[1:]):
        if a in by_exp and b in by_exp:
            plan.append((a, b, by_exp[a], by_exp[b]))

    # 4. PageIndex depth ablation ladder (v1 100Q, paired) -- shallow may not be done yet
    pageindex_ladder = ["pageindex_shallow", "pageindex_medium", "pageindex"]
    for a, b in zip(pageindex_ladder, pageindex_ladder[1:]):
        if a in by_exp and b in by_exp:
            plan.append((a, b, by_exp[a], by_exp[b]))

    # 5. Full-context baseline vs each mode's best config (v1 100Q, paired)
    for best in ["normal_dense_only", "graph_rag", "pageindex"]:
        if "full_context_stuffing" in by_exp and best in by_exp:
            plan.append(("full_context_stuffing", best, by_exp["full_context_stuffing"], by_exp[best]))

    results = [compare(a, b, ra, rb) for a, b, ra, rb in plan]

    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")

    lines = ["# Statistical Significance Tests (Professor Rec 5)",
             "",
             "Paired design throughout: McNemar's exact test for correctness, paired Wilcoxon",
             "signed-rank for latency and citation green-rate, 10,000-resample paired bootstrap",
             "95% CIs for every delta. Generated by `_significance_tests.py`.",
             "",
             "| Comparison | n | Acc A | Acc B | Acc diff (95% CI) | McNemar | Lat diff s (95% CI) | Wilcoxon (lat) | Green diff (95% CI) | Wilcoxon (green) |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        acc = r["accuracy"]
        lat = r["latency_s"]
        grn = r["citation_green_rate"]
        a_name, b_name = r["comparison"].split(" vs ")
        lines.append(
            f"| {r['comparison']} | {r['n_paired_questions']} | "
            f"{acc[a_name]:.2f} | {acc[b_name]:.2f} | "
            f"{fmt_ci(acc['bootstrap_ci_diff'], 2)} | "
            f"{fmt_p(acc['mcnemar']['p_value'])} | "
            f"{fmt_ci(lat['bootstrap_ci_diff'], 1)} | "
            f"{fmt_wilcoxon(lat['wilcoxon'])} | "
            f"{fmt_ci(grn['bootstrap_ci_diff'], 2)} | "
            f"{fmt_wilcoxon(grn['wilcoxon'])} |"
        )
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"\nWrote {OUT_JSON} and {OUT_MD}")


if __name__ == "__main__":
    main()
