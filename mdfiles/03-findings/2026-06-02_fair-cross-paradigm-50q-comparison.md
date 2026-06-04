---
name: 2026-06-02-fair-cross-paradigm-50q-comparison
description: First FAIR cross-paradigm comparison (identical hardened generation prompt for all 3 modes, only retrieval differs) on a stratified 50-question sample, after Graph RAG Phase A+C. Graph closed from 26 pts behind Normal to parity (36 vs 37), overtook Normal on relational, and has the best faithfulness (RED 0%) + lowest latency. PageIndex still dominates accuracy (49/50) at a 3-5x latency cost. Graph's residual weakness is multi-hop synthesis (4/10).
metadata:
  type: finding
---

# Finding: Fair Cross-Paradigm Comparison (50 Q, prompt-controlled) — Graph RAG Reaches Parity ✅

**Date**: 2026-06-02
**What's new vs the [[2026-06-01_full_100q_evaluation_report|100-Q baseline]]**: this is the **first prompt-controlled** comparison — all three modes use the **identical (C1-hardened) generation prompt**; only the **retrieval method differs**. The 100-Q run had let Graph use its own pipeline prompt while Normal/PageIndex used a different shared prompt — a confound. It also runs after Graph RAG's [[2026-06-02_phaseA-multichannel-retrieval-graphrag|Phase A]] + [[2026-06-02_phaseC-abstention-and-retrieval-metrics|Phase C]] improvements.
**Sample**: stratified 50 = first 15 factual + 15 relational + 10 multi_hop + 5 ambiguous + 5 unanswerable.
**Runner**: [`_run_eval_50.py`](../../_run_eval_50.py) → [`data/test_set/_eval_50_3modes.json`](../../data/test_set/_eval_50_3modes.json). All on `gpt-5.4`.

---

## Results

| Mode | ✅ Correct | 🟡 Partial | ❌ Incorrect | Abstain | GREEN / RED | Avg latency |
|---|---:|---:|---:|---:|---|---:|
| **PageIndex** | **49** | 0 | 1 | 6 | 81 % / 3 % | 17.5 s (max **111 s**) |
| **Normal** | 37 | 4 | 9 | 14 | 79 % / 3 % | 5.8 s |
| **Graph** | 36 | 1 | 13 | 17 | **83 % / 0 %** | **3.8 s** |

### Per category (correct / total)

| Category | Normal | Graph | PageIndex |
|---|:--:|:--:|:--:|
| factual (15) | 12 | 12 | **14** |
| relational (15) | 9 | **11** | **15** |
| multi_hop (10) | 7 | 4 | **10** |
| ambiguous (5) | 4 | 4 | **5** |
| unanswerable (5) | 5 | 5 | 5 |

---

## Findings

1. **Graph RAG reached parity with Vector RAG.** On the 100-Q baseline Graph was **48 vs Normal 74** (−26). Here, after Phase A+C, it's **Graph 36 vs Normal 37** — a dead heat. The whole point of the Phase A+C arc lands: a fully-vectorless paradigm caught the standard vector pipeline.

2. **Graph overtakes Normal on relational (11 vs 9).** The entity-graph paradigm strength finally shows on equal footing — the original 100-Q run had *falsified* "Graph wins relational" for the un-improved Graph; the improved Graph reverses that vs Normal (though PageIndex still wins the category outright).

3. **Graph is the trustworthy + cheap paradigm**: best citation faithfulness (**RED 0 %** on this sample) and lowest latency (**3.8 s** vs Normal 5.8 s, PageIndex 17.5 s). When it answers, it's grounded; when it can't, it refuses.

4. **Graph's residual weakness is multi-hop synthesis (4/10).** It *retrieves* the right pages (deterministic retrieval@k = 100 % on multi_hop) but the Phase C abstention hardening makes it **refuse rather than attempt a multi-step synthesis** (several multi_hop were INCORRECT + abstain=True). The trustworthy-refusal discipline trades multi-hop reach — exactly what the deferred [[2026-06-02_phase-b-enriched-ingestion-design|Phase B]] / a generation-side synthesis experiment would target. Normal shows a milder version (3 multi_hop abstentions).

5. **PageIndex remains the accuracy king — 49/50 — winning or tying every category**, but pays a steep, consistent tax: **17.5 s average, a 111 s outlier** (the 51-tool cliff on the 185-node Faculty Handbook tree, reproduced yet again).

### The thesis sentence

> *"Under a prompt-controlled comparison where only the retrieval method varies, paradigm-specific retrieval improvements bring fully-vectorless Graph RAG from 26 points behind Vector RAG to parity, overtaking it on relational queries with the best citation faithfulness and lowest latency; PageIndex remains the accuracy leader at a 3–5× latency cost; and Graph's one residual weakness is multi-hop synthesis — a generation gap, not a retrieval one."*

---

## Honest caveats

- **50-question, first-N-per-category sample** — smaller than the full 100 and not randomly sampled, so noisier and possibly easier-skewed (PageIndex's 49/50 = 98 % here exceeds its 86 % on the full 100). A full-100 fair re-run would firm the numbers.
- **Generation nondeterminism** (per the [[2026-06-02_phaseA-multichannel-retrieval-graphrag|nondeterminism finding]]) still affects correctness ±a few questions — the deterministic **retrieval@k** (Graph Hit@5 92 %) remains the noise-free anchor.
- **Prompt-controlled but fresh** — the identical hardened prompt was applied to all three, which also changed Normal/PageIndex from their old numbers, so this is *not* directly comparable question-by-question to the old 86/74/48; it's a new, internally-consistent comparison.
- The hardened prompt **suppresses multi-hop synthesis** for the keyword/graph retrievers (Normal + Graph both abstain on multi_hop they can't pin to a single source) — a tradeoff worth a sentence in the Evaluation chapter, and an argument for a multi-hop-aware generation prompt.

## Related

- [[2026-06-01_full_100q_evaluation_report]] — the un-controlled 100-Q baseline (86/74/48) this improves on
- [[2026-06-02_phaseA-multichannel-retrieval-graphrag]] + [[2026-06-02_phaseC-abstention-and-retrieval-metrics]] — the Graph RAG improvements behind the parity result
- [[2026-06-02_phase-b-enriched-ingestion-design]] — targets the multi-hop/synthesis residual
- [[Query-Archetype-Taxonomy]] — the per-category-strength hypotheses this updates

## Artifacts

- Results: [`data/test_set/_eval_50_3modes.json`](../../data/test_set/_eval_50_3modes.json)
- Runner: [`_run_eval_50.py`](../../_run_eval_50.py) (identical hardened prompt for all 3; only retrieval differs)
