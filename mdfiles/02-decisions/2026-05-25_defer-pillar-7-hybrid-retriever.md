---
name: defer-pillar-7-hybrid-retriever
description: Pillar 7 (Hybrid Retriever — Normal RAG + Graph RAG fusion) explicitly deferred to end of project; revisit only if found useful after Pillars 1, 4, 5, 9 are exercised on the scaled-up pilot
metadata:
  type: decision
---

# Decision: Defer Pillar 7 (Hybrid Retriever) to end-of-project

**Tags**: #decision #deferred-work #scope-control

## Status

📌 **Deferred (not cancelled).** Will be revisited at the end of the project. If the per-paradigm results from the scaled-up pilot show a question class where neither Normal RAG nor Graph RAG performs well alone, Pillar 7 becomes the natural next step. If the existing two paradigms produce a clean comparison story, Pillar 7 stays unbuilt.

## Date

2026-05-25

## Context

The Round-3 Graph-RAG architecture spec listed **Pillar 7 — Hybrid Retriever** as the explicit *non-vectorless thesis comparison branch*. The intent was to fuse Normal RAG dense retrieval with Graph RAG's entity-mediated retrieval, producing a hybrid mode that breaks the vectorless invariant on the Graph RAG side specifically to serve as a comparison point in the thesis ablation table.

After completing Pillars 1, 4, 5, and 9 in a single autonomous session on 2026-05-25, the user asked whether vectorless was still intact and whether any merge between Normal RAG and Graph RAG had quietly happened. The answer was: vectorless is fully preserved, no merge happened, Pillar 7 is the *only* place such a merge would have lived and it hasn't been built.

## Decision

**Do not implement Pillar 7 now. Keep it as a documented option for end-of-project revisit.**

## Reasons

1. **Vectorless is a load-bearing thesis constraint.** Graph RAG's value proposition in the thesis is precisely that it answers questions without similarity search. Adding a dense-retrieval fusion would make Graph RAG less interpretable as a paradigm and weaken the head-to-head ablation framing.

2. **The current 4-pillar Graph RAG stack already closes three orthogonal failure modes** (F1+F2 keyword brittleness via BM25; F3-tagged body-text via chunk-direct path; relational-but-keyword-missing via PPR). It is not obvious that Pillar 7 would add a *fourth* distinct win — it might just shift the strength balance between paradigms without exposing a new mechanism.

3. **The thesis already has a clean three-paradigm comparison** (Normal / Graph / PageIndex). Adding a hybrid would dilute the per-paradigm story without an empirical reason yet to do so.

4. **Cost-benefit is unfavorable at this stage.** Implementation effort (~3 hrs per the Round-3 spec) plus the writing burden of explaining the hybrid in the thesis is real, while the empirical justification (a question class no single paradigm handles) is currently hypothetical.

5. **The decision is reversible cheaply.** All the Graph RAG primitives (`search_by_keywords`, `search_by_ppr`, RRF fusion helper) are in place. If the pilot scale-up reveals a question class where hybrid wins, Pillar 7 can be added as a single new retriever method that calls both Normal RAG and Graph RAG and fuses their candidate lists via RRF.

## Revisit criteria (when to un-defer)

Pillar 7 should be reconsidered if, after Pillar 10 pilot scale-up, the per-archetype results show:

- A question class where **both** Normal RAG and Graph RAG score below the abstention-correctness or citation-coverage thresholds we end up using
- AND no single-paradigm tweak (chunking, prompt, threshold) raises that class above the threshold
- AND the gap matters for the thesis's conclusions

If those three conditions hold, building Pillar 7 becomes worth the ~3-hr engineering plus the thesis-chapter writing.

## What stays preserved

- The Round-3 research transcript ([docs/research_2026_05_25_graph_rag_round_3_neo4j.md](../../docs/research_2026_05_25_graph_rag_round_3_neo4j.md)) — the original Pillar 7 specification
- The 4-pillar Graph RAG stack (Pillars 1, 1.5, 4, 5, 9) — all functioning, fully vectorless
- The [[Graph-RAG-Round-3-Research-2026-05-20]] note in mdfiles, where Pillar 7's design lives
- The implementation primitives that would be needed (`_rrf_fuse` helper, RRF fusion mechanic already wired for BM25+PPR can be reused for Normal+Graph)

## Related

- [[2026-05-25_pillar-1-bm25-implemented-verified]] — the finding doc capturing what *was* built today (Pillars 1, 1.5, 4, 5, 9)
- [[Graph-RAG-Round-3-Research-2026-05-20]] — the architecture spec where Pillar 7 originated
- [[Graph-RAG-Paradigm]] — the vectorless invariant
- [[2026-05-11_professor-corrections-corpus-and-archetypes]] — the professor's framing of paradigm selection as hypotheses (relevant to whether a hybrid is hypothesis-worthy)
