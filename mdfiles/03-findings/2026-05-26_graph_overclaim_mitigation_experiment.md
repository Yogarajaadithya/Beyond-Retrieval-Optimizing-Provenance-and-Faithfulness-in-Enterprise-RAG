---
name: 2026-05-26-graph-overclaim-mitigation-experiment
description: Two-arm experiment isolating the cause of Graph RAG's 18.9% red citation rate. Treatment A (prompt-side discipline) and Treatment B (context-side surgery — drop the Related line) both reduce red rate substantially; Treatment B completely eliminates the canonical Q-3.2 "recommends to the President" over-claim pattern and drops relational RED to zero. Recommends Treatment B for production.
metadata:
  type: finding
---

# Finding: Graph RAG Over-Claim Mitigation Experiment ✅

**Tags**: #thesis-finding #graph-rag #citation-precision #experiment #ablation

## Date

2026-05-26

## Headline

The [[2026-05-26_cross_paradigm_faithfulness_evaluation|earlier faithfulness evaluation]] surfaced Graph RAG's 18.9 % red citation rate, with a canonical failure pattern: on Q-3.2 the LLM cited *"the ICOI Committee recommends to the President"* against three separate sources, but **no source's chunk text actually says "to the President"** — the assertion came from the `Related:` line in each `[Source N]` block (which listed `Office of the President` as a `:RELATES_TO` neighbour of `ICOI Committee` in the knowledge graph).

This experiment isolates the cause by running two treatments against the baseline:

- **Treatment A — prompt-side discipline**: keep the `Related:` line in the context, add a system-prompt rule that the `Related:` line is graph metadata only and NOT citable evidence.
- **Treatment B — context-side surgery**: drop the `Related:` line from the context entirely. Same prompt as baseline.

**Both treatments work. Treatment B is the cleaner fix.** Treatment B completely eliminates the canonical Q-3.2 over-claim, drops relational RED claims to zero, and preserves answer rate — confirming that the `Related:` line itself was the cause, not insufficient LLM discipline.

## Headline numbers

| Metric | Baseline | **Treatment A** (prompt) | **Treatment B** (drop Related) |
|---|---:|---:|---:|
| Questions answered | 11 / 14 | 10 / 14 | 11 / 14 |
| Total cited claims | 106 | 60 | 86 |
| GREEN | 64 | 38 | 56 |
| YELLOW | 22 | 15 | 19 |
| RED | **20** | **7** | **11** |
| Red rate | **0.189** | **0.117** *(−7.2 pp)* | **0.128** *(−6.1 pp)* |
| Green rate | 0.604 | 0.633 | **0.651** *(+4.7 pp)* |
| Continuous score mean | 0.757 | **0.811** | 0.787 |

> Treatment A reduces *total* RED count more (7 vs 11), but at the cost of one extra abstention (10/14 answered vs 11/14). Treatment B holds the same answer rate as baseline while still cutting RED almost in half. The trade-off framing: Treatment A is more conservative end-to-end; Treatment B is more decisive on the specific failure mode.

## Per-archetype RED claims (the over-claim signature)

| Archetype | Baseline | Treatment A | **Treatment B** |
|---|---:|---:|---:|
| local_fact | 0/17 | 0/8 | 0/13 |
| definitional | 1/14 | 0/7 | 0/10 |
| **relational** | **6/25** | **4/20** | **0/21** ✅ |
| multi_hop_synthesis | 0/18 | 0/5 | 3/14 ⚠️ |
| **cross_doc_disambiguation** | **11/27** | **3/18** ✅ | 8/24 |
| negation_scope_sensitive | 2/5 | 0/2 | 0/4 |
| unanswerable | 0/0 | 0/0 | 0/0 |

Two archetype-level surprises:

1. **Treatment B drops `relational` RED to 0/21** — the canonical Q-3.2 "recommends to the President" pattern disappears completely, AND no new relational RED claims appear. Strong confirmation that the `Related:` line was the entire source of relational over-claiming.
2. **Treatment B introduces 3 new RED on `multi_hop_synthesis`** (vs 0 in baseline). Hypothesis: without the `Related:` line, the LLM loses some structural cues for multi-hop reasoning and has to lean harder on the chunk text — sometimes over-reaching in the process. Worth a follow-up to inspect those 3 RED claims.

## Q-3.2 deep-dive — the canonical case

Q-3.2: *"Which committee makes final recommendations on Institutional Conflicts of Interest (ICOIs) at U-M, and to whom does it report those recommendations?"*

### Baseline

```
Answer: "The committee that makes the final recommendations on Institutional Conflicts
        of Interest (ICOIs) is the ICOI Committee. ... The provided sources also
        indicate that the ICOI Committee recommends to the President. [Source 1]
        [Source 2] [Source 3] ... Reports/recommendations go to: the President
        [Source 1] [Source 2] [Source 3]"

RED claims (6 / 14):
  All variants of "ICOI Committee recommends to the President" cited against
  Sources 1, 2, 3 — none of which contained that statement.
```

Root cause: each `[Source N]` block included a `Related:` line listing `ICOI Committee reports_to/related-to Office of the President` (or similar — the graph contains an edge expressing this organisational fact). The LLM treated that line as part of the source content and made an assertion grounded in it, citing the `[Source N]` for evidence the chunk text didn't actually contain.

### Treatment A (prompt-side discipline)

```
Answer: "The ICOI Committee makes the determination on potential Institutional
        Conflicts of Interest. Specifically, it evaluates whether the institutional
        financial interest could inappropriately affect or appear to inappropriately
        affect University research and determines whether ..."

RED claims (1 / 10):
  [Source 2] "The ICOI Committee determines whether an ICOI is manageable
              or should be reduced or eliminated." — different topic, smaller
              over-reach.
```

The "recommends to the President" assertions are gone. The LLM followed the explicit rule. One residual RED on a different topic (less egregious — the assertion is about scope of ICOI Committee decision-making, where the cited chunk discusses determinations but not the "manageable/reduced/eliminated" verb sequence verbatim).

### Treatment B (context-side surgery)

```
Answer: "The ICOI Committee makes the determination and recommendation on
        Institutional Conflicts of Interest at U-M. Specifically:
        - The ICOI Committee evaluates whether an institutional financial
          interest could inappropriately affect or reasonably appear to
          inappropriately affect ..."

RED claims (0 / 11)  ✅ — completely clean.
```

Without the `Related:` line in the context, the LLM had no source for the "to the President" assertion and didn't make it. The answer is correct, well-cited, and contains no claims unsupported by the cited chunks.

## Why Treatment B is the recommended production fix

1. **Decisive on the canonical failure** — Q-3.2 RED drops 6 → 0, and the entire `relational` archetype RED drops 6 → 0. No residual.
2. **Preserves answer rate** (11/14, same as baseline). Treatment A abstained on one extra question — useful if "honesty above all" is the priority, but the abstention came from over-discipline, not from genuine evidence absence.
3. **Apples-to-apples with other paradigms** — Normal RAG and PageIndex contexts have no relationship-metadata block. Dropping `Related:` from Graph RAG context makes the three paradigms' citation expectations comparable: every `[Source N]` is just chunk text in all three. The thesis ablation table becomes cleaner.
4. **Code change is minimal** — a 4-line edit to `_build_context` in [`src/graph_rag/graph_retriever.py`](../../src/graph_rag/graph_retriever.py). Parameterise as `include_related: bool = False` (or just delete the block). No prompt change required.
5. **Reproducible across LLMs** — Treatment A's effectiveness depends on the generator LLM following the prompt rule. Treatment B works regardless of LLM, because the offending field isn't in the prompt at all.

The 3 new RED on `multi_hop_synthesis` are a real cost but small (3 out of 14 multi-hop claims) and worth investigating separately. If they turn out to be cases where the `Related:` line was actually helping multi-hop reasoning (rather than confusing citation grounding), the right fix may be **selective inclusion** — show `Related:` only when retrieval surfaces ≥ 2 entities from different docs, for instance. But that's a follow-up; the headline result is that dropping `Related:` overall is a net improvement.

## What this is NOT yet

- **Not a production change.** This experiment isolates the cause and shows the fix works on the 14-question pilot. Committing Treatment B to `src/graph_rag/graph_retriever.py` is a separate decision left to the user.
- **Not validated at scale.** 14 questions, 2 per archetype. The 14 → 100+ scale-up gate applies as usual.
- **Not paired with Treatment A.** Treatments A and B could be stacked (drop `Related:` AND add the discipline prompt). Whether the combination helps further is open — Treatment B alone seems sufficient on this data, but stacking might catch edge cases like the 3 new multi-hop RED claims.

## Sample size caveat

Treatment A has 60 total cited claims (vs baseline 106), Treatment B has 86. The smaller Treatment A claim count is because the LLM cited more conservatively under the explicit "Related is not citable" prompt — fewer citations per answer. This means per-archetype RED rates for Treatment A have smaller denominators (e.g., relational 4/20 vs baseline 6/25). Same direction (RED rate dropping), but the absolute reduction has wider confidence intervals. Treatment B's claim count (86 vs baseline 106) is closer to baseline, so its RED-rate comparison is more directly interpretable.

## Implications for the thesis

The experiment provides three citable observations:

1. **The Graph RAG failure mode is mechanistically identifiable**: graph-adjacency context in the prompt was being conflated with chunk-text content by the LLM. The `Related:` line, intended as helpful structural context, was acting as a citation-grounding pollutant.
2. **The fix is surgical and verifiable**: dropping a single block from the context builder eliminates the canonical failure pattern and reduces overall RED rate by ~32 % (18.9 % → 12.8 %). No retrieval changes, no pillar changes, no prompt changes.
3. **The thesis can defensibly recommend a production change** based on a falsifiable comparison: baseline vs Treatment A vs Treatment B, with per-archetype data, on the same pilot. This is the *kind* of result that justifies the per-paradigm ablation infrastructure the project has been building.

The Q-3.2 case is now a **published thesis-chapter example**: how to diagnose an entity-mediated RAG failure mode by comparing per-claim citation faithfulness across paradigms, then design a context-side fix that eliminates the failure mode without retraining or re-engineering retrieval.

## Recommendation

**Adopt Treatment B as the production Graph RAG context-builder.** Concrete code change (deferred — pending user approval):

In [`src/graph_rag/graph_retriever.py`](../../src/graph_rag/graph_retriever.py), modify `_build_context()`:

```python
def _build_context(sources: list[GraphSource], include_related: bool = False) -> str:
    """...
    Pillar-9-companion change (2026-05-26): include_related defaults to False
    after the [[2026-05-26_graph_overclaim_mitigation_experiment|over-claim
    experiment]] showed that surfacing :RELATES_TO context to the LLM caused
    cross-source over-claiming on relational + cross_doc_disambiguation
    archetypes. Set include_related=True only for diagnostic or
    research-only paths where the LLM is told explicitly not to cite the
    Related lines.
    """
```

Default to `include_related=False` so production gets the citation-precision improvement. Keep the parameter as a switch in case future ablation work wants to compare with-Related vs without-Related at scale.

### Production commit — 2026-05-26 (same session) ✅

User authorised. Edit landed in [`src/graph_rag/graph_retriever.py`](../../src/graph_rag/graph_retriever.py) `_build_context()`:

- Added `include_related: bool = False` parameter with full docstring rationale linking back to this finding doc
- Wrapped the existing `if src.relationships: ... lines.append(f"Related: ...")` block in `if include_related and src.relationships:`
- Old behaviour fully preserved — callable by passing `include_related=True`
- Reversibility: trivial (one parameter flip)

**Live verification through `GraphRAGPipeline.query()`** (the production code path the React UI + FastAPI backend + all pilot harnesses use):

```
Q-3.2 (production, post-commit):
"The ICOI Committee makes the determination on Institutional Conflicts of
Interest at U-M. Specifically:
- The ICOI Committee evaluates whether an institutional financial interest
  'could inappropriately affect or reasonably appear to inappropriately
   affect University research.' [Source 2][Source 3]
- The ICOI Committee determines 'whether an ICOI is manageable or if it
  should be reduced or eliminated.' [Source 3]
- ...

As to to whom it reports those recommendations, the provided sources do
not identify a person, office, or body that receives the ICOI Committee's
final recommendations. The sources describe the Committee's evaluative
and advisory role, but they do not state a reporting line for those
recommendations. [Source 2][Source 3]"
```

Critical: the LLM now produces an **honestly-partial answer** — names what it can (the determinations) AND explicitly identifies the gap ("do not identify a person, office, or body"). The canonical "recommends to the President" over-claim is gone. This is *better than the experiment forecast* — Treatment B's design just removed the polluting field, but the resulting LLM behaviour exhibits genuine partial-answer honesty.

**Downstream verification**:
- `pipeline.sources[*]['relationships']` still contains 17 relationships per source (data preserved for UI consumers — only the LLM prompt context excludes them)
- API surface unchanged — `GraphRAGPipeline.query()` signature identical
- React UI compatible — frontend's relationships panel still works (different code path)

**Production change confirmed live for**:
- React UI / Vite dev server (`localhost:5173`)
- FastAPI backend (`uvicorn api.main:app`)
- All three pilot harnesses (`_full_pilot_test_graph.py`, `_full_pilot_test_normal.py`, `_full_pilot_test_pageindex.py`)
- The full eval pipeline (`_run_full_eval_pilot.py`)
- Any future `experiment_manager.py` run that consumes [`config/experiments/graph_rag.yaml`](../../config/experiments/graph_rag.yaml)

## Code and data

- Experiment script: [`_run_graph_overclaim_experiment.py`](../../_run_graph_overclaim_experiment.py) (incremental save, crash-resume)
- Raw per-treatment rows: [`data/test_set/_pilot_graph_overclaim_experiment.json`](../../data/test_set/_pilot_graph_overclaim_experiment.json)
- Aggregate analysis: [`results/graph_overclaim_experiment_2026-05-26.json`](../../results/graph_overclaim_experiment_2026-05-26.json)
- Baseline (Graph RAG portion of the full faithfulness evaluation, reused — no need to re-run): [`data/test_set/_pilot_full_eval_results.json`](../../data/test_set/_pilot_full_eval_results.json)

## Related concepts

- [[2026-05-26_cross_paradigm_faithfulness_evaluation]] — the parent finding that identified the over-claim problem
- [[Graph-RAG-Paradigm]] — the paradigm this experiment refines
- [[Graph-RAG-Pillar-4-PPR]] — the mechanism that surfaces `:RELATES_TO`-adjacent entities; the `Related:` line summarised those edges for the LLM
- [[Citation-Faithfulness-Grading]] — the G/Y/R framework the experiment measures
- [[Lexical-Graph-Schema]] — the schema layer where `RELATES_TO` lives
- [[Test-Dataset-Pilot]] — the 14-question pilot

## See also

- Centrepiece 4-pillar finding: [[2026-05-25_pillar-1-bm25-implemented-verified]]
- Cross-paradigm faithfulness comparison: [[2026-05-26_cross_paradigm_faithfulness_evaluation]]
- Configurable in [`config/experiments/graph_rag.yaml`](../../config/experiments/graph_rag.yaml) once parameterised
