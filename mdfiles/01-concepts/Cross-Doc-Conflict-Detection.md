# Cross-Doc Conflict Detection

**Tags**: #future-work #thesis-finding #multi-doc

## Definition

**Cross-doc conflict detection** is a mechanism that, after retrieval surfaces sources from multiple documents, checks whether those sources contain **contradicting statements** about the same topic and **surfaces the conflict explicitly in the answer** rather than silently picking one. It is **the thesis differentiator** — no published multi-doc RAG comparison surfaces conflicts in its output.

This is **Decision B** in [upgrade.md](../../upgrade.md) §6 — recommended but not yet implemented.

## Why it's the thesis differentiator

The professor's framing of multi-doc was *"make it confusing for the system; that's when you'll see how strong it is."* The diagnostic queries we already run (especially Q4 "conflict probe") test whether the system retrieves both perspectives when docs disagree. But retrieving both perspectives is not enough — a useful system **says so**.

Existing multi-doc RAG work (Microsoft GraphRAG, LightRAG, HippoRAG, etc.) does not do this. The typical behavior when sources conflict is to either:
- Pick one source's answer silently (lossy)
- Hallucinate a synthesis (worse)
- Refuse to answer (sometimes acceptable)

Surfacing the disagreement explicitly — *"Doc A says X [Source 1]. Doc B says Y [Source 2]. These conflict on [topic]"* — is a small mechanism with a large claim attached. The thesis can argue this is the **right behavior for enterprise RAG** where retrieval-time honesty matters more than answer fluency.

## How it works (proposed implementation)

After generation in any of the 3 modes, an extra LLM call runs if retrieved sources span **≥ 2 distinct doc_names**:

```
Input to conflict-detector LLM:
  - The N source blocks (with doc_name, page, section, text)
  - The user's question (for context)

Prompt:
  "Given these N excerpts from different documents, list any factual 
   contradictions or material differences in how they answer the question. 
   If the sources merely complement each other (different angles on the 
   same fact), say NONE. Only flag DIRECT contradictions or scope 
   differences."

Output (JSON):
  {conflicts: [{
     topic: "...",
     source_a: {num, doc_name, position},
     source_b: {num, doc_name, position},
     nature: "contradicts" | "different_scope" | "complementary_but_distinct"
  }, ...] or "NONE"}
```

If conflicts exist, prepend or append a structured note to the answer:

> ⚠️ **Note: sources differ on this topic.** Doc A (Faculty Handbook page 56) describes conflict-of-interest as primarily research-related. Doc B (Procurement Policy page 3) describes it as primarily vendor-affiliation-related. Both are valid; the system surfaces both rather than choosing one.

## When it would fire on our existing diagnostic queries

| Diagnostic | Sources span 2+ docs? | Conflict expected? |
|---|---|---|
| Q1 BIS (Doc-2-only) | No (after fixes) | Not triggered |
| Q2 ORSP (shared entity) | Yes | Possibly — FH and ECP describe ORSP from different angles |
| Q3 cross-doc synthesis | Yes | Likely complementary, not contradictory |
| Q4 conflict probe | Yes | Designed to trigger — academic-freedom (FH) vs export-restrictions (ECP) |

The 2/3-vote query (real user query, [[2026-05-13_2-3-vote-query-failure-trace]]) wouldn't trigger conflict detection — only Doc 3 has the answer. But once we ingest more docs with overlapping policy domains, this becomes a regular event.

## Why deferred (current state)

Per [upgrade.md](../../upgrade.md) §6 Decision B status — **pending**, not yet implemented. Reasons:

1. **Engineering effort**: ~3–4 hours; not large but takes focus
2. **Validation requirement**: need test queries where the docs actually conflict. With 3 docs (Faculty Handbook + Export Control + Procurement), genuine conflicts are rare — these docs are in different policy domains.
3. **Better at 5+ docs**: when corpus reaches docs that genuinely overlap (e.g., FH + Student Handbook + Anti-Harassment Policy), conflict probability rises naturally

The pre-condition for implementation is roughly: **5+ docs in overlapping policy areas**, OR a deliberate effort to construct test queries that surface conflicts.

## Implementation plan (when triggered)

| Step | Effort |
|---|---|
| Add `_detect_conflicts(sources, query)` to a new `src/validation/conflict_detector.py` | ~1 hr |
| Wire into `api/routes/query.py` after generation, before response | ~30 min |
| Add `conflicts: list[ConflictNote]` to `QueryResponse` schema | ~15 min |
| Frontend display: yellow banner above answer when conflicts present | ~1 hr |
| Test on Q4 of diagnostic suite | ~30 min |
| Total | ~3–4 hrs |

## Why this matters for the thesis

This is the single feature that takes the thesis from "we compared 3 retrieval paradigms" to "we built a multi-doc RAG system that does something no prior work does." Specifically:

- Existing benchmarks (MultiHop-RAG, FinanceBench, CRAG) measure correctness against a single ground-truth answer
- They do not measure or require conflict surfacing
- Enterprise documents routinely contain conflicting / overlapping policies (HR vs Faculty Handbook on leave; Procurement vs Faculty on COI)
- A system that surfaces conflicts is more trustworthy than one that silently picks

Claim: *"We extend multi-paradigm RAG comparison with a cross-document conflict surfacing mechanism that addresses a real enterprise need not captured by existing benchmarks."*

## Future-work tagged caveats

- The conflict detector is itself an LLM call. Subject to similar reliability concerns as the G/Y/R judge ([[Citation-Faithfulness-Grading]]).
- Validation: ideally human-annotated conflicts in a test subset to measure detector precision/recall.
- The "different scope" vs "contradicts" distinction matters — Q2 (FH and ECP both have ORSP but describe its different roles) is *complementary*, not a conflict. Tuning needed.

## Citations

- No direct prior work on conflict surfacing in multi-doc RAG (the gap this fills)
- Related work on multi-doc QA: [[MultiHop-RAG-Benchmark]] (Tang & Yang 2024), [[CRAG-Benchmark]] (Meta/AAAI 2024) — both measure single-answer correctness only

## Related concepts

- [[Query-Archetype-Taxonomy]] — Archetype 8 (conflict probe) is what this feature serves
- [[Multi-Doc-Entity-Disambiguation]] — orthogonal multi-doc challenge
- [[Vector-RAG-Paradigm]], [[Graph-RAG-Paradigm]], [[PageIndex-Paradigm]] — all 3 would benefit equally from this layer

## See also

- Decision: pending — see [upgrade.md](../../upgrade.md) §6
- Finding: [[2026-05-11_six-paradigm-failure-modes]] — Failure #6 ("no cross-doc conflict detection") motivates this
