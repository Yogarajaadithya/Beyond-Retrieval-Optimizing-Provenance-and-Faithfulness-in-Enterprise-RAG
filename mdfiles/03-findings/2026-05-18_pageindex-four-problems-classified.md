# Finding: PageIndex's Four Multi-Doc Problems Classified (engineering vs paradigm)

**Tags**: #thesis-finding #multi-doc #paradigm-limitation #engineering-bug

## Date

2026-05-18

## What was tested

After the [[2026-05-14_option-b-lexical-graph-rework-success|Graph RAG rework]] resolved that paradigm's engineering/paradigm split, the same scrutiny was turned on [[PageIndex-Paradigm]]. The diagnostic-suite re-run on `thesis-mdv2` had surfaced four PageIndex problems:

- **P1 — Doc-selection shallowness**: `_select_trees()` routes on each doc's *first top-level node's summary* only; missed ECP on Q2 and FH on Q4.
- **P2 — Tree-walk latency**: Faculty Handbook tree-walk took **~100s** (Q2) vs ECP/Procurement ~3–5s.
- **P3 — No native cross-document reasoning**: per-doc tree-walk then naive concat; no synthesis across docs.
- **P4 — Unprincipled tree granularity**: FH built as **185 flat top-level nodes** with no published tuning guidance for the controlling parameters.

A Deep Research round ([[PageIndex-At-Scale-Research-2026-05-18]], full transcript [`docs/research_2026_05_18_pageindex_at_scale.md`](../../docs/research_2026_05_18_pageindex_at_scale.md)) was issued to classify each as engineering-fixable vs paradigm-inherent and to find the SOTA doc-routing signal at 3–10 doc scale.

## History of change — the P2 re-diagnosis (most important result)

**What the diagnostic prompt asserted**: "our PageIndex tree-walk does sequential LLM calls descending the hierarchy" — the assumed cause of the 100s latency.

**Problem with that assertion**: the research itself flagged it as *likely incorrect* (transcript lines 61, 218), because PageIndex's official OSS tree-walk is a single whole-tree LLM call, not a per-level descent.

**Verification (code check, this session)**: [`src/pageindex_rag/tree_retriever.py:105-141`](../../src/pageindex_rag/tree_retriever.py) — `_llm_select_nodes()` makes **exactly one** LLM call with the entire compact tree (`_compact_tree()` recursively serialises *all* nodes, titles + 100-char summaries) in the prompt. **We are already on the one-shot whole-tree pattern.** The diagnostic assumption was wrong.

**What this changes**: the generic research recommendation for P2 was "if iterative-descent, switch to one-shot; residual is paradigm tax." For *our* system the first half is moot. The diagnostic data proves the residual is not a deterministic cost either:

| Query | FH tree-walked? | Tree latency |
|---|---|---|
| Q2 (ORSP) | Yes (FH only) | **100,173 ms** |
| Q3 (compliance synthesis) | Yes (FH + ECP) | **6,679 ms** |

Same FH tree, **15× latency swing** in the same run. This is not descent cost and not a paradigm law — it is **GPT-5.4 reasoning-token variance on a pathologically large prompt** (185 flat top-level nodes serialised into one call). **P2 therefore collapses into P4**: the latency outlier is caused by the over-flat FH tree, not the walk algorithm.

## Per-problem verdict (mirrors the Graph RAG Option A/B split)

| Problem | Verdict | Status | Fix path | Cost |
|---|---|---|---|---|
| **P1 — Doc-selection shallowness** | 🔧 **Engineering bug** — confirmed in [`pipeline.py`](../../src/pageindex_rag/pipeline.py) (was `brief = tree[0].get("summary")[:400]`) | ✅ **Fixed & verified** (2-step — see Resolution below) | Routing signal = whole-tree description **+ full section-title list** per doc; inclusive prompt. Stays vectorless | Done; verified on 4-query suite |
| **P2 — Tree-walk latency** | ⚖️ **Split + re-diagnosed**: not iterative descent (already one-shot); outlier = huge-prompt reasoning variance ⇒ coupled to P4. Residual 5–30s = genuine paradigm tax | ⏸️ **Deferred** (user 2026-05-18) — analysed & logged; write-up only | Shrink prompt (titles-first / 2-stage / coarser tree); write residual as paradigm-cost finding | Mostly free once P4 done |
| **P3 — No native cross-doc reasoning** | 🧱 **Paradigm-inherent to OSS PageIndex** (VectifyAI README lists multi-doc search as *upcoming*); engineering-fixable | ⏸️ **Deferred** (user 2026-05-18) — revisit if synthesis answers weak | Add **map-reduce** (per-doc partial answer + reducer LLM), modelled on Microsoft GraphRAG global search; keep naive concat as baseline | ~6 hrs; thesis-differentiating |
| **P4 — Tree granularity** | 🔧 **Engineering-fixable + publishable mini-contribution** (no PageIndex ablation exists anywhere) | ⏸️ **Deferred** (user 2026-05-18) — revisit if FH latency blocks, or for a publishable result | `max_page_num_each_node` ∈ {5,10,25,50} × node count × latency × F1; inspect FH PDF TOC detection (likely root cause of the 185 flat nodes) | ~1 day; first published ablation of this parameter |

## What it means for the thesis

- **The architecture is defensible.** "One tree per doc + external LLM router + one-shot tree-walk" is the dominant published vectorless pattern (MemWalker 2023, ReadAgent ICML 2024, PageIndex itself). Corpus-level trees are a 2025 innovation (LATTICE) or proprietary (PageIndex "File System", enterprise-only). A reviewer cannot dismiss the design as naive.
- **Only P1 is a true bug**, and it is the cheapest fix — and the only one that resolves the actual diagnostic failures (Q2/Q4 misroutes). It is the highest-leverage change.
- **P2 + P4 are one problem** (over-flat FH tree). The residual latency, once the FH tree is sane, is the legitimate, citation-backed paradigm-cost finding: vectorless reasoning retrieval pays a 10–50× latency tax over vector RAG because every retrieval decision is an LLM inference.
- **P3 is the principled, vectorless, publishable upgrade** — map-reduce modelled on [[Edge-2024-GraphRAG]] global search.
- **Nothing here weakens [[PageIndex-Paradigm]]'s positive differentiator**: it still avoids the [[Body-Text-Rule-Limitation]] by reasoning over structure and returning raw text.
- **Caveat to carry into writing**: the 98.7% FinanceBench number is vendor-self-reported and unreplicated — cite PageIndex as a system, RAPTOR/ReadAgent as the peer-reviewed equivalents.

## Decision taken

Logged first (this note + [[PageIndex-At-Scale-Research-2026-05-18]] + [upgrade.md](../../upgrade.md) §13), **then implemented the P1 fix** — see [[2026-05-18_pageindex-doc-description-routing]] for the ADR (including the explicit cost/quality discussion: regenerate-at-init chosen over disk-cache because cost is not a constraint and the cache adds a staleness-bug surface for zero quality gain at `temperature=0`). P2/P4 ablation and P3 map-reduce deferred as scoped future work.

## Resolution (P1) — the two-step history

The fix took **two iterations**, which is itself a thesis-worthy data point about how coarse a vectorless routing signal can be:

**Step 1 — "Doc Search by Description" (the research's primary recommendation).** Replaced the first-node-summary with one LLM-written sentence per doc, computed from the whole tree. Diagnostic re-run (infra confirmed up: Neo4j 5,145 entities, Qdrant 702 points):

| Query | Predicted | Selected | Verdict |
|---|---|---|---|
| Q1 (BIS) | ECP | `['ECP']` | ✅ |
| Q2 (ORSP) | FH+ECP | `['FH']` | ❌ still misrouted |
| Q3 (compliance synth) | FH+ECP | `['ECP','FH']` | ✅ |
| Q4 (intl sharing) | FH+ECP | `['ECP']` | ❌ still misrouted |

A one-sentence summary of a 145-page handbook is too lossy to signal that FH *also* has an "International Initiatives" section or ECP *also* has an "Office of Research and Sponsored Projects (ORSP)" section. **This is the exact escalation trigger the research anticipated** (transcript Recommendation #1: "if Q2 or Q4 still misroute, escalate to full-TOC-titles as the routing signal").

**Step 2 — TOC-titles escalation (the research's pre-defined fallback).** Added `_toc_titles()`; routing signal became **description + full section-title list per doc**, with the prompt rewritten to "include EVERY document that has at least one relevant section, not just the most obvious one". Diagnostic re-run:

| Query | Predicted | Step 1 | Step 2 | Verdict |
|---|---|---|---|---|
| Q1 (BIS) | ECP | `['ECP']` | `['ECP']` | ✅ no regression |
| Q2 (ORSP) | FH+ECP | `['FH']` ❌ | `['FH','ECP']` | ✅ **fixed** — ORSP section retrieved from both ([FH] p58-59 + [ECP] p15-16) |
| Q3 (compliance synth) | FH+ECP | `['ECP','FH']` | `['ECP','FH']` | ✅ no regression |
| Q4 (intl sharing) | FH+ECP | `['ECP']` ❌ | `['ECP','FH']` | ✅ **fixed** — ECP export sections + [FH] p62-63 Openness in Research Agreements |

**P1 resolved and verified.** Stays vectorless. **P2 confirmed unaffected**: Q2's FH tree-walk was 101,248 ms again (huge-prompt reasoning variance; Q3/Q4 walked FH inside 5–6 s in the same run) — the routing change does not touch the tree-walk, so the P2 verdict above stands unchanged.

## Deferral decision (P2/P3/P4) — user, 2026-05-18

After reviewing an observable-difference analysis (P4 = visible latency win + publishable, ~1 day; P3 = answer-quality win on cross-doc synthesis queries only, ~6 hrs; P2 = thesis prose only, no system change), the user decided to **keep current PageIndex behaviour and revisit P2/P3/P4 only "if the system is not behaving well."** The verdicts above are unchanged — only the *timing* is deferred. Conditional triggers + effort estimates: [to-do.md](../../to-do.md) (Medium Priority → "PageIndex P2/P3/P4 — DEFERRED"); rationale also in [upgrade.md](../../upgrade.md) §13 (2026-05-18). Rationale in one line: P1 fixed the actual bug; the rest are refinements; the higher-value critical path is the test dataset → ablation → results.

## Deferral update (Round 2) — user, 2026-05-20: park until wrap-up

A second practitioner-grounded deep-research round was issued on 2026-05-20 focused on cross-provider reasoning variance and the small-router / big-answerer pipeline split — see [[PageIndex-Router-Split-Research-2026-05-20]] (summary) and [`docs/research_2026_05_20_pageindex_router_split_round2.md`](../../docs/research_2026_05_20_pageindex_router_split_round2.md) (transcript). It surfaced a much stronger empirical case than Round 1:

- **Crespo's measured finding**: Haiku ≈ Sonnet on outline/selection accuracy; Sonnet only materially better at synthesis. ~3.5× price/latency gap for ~no quality difference at selection.
- **HiFi-RAG (MMU-RAGent NeurIPS 2025 winning system)**: Gemini Flash for hierarchical filtering, Gemini Pro only for synthesis — the same shape, competition-validated.
- **The reasoning-variance pattern generalises across every reasoning-model family** (QwQ-32B, DeepSeek-R1, Claude Extended Thinking, Gemini thinking) — so switching reasoning models doesn't help; using a *non-reasoning* model for the selector does.
- **The 51-tool cliff (Allen Chan 2025)**: LangChain ReAct selection collapses 43 % → 2 % from 4 → 51 candidates. Our FH tree is **185 top-level nodes** — well past the cliff → joint case for the pipeline split *and* 2-stage hierarchical selection.
- **Implementation gate**: pipeline split requires a second model on the Azure OpenAI resource (deploy `gpt-5-mini` alongside `gpt-5.4`, 5 minutes in the Azure portal) or adding Anthropic/Google as a second provider.

**User decision (2026-05-20)**: even with the stronger empirical case, **defer to the project wrap-up / polish phase at the end of the thesis**. Rationale: smoke test on the canonical 6 queries passed in all 3 modes with correct answers; the 99s Q2 outlier is bothersome but the system *is* behaving correctly; current critical path is corpus expansion + test dataset, not PageIndex polish. The research and implementation plan are now fully written down — wrap-up can execute Option 1 (pipeline split) plus 2-stage hierarchical selection (publishable contribution) in roughly a day with no further research.

## Related concepts

- [[PageIndex-Paradigm]] — the paradigm; strengths/weaknesses table updated from this finding
- [[Multi-Tree-Routing]] — the implementation these problems live in; status section updated
- [[Query-Archetype-Taxonomy]] — Q2/Q4 are the misrouted archetypes
- [[Body-Text-Rule-Limitation]] — unaffected; remains PageIndex's positive differentiator

## See also

- Research: [[PageIndex-At-Scale-Research-2026-05-18]] (summary), [`docs/research_2026_05_18_pageindex_at_scale.md`](../../docs/research_2026_05_18_pageindex_at_scale.md) (transcript)
- Parallel precedent: [[2026-05-14_option-b-lexical-graph-rework-success]] (same engineering-vs-paradigm method, Graph RAG)
- Prior PageIndex diagnostic: [[2026-05-11_diagnostic-suite-fixes]]
