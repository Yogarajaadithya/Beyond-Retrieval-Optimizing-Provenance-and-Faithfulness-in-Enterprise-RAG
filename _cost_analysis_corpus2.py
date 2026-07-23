"""
_cost_analysis_corpus2.py

Corpus-2 (Nestlé) cost/latency analysis — the corpus-1 `_cost_analysis.py`
replicated for the second corpus, on the gpt-5.1 v2 eval. Separate script so the
corpus-1 analysis + its tuned plot annotations stay untouched.

Differences from corpus 1:
  - input = results/corpus2_v2_eval_gpt51.json (per_question keyed by mode)
  - gpt-5.1 Azure pricing ($0.00125 input / $0.01 output per 1K), NOT the old
    gpt-5.4 rates — this is a gpt-5.1 run so these are the correct rates.
  - plot ranges + annotations are data-driven (no hardcoded corpus-1 numbers).

Produces:
  results/cost_accuracy_pareto_corpus2.png
  results/cost_latency_pareto_corpus2.png
  results/cost_per_type_corpus2.png
  results/cost_analysis_numbers_corpus2.json
"""
import json, os
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

os.makedirs("results", exist_ok=True)

# gpt-5.1 Azure Global Standard pricing (per 1K tokens)
PRICE_PROMPT = 0.00125 / 1000
PRICE_COMPLETION = 0.01 / 1000

# ── load + flatten corpus-2 eval (per_question keyed by mode) ─────────────────
with open("results/corpus2_v2_eval_gpt51.json", encoding="utf-8") as f:
    data = json.load(f)
rows = []
for mode, recs in data["per_question"].items():
    for r in recs:
        r = dict(r)
        r["paradigm"] = mode
        rows.append(r)

PARADIGMS = ["Normal", "Graph", "PageIndex"]
COLORS = {"Normal": "#2196F3", "Graph": "#4CAF50", "PageIndex": "#FF9800", "Router": "#9C27B0"}
MARKERS = {"Normal": "o", "Graph": "s", "PageIndex": "^", "Router": "*"}

CATS_ORDERED = [
    "local_fact", "relational", "multi_hop_synthesis", "cross_doc_disambiguation",
    "numeric_enumeration", "negation_scope", "procedural_obligation",
    "definitional", "unanswerable",
]
CAT_LABELS = {
    "local_fact": "Local fact", "relational": "Relational", "multi_hop_synthesis": "Multi-hop",
    "cross_doc_disambiguation": "Cross-doc", "numeric_enumeration": "Numeric",
    "negation_scope": "Negation", "procedural_obligation": "Procedural",
    "definitional": "Definitional", "unanswerable": "Unanswerable",
}

# ── aggregate per mode + per type ─────────────────────────────────────────────
overall = {p: {"correct": 0, "total": 0, "cost": 0.0, "lat": 0.0} for p in PARADIGMS}
per_type = defaultdict(lambda: {p: {"correct": 0, "total": 0, "cost": 0.0, "lat": 0.0}
                                for p in PARADIGMS})
max_lat = 0.0
for r in rows:
    par, cat = r["paradigm"], r["category"]
    cost = (r.get("prompt_tokens") or 0) * PRICE_PROMPT + (r.get("completion_tokens") or 0) * PRICE_COMPLETION
    lat = r.get("latency_s") or 0
    max_lat = max(max_lat, lat)
    for d in [overall[par], per_type[cat][par]]:
        d["total"] += 1
        d["cost"] += cost
        d["lat"] += lat
        if r.get("correctness") == "CORRECT":
            d["correct"] += 1

stats = {}
for p in PARADIGMS:
    d = overall[p]
    n = d["total"]
    stats[p] = {"accuracy": d["correct"] / n, "avg_cost": d["cost"] / n,
                "avg_lat": d["lat"] / n, "correct": d["correct"], "total": n}

# ── router projection (best-accuracy mode per type; ties -> Graph = cheapest) ──
ROUTING_TABLE = {}
for cat in CATS_ORDERED:
    best_par, best_acc = "Graph", -1
    for p in PARADIGMS:
        d = per_type[cat][p]
        acc = d["correct"] / d["total"] if d["total"] else 0
        if acc > best_acc:
            best_acc, best_par = acc, p
    ROUTING_TABLE[cat] = best_par

r_correct = r_cost = r_lat = r_total = 0
for cat in CATS_ORDERED:
    p = ROUTING_TABLE[cat]
    d = per_type[cat][p]
    r_correct += d["correct"]; r_cost += d["cost"]; r_lat += d["lat"]; r_total += d["total"]
stats["Router"] = {"accuracy": r_correct / r_total, "avg_cost": r_cost / r_total,
                   "avg_lat": r_lat / r_total, "correct": r_correct, "total": r_total}

print("=== Corpus-2 overall stats (gpt-5.1 rates) ===")
for label, s in stats.items():
    print(f"  {label:10} acc={s['correct']}/{s['total']}  cost=${s['avg_cost']:.4f}  lat={s['avg_lat']:.1f}s")
print("\n=== Routing table ===")
for cat, p in ROUTING_TABLE.items():
    d = per_type[cat][p]
    print(f"  {cat:30} -> {p:10} ({d['correct']}/{d['total']})")

# data-driven axis range
accs_all = [s["accuracy"] * 100 for s in stats.values()]
xlo, xhi = max(0, min(accs_all) - 8), min(100, max(accs_all) + 8)

# ── Plot 1: Accuracy vs Cost ──────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 5))
for label, s in stats.items():
    ax.scatter(s["accuracy"] * 100, s["avg_cost"] * 100, color=COLORS[label], marker=MARKERS[label],
               s=220 if label == "Router" else 160, zorder=5, label=label)
    ax.annotate(f"{label}\n({s['correct']}/{s['total']}, ${s['avg_cost']:.4f})",
                xy=(s["accuracy"] * 100, s["avg_cost"] * 100),
                xytext=(s["accuracy"] * 100 + 0.6, s["avg_cost"] * 100 + 0.01), fontsize=8.5)
ax.set_xlabel("Correctness (%)"); ax.set_ylabel("Average cost per query (cents)")
ax.set_title("Corpus 2 (Nestlé) — Accuracy vs Cost, v2 (100 Q × 3 modes, gpt-5.1)", fontsize=10.5, fontweight="bold")
ax.legend(loc="best", fontsize=9); ax.grid(True, alpha=0.3); ax.set_xlim(xlo, xhi)
plt.tight_layout(); plt.savefig("results/cost_accuracy_pareto_corpus2.png", dpi=150); plt.close()
print("\nSaved -> results/cost_accuracy_pareto_corpus2.png")

# ── Plot 2: Accuracy vs Latency ───────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 5))
for label, s in stats.items():
    ax.scatter(s["accuracy"] * 100, s["avg_lat"], color=COLORS[label], marker=MARKERS[label],
               s=220 if label == "Router" else 160, zorder=5, label=label)
    ax.annotate(f"{label}\n({s['correct']}/{s['total']}, {s['avg_lat']:.1f}s)",
                xy=(s["accuracy"] * 100, s["avg_lat"]),
                xytext=(s["accuracy"] * 100 + 0.6, s["avg_lat"] + 0.3), fontsize=8.5)
ax.set_xlabel("Correctness (%)"); ax.set_ylabel("Average latency per query (seconds)")
ax.set_title("Corpus 2 (Nestlé) — Accuracy vs Latency, v2 (gpt-5.1)", fontsize=10.5, fontweight="bold")
ax.legend(loc="best", fontsize=9); ax.grid(True, alpha=0.3); ax.set_xlim(xlo, xhi)
ax.axhline(max_lat, color=COLORS["PageIndex"], linestyle="--", alpha=0.5, lw=1)
ax.text(xlo + 0.5, max_lat + 0.5, f"worst-case: {max_lat:.0f}s", color=COLORS["PageIndex"], fontsize=8)
plt.tight_layout(); plt.savefig("results/cost_latency_pareto_corpus2.png", dpi=150); plt.close()
print("Saved -> results/cost_latency_pareto_corpus2.png")

# ── Plot 3: Per-type accuracy + cost ──────────────────────────────────────────
x = np.arange(len(CATS_ORDERED)); width = 0.25
fig, (ax_acc, ax_cost) = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
for i, p in enumerate(PARADIGMS):
    accs = [per_type[c][p]["correct"] / per_type[c][p]["total"] * 100 for c in CATS_ORDERED]
    costs = [per_type[c][p]["cost"] / per_type[c][p]["total"] * 100 for c in CATS_ORDERED]
    ax_acc.bar(x + (i - 1) * width, accs, width, label=p, color=COLORS[p], alpha=0.85)
    ax_cost.bar(x + (i - 1) * width, costs, width, label=p, color=COLORS[p], alpha=0.85)
for j, cat in enumerate(CATS_ORDERED):
    winner = ROUTING_TABLE[cat]; i = PARADIGMS.index(winner)
    d = per_type[cat][winner]; acc = d["correct"] / d["total"] * 100
    ax_acc.annotate("*", xy=(j + (i - 1) * width, acc + 1.5), ha="center", fontsize=11, fontweight="bold")
ax_acc.set_ylabel("Correctness (%)")
ax_acc.set_title("Corpus 2 (Nestlé) — Per-type Correctness and Cost, v2 (gpt-5.1)\n(* = router selection)",
                 fontsize=10.5, fontweight="bold")
ax_acc.legend(fontsize=9); ax_acc.set_ylim(0, 115); ax_acc.grid(axis="y", alpha=0.3)
ax_cost.set_ylabel("Avg cost per query (cents)"); ax_cost.set_xticks(x)
ax_cost.set_xticklabels([CAT_LABELS[c] for c in CATS_ORDERED], rotation=30, ha="right", fontsize=9)
ax_cost.legend(fontsize=9); ax_cost.grid(axis="y", alpha=0.3)
plt.tight_layout(); plt.savefig("results/cost_per_type_corpus2.png", dpi=150); plt.close()
print("Saved -> results/cost_per_type_corpus2.png")

# ── numbers ───────────────────────────────────────────────────────────────────
output = {
    "corpus": "corpus2 (Nestlé)", "model": "gpt-5.1", "benchmark": "test_questions_corpus2_v2.json",
    "pricing": {"prompt_per_1k": 0.00125, "completion_per_1k": 0.01},
    "overall": {label: {"correct": s["correct"], "accuracy_pct": round(s["accuracy"] * 100, 1),
                        "avg_cost_usd": round(s["avg_cost"], 5), "avg_latency_s": round(s["avg_lat"], 1)}
                for label, s in stats.items()},
    "routing_table": ROUTING_TABLE,
    "per_type": {cat: {p: {"n": per_type[cat][p]["total"], "correct": per_type[cat][p]["correct"],
                           "accuracy_pct": round(per_type[cat][p]["correct"] / per_type[cat][p]["total"] * 100, 1),
                           "avg_cost_usd": round(per_type[cat][p]["cost"] / per_type[cat][p]["total"], 5),
                           "avg_latency_s": round(per_type[cat][p]["lat"] / per_type[cat][p]["total"], 1)}
                       for p in PARADIGMS} for cat in CATS_ORDERED},
}
with open("results/cost_analysis_numbers_corpus2.json", "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2)
print("Saved -> results/cost_analysis_numbers_corpus2.json")

print("\n=== Router vs always-PageIndex (corpus 2) ===")
pi, ro = stats["PageIndex"], stats["Router"]
cost_saving = (pi["avg_cost"] - ro["avg_cost"]) / pi["avg_cost"] * 100 if pi["avg_cost"] else 0
lat_saving = (pi["avg_lat"] - ro["avg_lat"]) / pi["avg_lat"] * 100 if pi["avg_lat"] else 0
acc_gain = (ro["accuracy"] - pi["accuracy"]) * 100
print(f"  PageIndex:  {pi['correct']}/{pi['total']}  ${pi['avg_cost']:.5f}/q  {pi['avg_lat']:.1f}s")
print(f"  Router:     {ro['correct']}/{ro['total']}  ${ro['avg_cost']:.5f}/q  {ro['avg_lat']:.1f}s")
print(f"  Delta:      +{acc_gain:.1f}pp accuracy  {-cost_saving:+.0f}% cost  {-lat_saving:+.0f}% latency")
