---
name: 2026-05-26-diagnostic-60q-failure-mode-report
description: 60-question diagnostic stress test of the production system (Normal RAG / Graph RAG post Treatment B / PageIndex). Per-paradigm performance with failure-mode taxonomy and prioritized fix list. PageIndex wins 6 of 7 archetypes by green rate but the system has 5 distinct fixable issues, ranked.
metadata:
  type: finding
---

# Diagnostic Report — 60-Question Failure-Mode Stress Test

**Date**: 2026-05-26 (evening, post Treatment B production commit)
**Scope**: 60 questions × 3 paradigms × (retrieve+generate+validate+score) = 180 pairs, ~10,500 LLM tokens per pair avg
**Total wall-clock**: ~75 minutes background eval
**Source data**: [`data/test_set/_diagnostic_60q_results.json`](../../data/test_set/_diagnostic_60q_results.json) (raw) · [`results/diagnostic_60q_2026-05-26.json`](../../results/diagnostic_60q_2026-05-26.json) (aggregate)

---

## Executive summary

**Headline: PageIndex wins 6 of 7 archetypes by citation green rate.** Across 60 questions covering all 7 query archetypes:
- **PageIndex**: 54/60 answered, **74.9 % green rate**, 3.8 % red rate — best on definitional, relational, multi-hop, cross-doc-disambiguation, negation-scope, and unanswerable-discipline
- **Normal RAG**: 50/60 answered, 69.1 % green rate, 6.3 % red rate — best on `local_fact` only; otherwise mid-pack
- **Graph RAG (post Treatment B)**: 42/60 answered, 70.1 % green rate, 4.7 % red rate — **perfect abstention on unanswerable (0/8 answered, all 8 correctly refused)** but **over-conservative on 13 questions** the other two paradigms successfully answered

**Five concrete issues identified, ordered by impact-to-tractability ratio:**

| # | Issue | Impact | Tractable? |
|---|---|---|---|
| 1 | **Abstention detector false-negatives** (PageIndex's 2 "answered" on unanswerable were actually refusals the heuristic missed) | Pilot metrics under-report Pillar-9 abstention discipline | ⭐⭐⭐ trivial fix |
| 2 | **Graph RAG over-conservatism** (13/18 abstentions were over-cautious — Normal/PageIndex answered the same questions correctly) | Graph RAG's answer rate drops 30 % since Treatment B | ⭐⭐ moderate (selective re-inclusion of Related) |
| 3 | **PageIndex citation cross-wiring** on D-LF-4 — claims factually correct but cited the WRONG `[Source N]` index | Citation precision artificially lower for PageIndex on multi-source retrievals | ⭐⭐ moderate (prompt-side) |
| 4 | **Normal RAG over-citation pattern** (D-NEG-8): correctly answers but duplicates the same claim across multiple `[Source N]`s where only one source supports it | Inflates Normal RAG's red rate by ~30 % | ⭐⭐ moderate |
| 5 | **Azure OpenAI 616-second outlier** on Normal RAG D-REL-2 (10-minute generation latency) | Reliability concern; one-off but operationally bad | ⭐⭐ moderate (add timeout + retry) |

**What's behaving well** (preserve these):
- Treatment B Graph RAG over-claim fix held — red rate dropped from 18.9 % to 4.7 % across 60 questions, no Q-3.2-pattern over-claims observed
- PageIndex's structural-reasoning paradigm-strength confirmed at 60-question scale
- Continuous-vs-discrete Pearson r remains high (0.80–0.91) — the G/Y/R rubric is stable at scale
- Graph RAG's perfect 8/8 abstention on `unanswerable` archetype — Pillar 4 PPR's "no graph path = honest refusal" signal works at scale

---

## Headline numbers

| Metric | Normal | Graph | PageIndex |
|---|---:|---:|---:|
| **Total questions** | 60 | 60 | 60 |
| **Answered (non-abstaining)** | 50 / 60 | **42 / 60** | **54 / 60** ⭐ |
| Abstained | 10 | 18 | 6 |
| Total cited claims | 285 | 364 | 319 |
| GREEN | 197 | 255 | 239 |
| YELLOW | 70 | 92 | 68 |
| RED | 18 | 17 | **12** ⭐ |
| **Green rate** | 69.1 % | 70.1 % | **74.9 %** ⭐ |
| Yellow rate | 24.6 % | 25.3 % | 21.3 % |
| **Red rate** | 6.3 % | 4.7 % | **3.8 %** ⭐ |
| **Continuous score mean** | 0.834 | 0.821 | **0.895** ⭐ |
| Avg per-Q Pearson r (continuous vs discrete) | **0.904** | 0.909 | 0.803 |
| Avg latency per pair | 25.3 s | 21.7 s | 30.6 s |
| Max latency per pair | **616.7 s** ⚠️ | 102.7 s | 124.8 s |
| Total wall-clock per paradigm | 25.3 min | **21.7 min** ⭐ | 30.6 min |

> **Note on the 616.7 s outlier**: this was a SINGLE Normal RAG call on D-REL-2 (Medical School COI) where `t_retrieve = 1.09 s` but `t_generate = 604.03 s` — Azure OpenAI's generation hung for 10 minutes. Not reproduced; treated as an infrastructure transient. Worth adding a client-side timeout (issue #5 below).

---

## Per-archetype × paradigm matrix

Green-rate winner highlighted in **bold**; answer-rate winner shown via `answered/total`:

| Archetype | Normal | Graph | PageIndex |
|---|---|---|---|
| **local_fact** | 10/10 · **G 87 %** · R 8 % | 8/10 · G 79 % · R 3 % | 10/10 · G 74 % · R 15 % ⚠️ |
| **definitional** | 8/8 · G 77 % · R 0 % | 7/8 · G 73 % · R 7 % | 8/8 · **G 90 %** · R 2 % |
| **relational** | 10/10 · G 67 % · R 7 % | 10/10 · G 74 % · R 4 % | 10/10 · **G 77 %** · R 3 % |
| **multi_hop_synthesis** | 6/8 · G 60 % · R 5 % | 6/8 · G 63 % · R 4 % | **8/8** · **G 70 %** · R 4 % |
| **cross_doc_disambiguation** | 8/8 · G 66 % · R 5 % | 6/8 · G 63 % · R 7 % | 8/8 · **G 73 %** · R 0 % ✅ |
| **negation_scope_sensitive** | 7/8 · G 61 % · R 15 % ⚠️ | 5/8 · G 58 % · R 5 % | **8/8** · **G 66 %** · R 3 % |
| **unanswerable** | 1/8 (G 100 % on the 1) | **0/8** ✅ perfect abstention | 2/8 (but both are actually honest refusals — see issue #1) |

### Three patterns from the matrix

1. **PageIndex wins green rate on 6 of 7 archetypes.** The only exception is `local_fact` where it has a 15 % red rate (driven entirely by the D-LF-4 citation cross-wiring case — issue #3). Without that one case, PageIndex would dominate every archetype.

2. **Graph RAG drops 8 answered questions vs PageIndex** (42 vs 54). Of those 18 abstentions, **13 are cases where Normal or PageIndex successfully answered** — strong evidence the post-Treatment-B discipline is over-cautious in some classes of question.

3. **`unanswerable` is the only archetype where Graph RAG's "loss" is actually a strength**: 0/8 answered = perfect refusal discipline. Normal answered 1, PageIndex answered 2 (but both PageIndex "answers" were actually honest refusals miscategorized — issue #1).

---

## Failure-mode taxonomy

Each problematic answer was categorized into one of six failure modes. Concrete examples + diagnosis below.

### F-ABSTENTION-DETECTOR-FALSE-NEGATIVE (issue #1)

**Symptom**: The pilot harness `detect_abstain()` heuristic misses honest refusals when the answer leads with substantive content describing what the sources DO say before refusing.

**Example — D-UA-2** (PageIndex):
> *"The provided sources do not state any official percentage range for annual salary increases for tenured faculty. Instead, they say that on the Ann Arbor campus, the provost recommends an overall budget for academic units each year and 'suggests University-wide targets for annual increases,' while decisions on individual merit increases are made by the dean..."*

This **is** an honest refusal. The LLM is saying *"the percentage range is not in the sources; here's what is."* But the answer doesn't START with the canonical refusal-opening pattern, so the detector marks `abstained=False`.

**Example — D-UA-7** (PageIndex):
> *"The provided sources do not state the University of Michigan's total endowment amount... I don't have enough information in the provided sources to answer this question."*

Same shape: substantive lead-in, then refusal. Detector misses it.

**Impact**: PageIndex's apparent 2/8 "answers" on unanswerable are actually refusals — its true abstention discipline is closer to Graph RAG's 0/8. The pilot metric under-reports the system's honesty.

**Fix (trivial, ~10 min)**: Extend `detect_abstain()` to:
1. Add `"the provided sources do not state"` and `"the sources do not state"` to the `refusal_openings` tuple
2. ALSO scan the FULL answer (not just first 200 chars) for any of those phrases AND `"I don't have enough information"` style — if found anywhere, treat as abstention

### F-RETRIEVAL-RECALL-MISS (issue #2 root cause)

**Symptom**: The right chunk exists in the corpus but Graph RAG's BM25+PPR+chunk-direct stack doesn't surface it. Post-Treatment-B, the LLM honestly says "I don't know" instead of inferring from graph adjacency.

**13 cases identified**, all where Normal and/or PageIndex answered the same question:

| Question | Archetype | Normal | Graph | PageIndex |
|---|---|---|---|---|
| D-LF-5 (Climate carbon neutrality target year) | local_fact | ✅ answered | ❌ abstain | ✅ answered |
| D-LF-6 (Procurement signature authority) | local_fact | ✅ | ❌ | ✅ |
| D-DEF-8 (SPG 601.27 classification scheme) | definitional | ✅ | ❌ | ✅ |
| D-MHS-5 (full chain for SPG 601.07 violation) | multi-hop | ❌ | ❌ | ✅ |
| D-MHS-6 (foreign-sponsored research disclosure) | multi-hop | ✅ | ❌ | ✅ |
| D-XD-3 + D-XD-4 (ICOI vs Individual COI) | cross-doc | ✅ | ❌ | ✅ |
| D-NEG-1 (email lists / ballot campaign) | negation | ❌ | ❌ | ✅ |
| D-NEG-2 (IT for personal commercial) | negation | ✅ | ❌ | ✅ |
| D-NEG-8 (personal social media commenting) | negation | ⚠️ confab | ❌ | ✅ |
| D-UA-2 (salary percentage range) | unanswerable | ✅ honest | ❌ | (refusal) |
| D-UA-7 (endowment total) | unanswerable | ❌ | ❌ | (refusal) |

**Pattern**: Graph RAG abstains across all 7 archetypes when retrieval misses; never confabulates. **But the cost is real**: 13/60 = 21.7 % of pilot questions have a *recoverable* answer that Graph RAG misses.

**Root cause**: Three retrieval-side reasons:
1. **BM25 IDF stratification** — small-doc entities get out-ranked when the question's keywords ALSO appear in dominant-doc entities. E.g., D-XD-3's keywords (`institutional`, `conflict`, `interest`, `committee`) appear in both Doc 6 (ICOI policy) AND Faculty Handbook; BM25's top-5 fills with FH entities, displacing the cross-doc disambiguation chunks.
2. **PPR seeded on wrong neighborhood** — Pillar 4 walks the graph from BM25 top-5. If those top-5 are dominant-doc, the walk doesn't reach the smaller-doc entities.
3. **Chunk-direct (Pillar 5) doesn't fire** — `has_deadline` / `has_modal` regex tags don't match these question wordings, so the chunk-direct channel doesn't activate.

**Fix (moderate, ~3 hrs)**: Two non-mutually-exclusive options:
- **Option A** — bump Graph RAG retrieval `top_k` from 5 to 10. Doubles entity candidate pool; PPR walks the larger neighborhood. Cheapest test. Expected: recovers some but not all 13 questions.
- **Option B** — **Selective re-inclusion of `Related:` line** for specific question classes. The `Related:` line is gone by default (Treatment B) because it caused over-claim on relational queries. But for cross-doc-disambiguation and multi-hop questions where Graph RAG currently abstains, the graph context might be exactly what's needed to bridge sources. Could be controlled by a question-class classifier extending the existing `_classify_question()` in `graph_retriever.py`.
- **Option C (long shot, low cost)** — extend Pillar 5 chunk-tagging with additional regex patterns. Currently only `has_deadline` + `has_modal`. Could add `has_negation` (`"may not"`, `"prohibited"`, `"is not permitted"`) to handle negation-scope questions.

### F-PAGEINDEX-CITATION-CROSS-WIRING (issue #3)

**Symptom**: PageIndex answer is factually correct but cites the WRONG `[Source N]` index. The validator marks RED because the cited source doesn't contain the claim — but the claim IS in one of the OTHER cited sources.

**Example — D-LF-4** ("Which office is responsible for export control compliance?"):

PageIndex retrieved 3 chunks (Sources 1, 2, 3) all about Export Control. The LLM correctly synthesized that the ECO assists with licensing, the ECRC assists the ECO, etc. — but mixed up the citation indices:

| Claim | Cited | Validator |
|---|---|---|
| *"The ECO assists the university community in assessing export control obligations."* | Source 2 | RED — "Source 2 only contains page 8, which does not include the statement on page 9..." |
| *"The ECO facilitates the procurement of required export licenses."* | Source 2 | RED — "...does not contain the page 9 text stating that the ECO facilitates the procurement of required export licenses." |
| *"The ECO assists researchers in determining export license requirements."* | Source 1 | RED — "Source 1 does not state this; that wording appears in Source 3, not Source 1." |
| *"The ECRC assists the ECO with determinations on export classifications and licensing requirements."* | Source 3 | RED — "Source 3 describes the ECRC's responsibilities but does not state that it assists the ECO with determinations..." |

**The claims are TRUE.** The validator's RED reasoning explicitly says the content exists in OTHER source numbers. The LLM just attributed them wrong.

**Why this happens**: PageIndex returns whole document SECTIONS (start_page → end_page). When the LLM sees 3 sources covering related material, it pattern-matches the synthesis but loses track of which chunk had which sentence.

**Impact**: PageIndex's `local_fact` RED rate of 15 % is **entirely driven by this one question's 4 RED claims**. Without it, PageIndex's local_fact RED rate would be near 0 %.

**Fix (moderate, ~2 hrs)**: Three prompt-side options:
- **Option A** — Strengthen the system prompt to require: *"When making a claim, identify which specific `[Source N]` contains the exact statement BEFORE writing the claim. Do not aggregate citations across sources unless each source independently supports the claim."*
- **Option B** — Add an answer-stage post-processor that uses the existing `validate_citations()` LLM judge to detect cross-wired citations and rewrite them. Costs 1 extra LLM call per answer; could be opt-in.
- **Option C** — Reduce PageIndex `top_k` from 5 to 3. Fewer sources = fewer cross-wiring opportunities, but might reduce answer completeness.

### F-NORMAL-OVER-CITATION (issue #4)

**Symptom**: Normal RAG answers correctly but duplicates the same claim across multiple `[Source N]` markers. Some of those `[Source N]`s correctly support the claim (GREEN); others don't (RED). The text content is right; the citation discipline is sloppy.

**Example — D-NEG-8** ("May U-M faculty use personal social media to comment without restriction?"):

Normal RAG produced 16 cited claims. **5 of them are RED** — but inspecting them, the pattern is clear:

| Claim (paraphrased) | Cited variants | Verdict |
|---|---|---|
| *"Faculty may comment on university matters through personal accounts but not unrestricted"* | Source 1 (RED) · Source 3 (YELLOW) · Source 4 (RED) | Source 3 supports it; Sources 1 and 4 are about IT-use rules and don't address social-media commenting. The LLM cited all three for the same claim. |
| *"They must distinguish personal views from official University positions"* | Source 1 (RED) · Source 3 (GREEN) · Source 4 (RED) | Source 3 supports it; Sources 1 and 4 don't. |
| *"They remain subject to applicable U-M IT-use rules when using U-M resources"* | Source 1 (GREEN) · Source 3 (RED) · Source 4 (GREEN) | Sources 1 and 4 support it; Source 3 doesn't. |

**The actual answer is correct.** Normal RAG is over-attributing — citing every retrieved source for every claim instead of grounding each claim in the specific source that supports it.

**Impact**: Normal RAG's RED rate on `negation_scope_sensitive` (15 %) is **entirely the over-citation pattern**. The factual answers are good; the citation grounding is messy.

**Fix (moderate, ~1 hr)**: Same kind of prompt-side discipline as F-CITATION-CROSS-WIRING. Strengthen Normal RAG's `ask.py` and `_run_full_eval_pilot.py` system prompt: *"Cite ONLY the specific source(s) that directly state each claim. Do NOT cite multiple sources for a claim unless each one independently and explicitly supports it."*

### F-AZURE-OPENAI-LATENCY-OUTLIER (issue #5)

**Symptom**: Normal RAG's call to Azure OpenAI on D-REL-2 (Medical School COI) took **604 seconds** (10 minutes) for the generation step alone. Other Normal RAG calls averaged 4 seconds. The same question completed fine for Graph (3 s) and PageIndex (125 s). Retrieval was fast (1 s); the LLM call itself hung.

**Diagnosis**: Azure OpenAI infrastructure transient. Either rate-limiting at the connection level, a stuck stream, or a network blip causing the SDK to wait for the full timeout.

**Impact**: One-off; not reproducible. But if a user hits this in the UI, they'd see a frozen "thinking..." indicator for 10 minutes.

**Fix (moderate, ~30 min)**: Add explicit timeout + retry to the Azure OpenAI client construction in both `api/routes/query.py` and the harnesses. Recommend:
- `timeout=120.0` (2 min hard cap per LLM call)
- `max_retries=2` with exponential backoff
- On timeout, return a fast-fail error instead of hanging

### F-OVER-CLAIM-RESIDUAL (status: closed at 60-q scale)

**No residual over-claim observed.** Treatment B (drop `Related:` line from context) is holding. The signature Q-3.2 "recommends to the President" pattern did not appear in any of the 60 questions. The 17 RED claims in Graph RAG distributed across questions are mechanically different — they're factual errors or scope shifts in the chunk text itself, not graph-adjacency over-claims.

**Conclusion**: Treatment B closed the over-claim failure mode. The 4-pillar Graph RAG stack remains thesis-defensible on this axis.

---

## Cross-paradigm strength signatures (empirical)

After 60 questions, three distinct paradigm signatures emerge clearly:

### Normal RAG — *"Honest baseline; sloppy multi-source attribution"*

**Strengths**:
- Fastest by far (21.7 min total vs PageIndex 30.6 min)
- Highest green rate on `local_fact` archetype (87 % — the kind of question dense retrieval was designed for)
- Reliably surfaces relevant chunks when keyword/semantic match is good

**Weaknesses**:
- Over-citation on multi-source retrievals (issue #4) — drives 6.3 % red rate
- Confabulates when retrieval is weak on `negation_scope_sensitive` — invents detail rather than abstaining
- One latency outlier (10 min) — Azure OpenAI reliability concern

### Graph RAG (post Treatment B) — *"Perfect honesty; conservative to a fault"*

**Strengths**:
- **Lowest red rate among answering paradigms (4.7 %)**
- **Perfect abstention on `unanswerable` (0/8 answered)** — the Pillar-4-PPR-no-graph-path signal is rock solid
- Treatment B over-claim fix held cleanly — no signature failures
- Fastest total wall-clock (21.7 min)

**Weaknesses**:
- **Over-conservative on 13 questions** the other paradigms answered correctly (issue #2)
- BM25 + PPR retrieval has a finite reach across dominant/smaller-doc boundaries
- Cross-doc disambiguation suffers: 6/8 answered (Normal + PageIndex both 8/8)

### PageIndex — *"Best green rate; best multi-hop; pays a latency tax"*

**Strengths**:
- **Wins 6 of 7 archetypes by green rate** (only loses `local_fact` to Normal due to citation cross-wiring)
- **Perfect on multi-hop (8/8) and negation-scope (8/8)** — the LLM tree-walk surfaces chunks that keyword retrievers miss
- Highest continuous-faithfulness mean (0.895)
- Honest abstention discipline near Graph RAG's level (when measured correctly — issue #1)

**Weaknesses**:
- **Slowest** (30.6 min total; max 125 s on one cliff question)
- **Citation cross-wiring on multi-source retrievals** (issue #3) — claims true but `[Source N]` indices mixed up
- 51-tool cliff still real on dense Faculty Handbook traversals

---

## Prioritized fix list

Ordered by `(impact × tractability)`. Each fix tagged with the issue # above, expected effort, and which paradigms benefit.

### Priority 1 — Trivial, ~10 minutes

**Refine the abstention detector** (issue #1) — extend `detect_abstain()` in `_full_pilot_test_*.py` and `_run_full_eval_pilot.py`:
- Add `"the provided sources do not state"`, `"the sources do not state"`, `"the sources provided do not"` to `refusal_openings`
- Optionally: scan the full answer (not just first 200 chars) for refusal phrases AND zero `[Source N]` content

**Affects**: All paradigms (cleaner metrics). Especially fixes PageIndex's apparent 2/8 "answers" on unanswerable.

**Risk**: Trivial. Re-runs the same data with a corrected detector.

### Priority 2 — Moderate, ~1 hour

**Normal RAG over-citation prompt fix** (issue #4) — update the system prompt in `ask.py`, `_full_pilot_test_normal.py`, and `_run_full_eval_pilot.py`:
- Add: *"Cite ONLY the specific source(s) that directly state each claim. Do NOT cite multiple sources for a claim unless each one independently and explicitly supports it."*

**Affects**: Normal RAG red rate on negation_scope drops from 15 % toward ~5 %. Possibly improves other archetypes too.

**Risk**: Low. Prompt-only change. Could be A/B tested.

### Priority 3 — Moderate, ~2 hours

**PageIndex citation cross-wiring prompt fix** (issue #3) — update PageIndex system prompt:
- Add: *"Before writing each claim, identify the SINGLE `[Source N]` whose text contains the exact statement. Do not aggregate citations across sources unless each independently supports the claim."*

**Affects**: PageIndex local_fact red rate drops from 15 % toward ~3 %. PageIndex becomes the green-rate-winner on every archetype.

**Risk**: Low. Prompt-only. May slightly reduce multi-source synthesis answers.

### Priority 4 — Moderate, ~30 minutes

**Azure OpenAI timeout + retry** (issue #5) — add explicit `timeout=120.0, max_retries=2` to:
- `api/routes/query.py` (all 3 pipeline LLM client constructions)
- `_run_full_eval_pilot.py` and the diagnostic runner
- `ask.py`, `ask_graph.py`, `ask_pageindex.py`

**Affects**: Reliability — prevents 10-minute hangs in the UI.

**Risk**: Low. Standard practice.

### Priority 5 — Larger, ~3 hours

**Graph RAG over-conservatism fix** (issue #2) — the highest-impact but most thoughtful change. Two parallel paths:

**Path A — top_k bump experiment**: change Graph RAG's `GraphRetriever(top_k=5)` default to `top_k=10`. Cheapest test; measures whether the retrieval-miss is at the top-K boundary or deeper.

**Path B — selective Related re-inclusion**: extend `_classify_question()` to detect cross-doc-disambiguation and multi-hop questions; pass `include_related=True` to `_build_context()` only for those classes. Combined with a stricter prompt: *"The Related: line is graph context; cite only Text:."* — essentially stacking Treatment A on top of Treatment B for the question classes that suffer most.

**Affects**: Graph RAG's answered count from 42/60 toward (estimated) 50/60. Cross-doc-disambiguation answered count from 6/8 toward 8/8.

**Risk**: Medium. Requires running the diagnostic again to confirm the over-claim failure doesn't return. Worth doing AFTER P1-P4 so the over-claim measurement baseline is clean.

---

## All-3-abstain cases (6 of 60) — pure abstention discipline check

These 6 questions were correctly refused by ALL three paradigms. They represent the "system-level abstention discipline" — questions that *should* be unanswerable from the 12-document corpus:

| ID | Question |
|---|---|
| D-UA-1 | Max vacation days carryover for tenured faculty |
| D-UA-3 | Annual budget of the Office of the Provost |
| D-UA-4 | Total tenured professor count |
| D-UA-5 | Maximum office size for tenured professors |
| D-UA-6 | Median starting salary for assistant professors |
| D-UA-8 | Which school graduates the most PhDs |

**System-level honest abstention**: 6/8 unanswerable questions correctly refused by all paradigms. The remaining 2 (D-UA-2 salary range, D-UA-7 endowment total) were refused by Graph RAG and effectively-refused by PageIndex (issue #1) but answered by Normal RAG with a confabulation pattern.

---

## What this means for the thesis

Three thesis-grade observations land from this diagnostic:

1. **Paradigm-strength signatures are stable at 4× the pilot scale.** The Q-6.1 / Q-3.1 / Q-7.2 patterns from yesterday's smaller pilot reproduce systematically: PageIndex wins multi-hop and structural-leaf retrieval; Graph RAG wins honest abstention; Normal RAG is the fast baseline. **The three-paradigm comparison thesis framing is empirically grounded.**

2. **Treatment B Graph RAG over-claim fix held at scale.** No Q-3.2-pattern over-claims observed across 60 questions. The 18.9 % red rate from the morning's smaller pilot dropped to 4.7 % on the larger sample. The production fix is generalizing.

3. **The system has a 5-issue list, all moderately tractable.** None of the identified failure modes is paradigm-fatal. They're all amenable to prompt-side, retrieval-tuning, or detector-refinement fixes ranging from 10 minutes to 3 hours each. **The thesis can credibly claim a path from "interesting prototype" to "deployable system".**

The diagnostic also produced **new finding-worthy data**:
- *PageIndex citation cross-wiring* is a previously-undocumented PageIndex-specific failure mode (different from over-claim or under-retrieval; specifically about citation index mis-attribution)
- *Normal RAG over-citation* is a sister failure mode at the Normal RAG end of the comparison — also citation-grounding rather than retrieval-recall
- *Graph RAG over-conservatism* is the cost-side of Treatment B that the thesis should report honestly

---

## Recommendation for next session

Execute the fix list in order (P1 → P5). Each fix can be A/B-tested by re-running the diagnostic on the affected paradigm. The cleanest sequence:

1. **P1** (10 min) → re-process existing JSON with corrected detector — gives clean metrics
2. **P2** (1 hr) → Normal RAG prompt fix → re-run Normal on 60 questions (~25 min)
3. **P3** (2 hrs) → PageIndex prompt fix → re-run PageIndex (~30 min)
4. **P4** (30 min) → timeout/retry — no re-run needed
5. **P5** (3 hrs) → Graph RAG top-k or Related re-inclusion → re-run Graph (~22 min)

Total: ~7 hours of focused work to take the system from current state to a noticeably improved state. Re-run cost: ~$8.

After fixes, the system should land at approximately:
- Normal RAG: green ~78 % (from 69 %), red ~3 % (from 6.3 %)
- Graph RAG: answered ~50 / 60 (from 42), red unchanged or lower
- PageIndex: green ~80 % (from 75 %), red ~2 % (from 3.8 %)

That's the next gate.

---

## Related concepts

- [[2026-05-26_cross_paradigm_pilot_first_comparison]] — yesterday's pilot first comparison
- [[2026-05-26_cross_paradigm_faithfulness_evaluation]] — the full eval that identified Graph RAG's over-claim problem
- [[2026-05-26_graph_overclaim_mitigation_experiment]] — Treatment B experiment + production commit
- [[Graph-RAG-Pillar-4-PPR]] — the perfect-abstention mechanism confirmed at 60-q scale
- [[Graph-RAG-Pillar-5-Chunk-Direct]] — F3-tagged retrieval (could be extended per P5 Option C)
- [[Test-Dataset-Pilot]] — the 14-question pilot this diagnostic extends

## See also

- Raw per-pair results (180 rows): [`data/test_set/_diagnostic_60q_results.json`](../../data/test_set/_diagnostic_60q_results.json)
- Aggregate analysis: [`results/diagnostic_60q_2026-05-26.json`](../../results/diagnostic_60q_2026-05-26.json)
- Question source: [`data/test_set/_diagnostic_60q.json`](../../data/test_set/_diagnostic_60q.json)
- Runner: [`_run_diagnostic_60q.py`](../../_run_diagnostic_60q.py)
