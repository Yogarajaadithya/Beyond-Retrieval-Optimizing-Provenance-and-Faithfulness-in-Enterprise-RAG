"""
_cost_analysis.py

Recommendation 6 — Cost analysis: does the accuracy gain justify the latency/cost penalty?

Produces:
  results/cost_accuracy_pareto.png   — main Pareto plot (accuracy vs cost, 4 points)
  results/cost_latency_pareto.png    — accuracy vs latency
  results/cost_per_type.png          — per-type cost-efficiency grouped bar chart
  results/cost_analysis_numbers.json — all computed numbers (machine-readable)
"""

import json, os
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

os.makedirs("results", exist_ok=True)

# ── load data ─────────────────────────────────────────────────────────────────
with open("data/test_set/_routing_eval_v2_results.json", encoding="utf-8") as f:
    v2 = json.load(f)

PARADIGMS   = ["Normal", "Graph", "PageIndex"]
COLORS      = {"Normal": "#2196F3", "Graph": "#4CAF50", "PageIndex": "#FF9800", "Router": "#9C27B0"}
MARKERS     = {"Normal": "o",       "Graph": "s",       "PageIndex": "^",       "Router": "*"}

CATS_ORDERED = [
    "local_fact", "relational", "multi_hop_synthesis", "cross_doc_disambiguation",
    "numeric_enumeration", "negation_scope", "procedural_obligation",
    "definitional", "unanswerable",
]
CAT_LABELS = {
    "local_fact":              "Local fact",
    "relational":              "Relational",
    "multi_hop_synthesis":     "Multi-hop",
    "cross_doc_disambiguation":"Cross-doc",
    "numeric_enumeration":     "Numeric",
    "negation_scope":          "Negation",
    "procedural_obligation":   "Procedural",
    "definitional":            "Definitional",
    "unanswerable":            "Unanswerable",
}

# ── aggregate per mode and per type ──────────────────────────────────────────
overall = {p: {"correct": 0, "total": 0, "cost": 0.0, "lat": 0.0} for p in PARADIGMS}
per_type = defaultdict(lambda: {p: {"correct": 0, "total": 0, "cost": 0.0, "lat": 0.0}
                                for p in PARADIGMS})

for r in v2:
    par = r["paradigm"]
    cat = r["category"]
    cost = (r["prompt_tokens"] or 0) * 0.005 / 1000 + \
           (r["completion_tokens"] or 0) * 0.015 / 1000
    lat  = r["latency_s"]

    for d in [overall[par], per_type[cat][par]]:
        d["total"]  += 1
        d["cost"]   += cost
        d["lat"]    += lat
        if r["correctness"] == "CORRECT":
            d["correct"] += 1

# per-query averages
stats = {}
for p in PARADIGMS:
    d = overall[p]
    n = d["total"]
    stats[p] = {
        "accuracy": d["correct"] / n,
        "avg_cost": d["cost"] / n,
        "avg_lat":  d["lat"]  / n,
        "correct":  d["correct"],
    }

# ── compute router projection ─────────────────────────────────────────────────
# Routing table: pick best-accuracy mode per type (ties go to Graph = cheapest)
ROUTING_TABLE = {}
for cat in CATS_ORDERED:
    best_par, best_acc = "Graph", -1
    for p in PARADIGMS:
        d = per_type[cat][p]
        acc = d["correct"] / d["total"] if d["total"] else 0
        if acc > best_acc:
            best_acc, best_par = acc, p
    ROUTING_TABLE[cat] = best_par

router_correct = 0
router_cost    = 0.0
router_lat     = 0.0
router_total   = 0
for cat in CATS_ORDERED:
    p = ROUTING_TABLE[cat]
    d = per_type[cat][p]
    n = d["total"]
    router_correct += d["correct"]
    router_cost    += d["cost"]
    router_lat     += d["lat"]
    router_total   += n

stats["Router"] = {
    "accuracy": router_correct / router_total,
    "avg_cost": router_cost    / router_total,
    "avg_lat":  router_lat     / router_total,
    "correct":  router_correct,
}

print("=== Overall stats ===")
for label, s in stats.items():
    print(f"  {label:10} acc={s['correct']}/{router_total if label=='Router' else overall.get(label,{}).get('total',100)}  "
          f"cost=${s['avg_cost']:.4f}  lat={s['avg_lat']:.1f}s")

print("\n=== Routing table ===")
for cat, p in ROUTING_TABLE.items():
    d = per_type[cat][p]
    n = d["total"]
    print(f"  {cat:30} -> {p:10} ({d['correct']}/{n})")


# ── Plot 1: Accuracy vs Cost (Pareto) ────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 5))

for label, s in stats.items():
    ax.scatter(s["accuracy"] * 100, s["avg_cost"] * 100,
               color=COLORS[label], marker=MARKERS[label],
               s=220 if label == "Router" else 160,
               zorder=5, label=label)
    offset = {"Normal": (-6, 5), "Graph": (4, 5), "PageIndex": (4, -10), "Router": (4, 5)}
    ox, oy = offset[label]
    ax.annotate(
        f"{label}\n({s['correct']}/100, ${s['avg_cost']:.3f})",
        xy=(s["accuracy"] * 100, s["avg_cost"] * 100),
        xytext=(s["accuracy"] * 100 + ox * 0.3, s["avg_cost"] * 100 + oy * 0.001),
        fontsize=8.5, ha="left",
    )

# Pareto frontier annotation
ax.annotate("", xy=(95, stats["Router"]["avg_cost"] * 100),
            xytext=(91, stats["PageIndex"]["avg_cost"] * 100),
            arrowprops=dict(arrowstyle="->", color="purple", lw=1.5))
ax.text(92, (stats["Router"]["avg_cost"] + stats["PageIndex"]["avg_cost"]) / 2 * 100,
        " +4 pts\n -44% cost", fontsize=8, color="purple", va="center")

ax.set_xlabel("Correctness (%)", fontsize=11)
ax.set_ylabel("Average cost per query (cents)", fontsize=11)
ax.set_title("Accuracy vs Cost — v2 Benchmark (100 questions x 3 modes)", fontsize=11, fontweight="bold")
ax.legend(loc="upper left", fontsize=9)
ax.grid(True, alpha=0.3)
ax.set_xlim(60, 100)

plt.tight_layout()
plt.savefig("results/cost_accuracy_pareto.png", dpi=150)
plt.close()
print("\nSaved -> results/cost_accuracy_pareto.png")


# ── Plot 2: Accuracy vs Latency ───────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 5))

for label, s in stats.items():
    ax.scatter(s["accuracy"] * 100, s["avg_lat"],
               color=COLORS[label], marker=MARKERS[label],
               s=220 if label == "Router" else 160,
               zorder=5, label=label)
    offset = {"Normal": (-3, 1), "Graph": (0.5, 1), "PageIndex": (0.5, -1.5), "Router": (0.5, 1)}
    ox, oy = offset[label]
    ax.annotate(
        f"{label}\n({s['correct']}/100, {s['avg_lat']:.1f}s)",
        xy=(s["accuracy"] * 100, s["avg_lat"]),
        xytext=(s["accuracy"] * 100 + ox, s["avg_lat"] + oy),
        fontsize=8.5,
    )

ax.set_xlabel("Correctness (%)", fontsize=11)
ax.set_ylabel("Average latency per query (seconds)", fontsize=11)
ax.set_title("Accuracy vs Latency — v2 Benchmark", fontsize=11, fontweight="bold")
ax.legend(loc="upper left", fontsize=9)
ax.grid(True, alpha=0.3)
ax.set_xlim(60, 100)

# annotate worst-case PageIndex latency
ax.axhline(126, color=COLORS["PageIndex"], linestyle="--", alpha=0.5, lw=1)
ax.text(62, 127, "PageIndex worst-case: 126s", color=COLORS["PageIndex"], fontsize=8)

plt.tight_layout()
plt.savefig("results/cost_latency_pareto.png", dpi=150)
plt.close()
print("Saved -> results/cost_latency_pareto.png")


# ── Plot 3: Per-type accuracy vs cost (grouped bars) ─────────────────────────
cats_show = CATS_ORDERED
x = np.arange(len(cats_show))
width = 0.25

fig, (ax_acc, ax_cost) = plt.subplots(2, 1, figsize=(12, 8), sharex=True)

for i, p in enumerate(PARADIGMS):
    accs  = [per_type[c][p]["correct"] / per_type[c][p]["total"] * 100 for c in cats_show]
    costs = [per_type[c][p]["cost"]    / per_type[c][p]["total"] * 100 for c in cats_show]  # cents
    bars_acc  = ax_acc.bar(x + (i - 1) * width, accs,  width, label=p, color=COLORS[p], alpha=0.85)
    bars_cost = ax_cost.bar(x + (i - 1) * width, costs, width, label=p, color=COLORS[p], alpha=0.85)

# Overlay router winner marker on accuracy bars
for j, cat in enumerate(cats_show):
    winner = ROUTING_TABLE[cat]
    i = PARADIGMS.index(winner)
    d = per_type[cat][winner]
    acc = d["correct"] / d["total"] * 100
    ax_acc.annotate("*", xy=(j + (i - 1) * width, acc + 1.5),
                    ha="center", fontsize=11, color="black", fontweight="bold")

ax_acc.set_ylabel("Correctness (%)", fontsize=10)
ax_acc.set_title("Per-type Correctness and Cost — v2 Benchmark\n(* = router selection for that type)",
                  fontsize=11, fontweight="bold")
ax_acc.legend(fontsize=9)
ax_acc.set_ylim(0, 115)
ax_acc.grid(axis="y", alpha=0.3)

ax_cost.set_ylabel("Avg cost per query (cents)", fontsize=10)
ax_cost.set_xticks(x)
ax_cost.set_xticklabels([CAT_LABELS[c] for c in cats_show], rotation=30, ha="right", fontsize=9)
ax_cost.legend(fontsize=9)
ax_cost.grid(axis="y", alpha=0.3)

plt.tight_layout()
plt.savefig("results/cost_per_type.png", dpi=150)
plt.close()
print("Saved -> results/cost_per_type.png")


# ── Save numbers ──────────────────────────────────────────────────────────────
output = {
    "overall": {label: {
        "correct": s["correct"],
        "accuracy_pct": round(s["accuracy"] * 100, 1),
        "avg_cost_usd": round(s["avg_cost"], 4),
        "avg_latency_s": round(s["avg_lat"], 1),
    } for label, s in stats.items()},
    "routing_table": ROUTING_TABLE,
    "per_type": {
        cat: {p: {
            "n": per_type[cat][p]["total"],
            "correct": per_type[cat][p]["correct"],
            "accuracy_pct": round(per_type[cat][p]["correct"] / per_type[cat][p]["total"] * 100, 1),
            "avg_cost_usd": round(per_type[cat][p]["cost"] / per_type[cat][p]["total"], 4),
            "avg_latency_s": round(per_type[cat][p]["lat"] / per_type[cat][p]["total"], 1),
        } for p in PARADIGMS}
        for cat in CATS_ORDERED
    },
}

with open("results/cost_analysis_numbers.json", "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2)
print("Saved -> results/cost_analysis_numbers.json")

print("\n=== Router vs always-PageIndex ===")
pi = stats["PageIndex"]
ro = stats["Router"]
cost_saving = (pi["avg_cost"] - ro["avg_cost"]) / pi["avg_cost"] * 100
lat_saving  = (pi["avg_lat"]  - ro["avg_lat"])  / pi["avg_lat"]  * 100
acc_gain    = (ro["accuracy"] - pi["accuracy"]) * 100
print(f"  PageIndex:  {pi['correct']}/100  ${pi['avg_cost']:.4f}/q  {pi['avg_lat']:.1f}s")
print(f"  Router:     {ro['correct']}/100  ${ro['avg_cost']:.4f}/q  {ro['avg_lat']:.1f}s")
print(f"  Delta:      +{acc_gain:.1f}pp accuracy  -{cost_saving:.0f}% cost  -{lat_saving:.0f}% latency")
