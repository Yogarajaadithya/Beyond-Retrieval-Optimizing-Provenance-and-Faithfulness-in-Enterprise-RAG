---
name: 2026-06-02-phase-b-enriched-ingestion-design
description: Phase B design/ADR — additively enrich the Graph RAG ingestion with vectorless Claim + GraphCompliance ⟨Subject,Condition,Constraint,Context⟩ nodes in a new DB thesis-mdv3, to reach the prose rules retrieval still can't and to feed the model pre-extracted structured facts. Honest framing: modest correctness payoff, HIGH thesis-contribution value. Status PROPOSED.
metadata:
  type: decision
---

# Phase B — Enriched Ingestion (Claim + Compliance nodes) — Design / ADR

**Status**: 📌 DEFERRED to project wrap-up (user decision 2026-06-02) — design is execute-ready; revisit at the end if thesis time allows. Same "defer the big-investment polish to wrap-up" discipline as [[2026-05-25_defer-pillar-7-hybrid-retriever|Pillar 7]] and the PageIndex latency split.
**Date**: 2026-06-02
**Database**: NEW `thesis-mdv3` (to be created only when un-deferred) — `thesis-mdv2` stays the immutable 48→68 baseline.
**Invariant**: fully vectorless (symbolic extraction + BM25 + PPR). Keeps [[2026-05-25_defer-pillar-7-hybrid-retriever|Pillar 7]] deferred.

> **Deferral rationale (2026-06-02):** Phase A+C already delivers a complete, defensible Graph RAG arc (48→68, deterministic retrieval Hit@5 92%, trustworthy refusal). Phase B is *contribution-first / correctness-modest* (the decomposition shows the larger remaining gap is **synthesis**, which Phase B only *might* help). So it's deferred to the end-of-project "make it better" phase — done only if time allows, and even then behind the decision gates below. The design below is complete so re-entry needs no re-planning: just create `thesis-mdv3` and run Gate 1.

---

## Context — what Phase A/C left, and what Phase B can (and can't) move

After [[2026-06-02_phaseA-multichannel-retrieval-graphrag|Phase A]] + [[2026-06-02_phaseC-abstention-and-retrieval-metrics|Phase C]], the **deterministic retrieval decomposition** is the decision driver:

- **Retrieval is near-ceiling: Hit@5 = 92%.** Multi-channel retrieval basically solved evidence-finding for the lexically/structurally reachable set.
- **The big remaining gap is SYNTHESIS, not retrieval** — multi_hop is **100% retrieved but 55% correct**. The model has the right pages and can't reason across them.
- The residual retrieval misses (~8%) are the genuinely **unreachable prose**: rules/facts that share no keywords with the query AND sit far from the query's entities ([[Body-Text-Rule-Limitation|F3-untagged]], cross-SPG synthesis like TQ-073).

**Honest consequence for Phase B**: enriched re-ingestion is fundamentally a *retrieval/representation* fix. It will:
1. push retrieval 92% → ~96–98% by materialising the unreachable prose rules as queryable nodes — a **modest** correctness gain; and
2. *potentially* help synthesis by feeding the model **pre-extracted structured facts** (a compliance tuple ⟨actor, condition, constraint⟩ is far easier to answer/reason from than a buried prose sentence) — plausible but unproven.

So Phase B is **not** chosen for a big correctness number. It is chosen because **claim/compliance extraction is the project's most genuine, novel, domain-aligned thesis contribution** — a principled *vectorless* answer to the prose-rule limitation that the literature ([[Edge-2024-GraphRAG]] claims/covariates, [[Chung-2026-GraphCompliance]] obligation tuples, [[Niklaus-2018-OpenIE-Survey]]/[[Horner-2025-Legal-Formalization]]) frames as a hard open problem. Even a modest correctness gain plus "we demonstrated it vectorlessly" is strong Contribution/Future-Work material. Full menu: [[2026-06-01-graphrag-attribute-fact-fixes]] Tier 2.

---

## Decision — additive enriched schema in `thesis-mdv3`

Re-ingest the base [[Lexical-Graph-Schema|lexical graph]] (Document / Chunk / Entity / RELATES_TO / MENTIONED_IN — unchanged, reuses existing ingestion code, deterministic) into a fresh `thesis-mdv3`, then **add two new node layers** via a second LLM extraction pass. Self-contained DB so before/after is clean.

### New node types (additive — existing nodes untouched)

**1. `:Claim`** — atomic factual statement about entities (Microsoft GraphRAG covariate / Dense-X proposition).
```
(:Claim {
   claim_id, text,            // "The ICOI Committee makes recommendations to the President."
   subject, predicate, object,// lightweight SPO for structured matching
   claim_type,                // attribute | responsibility | definition | reference | numeric
   doc_name, page_number, section, chunk_id, text_span  // provenance backbone preserved
})
(:Claim)-[:ABOUT]->(:Entity)
(:Claim)-[:SOURCED_FROM]->(:Chunk)
```

**2. `:ComplianceUnit`** — obligation/rule prose as a 4-tuple (GraphCompliance ⟨Subject, Condition, Constraint, Context⟩) — directly materialises the F3 body-text rules.
```
(:ComplianceUnit {
   cu_id,
   subject,      // WHO/WHAT the obligation binds ("a lost personally-owned device")
   condition,    // WHEN it triggers ("that accesses sensitive institutional data")
   constraint,   // the obligation itself ("must be reported within 24 hours")
   context,      // governing authority ("SPG 601.33 §D")
   modality,     // must | shall | may | prohibited
   deadline,     // normalized temporal value if present ("24h")
   doc_name, page_number, section, chunk_id, text_span
})
(:ComplianceUnit)-[:SOURCED_FROM]->(:Chunk)
(:ComplianceUnit)-[:BINDS]->(:Entity)   // optional, when subject maps to a known entity
```

**(Stretch) `:Event`** — n-ary facts that don't fit a binary triple ("TCPs are reviewed/approved by ECRC, then routed for signatures of PI, Chair, Dean"). Deferred to v2 if v1 quality is good ([[Edge-2024-GraphRAG]]-adjacent; AutoSchemaKG reports >90% info-preservation vs ~70% entity-only).

### Extraction pass (offline, one-time, vectorless extraction is symbolic)
- Input: the same chunk text already in the graph (877 chunks). A second GPT-5.4 pass per chunk emits `{claims:[...], compliance_units:[...]}` as strict JSON with provenance copied from the chunk.
- ~877 × 1 call (batchable) — one-time offline cost, no latency impact on queries.
- Idempotent upsert keyed by `claim_id`/`cu_id` (hash of text+chunk).

### Retrieval integration (extends Phase A's multi-channel design)
- Two new Lucene fulltext indexes: `claim_text_ft`, `compliance_ft`.
- A new **claim/compliance-direct channel**: BM25 on claim/compliance text, fused into the existing chunk-level RRF (the nodes carry provenance, so they surface as `[Source N]` directly). This is the chunk-direct channel's cleaner cousin — the evidence is the *pre-extracted rule*, not a chunk that buries it.
- Optionally seed PPR including `:Claim`/`:ComplianceUnit` nodes.
- Generation: feeding the model a compliance tuple is hypothesised to help synthesis (the rule is already isolated) — the multi_hop-100%-retrieved-55%-correct gap is the test.

---

## Measurement plan (lead with the deterministic metric)

1. **Primary — deterministic retrieval@k** on `thesis-mdv3` vs `thesis-mdv2` ([`_retrieval_at_k.py`](../../_retrieval_at_k.py)): does the enriched layer push Hit@5 past 92% on the **currently-missed ~8%** + the F3-untagged target set? Noise-free, the honest headline.
2. **Secondary — correctness** (generation-noisy): focus on the prose-rule + multi_hop/synthesis questions; compare 68 → ?.
3. **Targeted set**: the ~7 retrieval misses from `_retrieval_at_k.json` (rank=0) + the F3-untagged cases + TQ-073-style cross-SPG synthesis.

## Decision gates (stop/continue checkpoints — avoid sinking weeks blindly)
- **Gate 1 (after extracting 1–2 docs)**: human-inspect claim/compliance quality. Garbage → re-tune the extraction prompt before the full run.
- **Gate 2 (after retrieval@k on thesis-mdv3)**: if Hit@5 on the target misses doesn't improve, the misses may be genuinely non-extractable → stop, write up as limitation + future work.
- **Gate 3 (after correctness)**: measure the real gain; decide contribution-chapter vs future-work framing.

## Alternatives considered
- **Generation-side synthesis fix** (multi-hop reasoning prompts / [[2026-05-25_defer-pillar-7-hybrid-retriever|agentic]] self-correction): cheaper (days), targets the *bigger* gap (the 27-pt synthesis gap), but **less novel**. Viable INSTEAD of or ALONGSIDE Phase B. Worth doing regardless if synthesis is the true bottleneck.
- **Do nothing** — Phase A+C is already a complete, defensible arc (48→68, retrieval 92%, trustworthy refusal). Phase B becomes pure Future Work. Defensible if thesis time is tight.
- **Hybrid vector fusion (Pillar 7)** — the canonical industry fix, deliberately **excluded** (breaks vectorless). One paragraph in the thesis as "the fix we didn't take, and why."

## Scope / effort
- Schema + extraction-prompt design: ~1 day
- Extraction run + 2–3 quality-tuning iterations: ~1 week (the long pole)
- Retrieval integration (new channel + indexes): ~2 days
- Eval + analysis: ~2 days
- **Total ~2–4 weeks**; ~70% of it is extraction quality.

## Recommendation

**Proceed with Phase B v1 = `:Claim` + `:ComplianceUnit` only** (defer `:Event`), with the honest expectation that its value is **contribution-first, correctness-modest**, and **respect the decision gates** so we bail early if extraction quality or Gate-2 retrieval says the misses aren't extractable. **Strongly consider pairing it with a cheap generation-side synthesis experiment** (multi-hop prompting) since the decomposition says synthesis — not retrieval — is the larger remaining gap.

## Related
- [[2026-06-02_phaseC-abstention-and-retrieval-metrics]] — the retrieval/synthesis decomposition driving this
- [[2026-06-02_phaseA-multichannel-retrieval-graphrag]] — the retrieval the enriched channel extends
- [[2026-06-01-graphrag-attribute-fact-fixes]] — Tier 2 research (claim/compliance extraction)
- [[Body-Text-Rule-Limitation]] — the limitation Phase B targets
- [[Chung-2026-GraphCompliance]] · [[Edge-2024-GraphRAG]] · [[Niklaus-2018-OpenIE-Survey]] · [[Horner-2025-Legal-Formalization]] — the citations
- [[Lexical-Graph-Schema]] — the base schema Phase B extends additively
