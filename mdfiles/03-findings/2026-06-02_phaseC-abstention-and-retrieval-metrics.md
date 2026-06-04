---
name: 2026-06-02-phaseC-abstention-and-retrieval-metrics
description: Phase C — close the Phase A unanswerable cost with prompt-hardened clean abstention + a robust detector, and add a DETERMINISTIC retrieval@k metric (noise-free, bypasses GPT-5.4 generation variance). Headline rigor result — Phase A lifts Graph RAG Hit@5 71.4%→92.3% (multi_hop 65→100%, ambiguous 40→90%), a fully reproducible number.
metadata:
  type: finding
---

# Finding: Phase C — Clean Abstention + a Deterministic Retrieval Metric ✅

**Date**: 2026-06-02 (same session as [[2026-06-02_phaseA-multichannel-retrieval-graphrag|Phase A]])
**Why**: Phase A's recall gain traded **unanswerable 8→3** (the recall-vs-abstention tradeoff) and the [[2026-06-02_phaseA-multichannel-retrieval-graphrag|nondeterminism finding]] showed single-run correctness is noisy. Phase C closes the abstention cost and adds a **noise-free** retrieval metric so the thesis can lead with a reproducible number.
**Database**: `thesis-mdv2` (unchanged). Fully vectorless. No re-ingestion.

---

## Headline 1 (the rigor metric) — deterministic retrieval@k: 71.4% → 92.3%

Graph RAG **retrieval** (Lucene BM25 + GDS Personalized PageRank + RRF) is **fully deterministic** — unlike generation. So Hit@k / MRR against the test set's ground-truth source pages is a **noise-free, perfectly reproducible** measure of whether Phase A surfaces the right evidence. This is the number the thesis should foreground, alongside the (noisy) correctness eval. Computed by [`_retrieval_at_k.py`](../../_retrieval_at_k.py) on the 91 answerable questions (`top_k=5`), comparing **entity-only** retrieval (`use_chunk_direct=False, use_chunk_ppr=False` ≈ the pre-Phase-A path) vs **full Phase A**:

| Hit@5 | entity-only | **Phase A** | Δ |
|---|---:|---:|---:|
| **Overall** | 71.4 % (65/91) | **92.3 % (84/91)** | **+20.9 pp** |
| factual | 68 % | **84 %** | +16 |
| relational | 90 % | **97 %** | +7 |
| multi_hop | 65 % | **100 %** | **+35** |
| ambiguous | 40 % | **90 %** | **+50** |
| **MRR** | 0.583 | **0.761** | +0.178 |

**Phase A retrieval is near-ceiling (92 %)** and the gains are largest exactly on the hard question types (multi_hop 65→100 %, ambiguous 40→90 %) — the chunk-direct + chunk-in-PPR channels surface the ground-truth page where the entity-only path could not. Raw: [`data/test_set/_retrieval_at_k.json`](../../data/test_set/_retrieval_at_k.json).

### The decomposition this unlocks (thesis-valuable)

Putting deterministic retrieval next to correctness separates two axes the noisy correctness number conflated:

| | entity-only | Phase A / C |
|---|---:|---:|
| **Retrieval** Hit@5 (deterministic, reproducible) | 71 % | **92 %** |
| **Correctness** answerable (noisy) | ~44 %¹ | ~65 %¹ |

¹ correct ÷ 91 answerable; generation-noisy. entity-only ≈ baseline answerable (40/91); Phase C answerable 59/91.

The right page is now retrieved 92 % of the time, but answerable correctness is ~65 % — so **the residual gap is generation/synthesis, not retrieval**. Most strikingly, **multi_hop retrieval is 100 % yet multi_hop correctness is 11/20 = 55 %**: the model gets all the right pages and still fails to synthesize the multi-step answer. This precisely scopes what's left: retrieval for the lexically/structurally-reachable set is essentially solved; the frontier is (a) multi-step synthesis (a generation/reasoning limit) and (b) the prose rules that are *not* lexically/structurally reachable at all (the [[Body-Text-Rule-Limitation|F3-untagged]] set → **Phase B**).

---

## Headline 2 (the abstention recovery) — unanswerable 3 → 9/9, total correctness 63 → 68

Re-eval with C1+C2 (`_graph_phaseC_results.json`): **68 CORRECT / 9 PARTIAL / 23 INCORRECT**. The full program arc is now **baseline 48 → Phase A core 54 → +floor 63 → Phase C 68 (+20 over baseline)**.

| Metric | floor (pre-Phase-C) | **Phase C** |
|---|---:|---:|
| Correct | 63 | **68** |
| **Unanswerable** | 3/9 | **9/9** (perfect) |
| Citation GREEN | 81 % | **87 %** |
| Citation RED | 3 % | **1 %** |

Per category: factual 24, relational 17, multi_hop 11, ambiguous 7, **unanswerable 9/9**.

**Clean win, decomposed honestly.** Phase C raised total abstentions to 32 (from 6), so I checked whether C1 over-refused: of the **23 answerable abstentions, only 1 is a genuine over-abstention** (TQ-082, ambiguous — floor had it CORRECT). The other **22 were already PARTIAL/INCORRECT in the floor run** — C1 converted hedgy/wrong answers into honest refusals (PARTIAL count fell 23→9). Net floor→Phase C: **+6 unanswerable recovered, −1 over-abstention = +5**. This sharpens Graph RAG into the **trustworthy-refusal paradigm**: perfect unanswerable abstention, highest faithfulness of the whole program (GREEN 87 % / RED **1 %**), trading borderline partials for clean "I don't know" — faithfulness-first, the thesis's value.

> **Methodology caveat for the cross-paradigm table**: C1 hardened *only Graph RAG's* prompt. A clean Graph-vs-Normal-vs-PageIndex re-benchmark must apply the same abstention prompt to all three (or report Graph's abstention discipline as a deliberate, declared paradigm-specific enhancement). And per the [[2026-06-02_phaseA-multichannel-retrieval-graphrag|nondeterminism finding]], the correctness figures still carry generation noise — the deterministic Hit@5 (Headline 1) is the number to lead with.

The Phase A unanswerable cost had two causes (per the [[2026-06-02_phaseA-multichannel-retrieval-graphrag|flip verification]]): the model **narrating a topically-adjacent fact before refusing**, and the abstention **detector mislabeling honest refusals**. Phase C fixes both:

- **C1 (behavior)** — hardened the Graph RAG system prompt ([`src/graph_rag/pipeline.py`](../../src/graph_rag/pipeline.py)): *first decide whether the sources contain the **specific** fact asked; if not, reply with only the exact refusal sentence and nothing else — do not narrate adjacent facts.* Smoke-verified: all 5 regressed unanswerable questions (TQ-093/094/096/098/100) now emit a clean one-line refusal; answerable questions (TQ-001/011/031/074) still answer fully — the prompt threads the needle without re-introducing over-abstention.
- **C2 (measurement)** — hardened `detect_abstain()` ([`_run_graph_eval_phaseA.py`](../../_run_graph_eval_phaseA.py)): markdown-strip before matching (the `**not state` case that defeated TQ-094) + treat the canonical refusal sentence appearing **anywhere** as abstention (the lead-with-adjacent case TQ-096/100). Measurement-only; documented separately from C1 so the real-behavior vs measurement-fix split stays honest.

---

## Why this stays vectorless

C1 is a prompt change, C2 is an eval-harness change, C3 is a deterministic BM25/PPR/RRF metric. No embeddings anywhere. The [[Graph-RAG-Paradigm|vectorless invariant]] holds.

## What's next

- **Phase B** (new DB `thesis-mdv3`): ingestion-time claim/compliance-tuple extraction for the prose rules retrieval *can't* reach (the residual F3-untagged + cross-doc synthesis). The retrieval@k decomposition shows this is where the remaining ceiling is — *not* in the lexically-reachable set, which is now at 92 %.
- A confidence/abstention **gate** (deterministic retrieval-confidence signal forcing abstention) was scoped but proved **unnecessary**: C1's prompt hardening recovered clean abstention without a forced gate, so it was not built (simplicity-first; a forced gate also risked the answerable recall just won).

## Related

- [[2026-06-02_phaseA-multichannel-retrieval-graphrag]] — Phase A, the result Phase C completes
- [[Graph-RAG-Phase-A-Multi-Channel-Retrieval]] — the retrieval mechanism C3 measures
- [[Body-Text-Rule-Limitation]] — the residual ceiling Phase B targets
- [[2026-06-01_full_100q_evaluation_report]] — the 48/100 baseline

## Artifacts

- Deterministic retrieval metric: [`_retrieval_at_k.py`](../../_retrieval_at_k.py) → [`data/test_set/_retrieval_at_k.json`](../../data/test_set/_retrieval_at_k.json)
- Prompt hardening: [`src/graph_rag/pipeline.py`](../../src/graph_rag/pipeline.py) `SYSTEM_PROMPT`
- Detector fix: [`_run_graph_eval_phaseA.py`](../../_run_graph_eval_phaseA.py) `detect_abstain`
- Phase C correctness run: [`data/test_set/_graph_phaseC_results.json`](../../data/test_set/_graph_phaseC_results.json)
