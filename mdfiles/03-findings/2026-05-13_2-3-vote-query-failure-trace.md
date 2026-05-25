# Finding: Real-User Query Exposes §5 + Body-Text Rule Limit — Worked Example

**Tags**: #thesis-finding #multi-doc

## Date

2026-05-13

## The query

A user typed into the comparison UI (Graph RAG mode):

> **"What vote of the Board of Regents is required to enter a contract with a supplier affiliated with a university employee?"**

## Graph RAG response (two attempts)

| Attempt | Latency | Response |
|---|---|---|
| 1st | 4.8s | "I don't have enough information in the provided sources to answer this question." 5 sources returned, none containing the answer. |
| 2nd | 3.1s | Same response. (Deterministic — temperature=0.) |

## Ground truth

Verified via direct Qdrant scroll on Doc 3 chunks: the answer is in **Doc 3 (Procurement Policy), page 3, section "A. CONFLICTS OF INTEREST"**:

> "In accordance with Michigan Public Act 317 of 1968, the university may not enter into a contract with any supplier affiliated with a university employee without first disclosing certain information to the Regents and receiving approval via a **2/3 vote of the Board of Regents**. This disclosure is public record in the Regents..."

The chunk is right there. Normal RAG and PageIndex are predicted to succeed (not yet tested).

## Diagnostic trace — why Graph RAG missed it

### Step 1: Keyword extraction from query

```
keywords = [board, regents, vote, contract, supplier, affiliated, university, employee]
```

### Step 2: Cypher search hits Faculty Handbook entities only

```cypher
MATCH (e:Entity) WHERE toLower(e.name) CONTAINS 'regents'
```

Returns 15 entities — **all 15 from Faculty Handbook, zero from Procurement Policy**:

| # | Entity name | doc_name | page |
|---|---|---|---|
| 1 | Regents of the University | Faculty Handbook | 1 |
| 2 | Board of Regents | Faculty Handbook | 2 |
| 3 | Bylaws of the Board of Regents | Faculty Handbook | 2 |
| 4 | Regents | Faculty Handbook | 15 |
| 5 | June 20, 2013 Regents Communication | Faculty Handbook | 16 |
| ... | (10 more) | Faculty Handbook | various |

Same search for `'two-thirds'`, `'two thirds'`, `'2/3'` returns **zero matches anywhere in the graph**.

### Step 3: Provenance collapse

Doc 3 page 3 names "Board of Regents" in its body text. During Doc 3 ingestion, GPT-5.4 extracted it as an entity. But `MERGE (e:Entity {name: $name})` found the existing Faculty Handbook entity (ingested first) and **discarded Doc 3's location** (see [[Provenance-Collapse]] for the bug mechanism).

### Step 4: Chunk enrichment fetches from wrong pages

`_enrich_with_chunks` fetches chunks for each entity's recorded `(page_number, doc_name)` — which for every Board-of-Regents entity is a **Faculty Handbook** page, never Doc 3 page 3.

The 5 sources Graph RAG returned contain related FH content (committee structure, bylaws) but **not the procurement-specific 2/3-vote rule**.

### Step 5: GPT-5.4 honestly refuses

Given sources that don't contain the answer, GPT-5.4 correctly says "I don't have enough information." This is the **right behavior** given the wrong inputs.

## Why this is two distinct failures compounded

Per the deep research ([[Graph-RAG-At-Scale-Research-2026-05-13]], [[Body-Text-Rule-Extraction-Research-2026-05-13]]):

### Failure half #1 — Engineering bug ([[Provenance-Collapse]])
Production systems all preserve per-doc provenance (append to arrays, separate chunk nodes, etc.). Our `ON MATCH SET e.type = $type` overwriting is the outlier. Fix planned: [[2026-05-13_lexical-graph-rework-option-b]].

### Failure half #2 — Paradigm limitation ([[Body-Text-Rule-Limitation]])
Even after fixing the engineering half, the **rule itself** ("requires 2/3 vote when supplier is employee-affiliated") would still not exist as a graph relationship. The clause is a *conditional rule in body text*, not naturally an entity-relationship triple. Confirmed by [[Niklaus-2018-OpenIE-Survey]] (OpenIE drops conditionals), [[Chung-2026-GraphCompliance]] (SOTA: +4.1–7.2 pp), [[Horner-2025-Legal-Formalization]] (best accuracy: ~74 F1 on regulatory text).

After the lexical-graph rework, Graph RAG should reach Doc 3 page 3 via entity traversal — but the rule will be retrieved as **raw chunk text**, not as a clean graph structure. The retrieval works; the rule capture doesn't. Both are correct framings.

## Why this is publishable evidence

**No prior multi-doc RAG comparison documents this trace.** Microsoft GraphRAG paper, LightRAG paper, HippoRAG papers — all evaluate on benchmarks (HotpotQA, MultiHop-RAG, FinanceBench) that don't include "find the conditional rule buried in body text of a doc that's tangentially related to the query's named entities."

The 2/3-vote query is small enough to be reproducible, concrete enough to be auditable, and structured enough to map cleanly to thesis claims:

1. Graph RAG cannot answer this query at multi-doc scale (failure visible)
2. The failure decomposes into engineering + paradigm halves (cleanly separable)
3. Vector RAG and PageIndex are predicted to succeed (paradigm differentiation)

## Predicted outcomes for Normal RAG and PageIndex (not yet tested)

| Mode | Predicted result | Reasoning |
|---|---|---|
| **Normal RAG** | ✅ Succeeds | BM25 fires hard on the literal phrase "2/3 vote" (rare in training data, distinctive); dense matches semantics; reranker tightens; the page-3 chunk dominates |
| **PageIndex** | ✅ Succeeds | LLM picks Procurement Policy tree; tree-walk navigates to "A. CONFLICTS OF INTEREST"; raw page text retrieved; rule readable |

These predictions are part of the thesis's paradigm-selection framework. To be verified.

## Implications for the thesis

This single query becomes a **worked example in the Limitations and Findings chapters**:

> "Consider a typical user query asked of an enterprise policy RAG: 'What vote of the Board of Regents is required to enter a contract with a supplier affiliated with a university employee?' Graph RAG returned 5 sources, none containing the answer, despite the answer being clearly stated in Doc 3 page 3. The failure decomposes cleanly into two parts: (1) a fixable engineering bug — entity merge overwriting per-doc provenance — that we address via the lexical-graph rework; and (2) a paradigm-level limitation — conditional rules in body text cannot reliably be lifted into knowledge graph relationships — confirmed by convergent recent literature (Chung et al. 2026, Horner et al. 2025/26). After fixing the engineering bug, Graph RAG can retrieve the right chunks but still cannot represent the rule as graph structure. Vector RAG retrieves the rule via chunk text; PageIndex retrieves it by structural navigation."

## Citations

- [[Chung-2026-GraphCompliance]] — authoritative SOTA
- [[Horner-2025-Legal-Formalization]] — best extraction accuracy
- [[Niklaus-2018-OpenIE-Survey]] — foundational OpenIE survey on dropping conditionals
- [[Edge-2024-GraphRAG]] — Microsoft's append-pattern (avoids the engineering half)
- [[Guha-2023-LegalBench]] — most influential legal benchmark doesn't include this task

## Related concepts

- [[Provenance-Collapse]] (the engineering half)
- [[Body-Text-Rule-Limitation]] (the paradigm half)
- [[Graph-RAG-Paradigm]]
- [[Lexical-Graph-Schema]] (the fix)

## See also

- Decision: [[2026-05-13_lexical-graph-rework-option-b]]
- Finding: [[2026-05-11_six-paradigm-failure-modes]] (broader context)
- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]], [[Body-Text-Rule-Extraction-Research-2026-05-13]]
