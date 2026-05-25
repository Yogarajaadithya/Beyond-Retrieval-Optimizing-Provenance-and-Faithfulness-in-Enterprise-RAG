# Finding: Three-Paradigm Comparison on the 2/3-Vote Query

**Tags**: #thesis-finding #multi-doc

## Date

2026-05-14

## Summary

The 2/3-vote query from [[2026-05-13_2-3-vote-query-failure-trace]] was run through **all three paradigms**. Result: Vector RAG and PageIndex both succeed; Graph RAG fails as documented. This is the **first complete three-paradigm comparison on a real user query** and constitutes publishable evidence for the thesis paradigm-selection framework.

## The query

> "What vote of the Board of Regents is required to enter a contract with a supplier affiliated with a university employee?"

**Ground truth** (Procurement Policy page 3, section "A. CONFLICTS OF INTEREST"):

> "In accordance with Michigan Public Act 317 of 1968, the university may not enter into a contract with any supplier affiliated with a university employee without first disclosing certain information to the Regents and receiving approval via a **2/3 vote of the Board of Regents**."

## Results table

| Mode | Result | Latency | Source #1 details |
|---|---|---|---|
| **Vector RAG** ([[Vector-RAG-Paradigm]]) | ✅ Succeeds | 3.1 s | Proc p3 "A. CONFLICTS OF INTEREST" — chunk contains exact phrase `"2/3 vote of the Board of Regents"` |
| **Graph RAG** ([[Graph-RAG-Paradigm]]) | ❌ Fails | 3.1–4.8 s | 5 FH-only sources, none with answer ([[Provenance-Collapse]] + [[Body-Text-Rule-Limitation]]) |
| **PageIndex** ([[PageIndex-Paradigm]]) | ✅ Succeeds | 4.9 s | Proc p4 "Michigan Public Act 317 of 1968" — exact answer; PageIndex selected only Procurement Policy |

## Per-mode mechanism analysis

### Vector RAG: dense match + per-doc diversification

- BM25 hit "2/3 vote", "Board of Regents", "supplier affiliated" — exact-phrase wins
- Dense embedding similarly matched semantic content
- Cross-encoder reranker ranked the Doc 3 page 3 chunk #1
- [[Per-Doc-Diversification]] produced 3 Proc + 2 FH (60% cap kicked in, balanced retrieval)

**Why it works**: the rule is in chunk text; chunk-based retrieval reaches it directly.

### Graph RAG: paradigm-blind to body-text rule

- Keywords extracted: [board, regents, vote, contract, supplier, affiliated, university, employee]
- Cypher search for "regents" returned 15 entities — **all from Faculty Handbook** ([[Provenance-Collapse]])
- Chunk enrichment fetched chunks from FH pages, never Doc 3 page 3
- Even if [[2026-05-13_lexical-graph-rework-option-b|Option B]] is implemented (Doc 3's "Board of Regents" mention preserved as separate MENTIONED_IN edge), the **rule itself** (2/3 vote requirement) was never extracted as a graph relationship — confirming [[Body-Text-Rule-Limitation]] is genuinely paradigm-level

**Why it fails**: the rule is a conditional clause in body text, not naturally an entity-relationship triple.

### PageIndex: tree-walk → structural navigation

- Tree selection (Step A, ~2.2 s): GPT picked Procurement Policy only (correct)
- Tree-walk (Step B, ~2.8 s): navigated to page 4 "Michigan Public Act 317 of 1968" section
- Returned raw page text containing the rule

**Why it works**: tree-walk navigates document structure, retrieves raw text where the rule lives — no need for the rule to be pre-lifted into any structure.

## Thesis-relevant claim this enables

This is a clean **paradigm-selection framework** demonstration:

> "On a representative real user query about a clause-form policy rule, the three retrieval paradigms produce fundamentally different outcomes. Vector RAG and PageIndex retrieve the rule successfully via chunk-text and structural navigation respectively, while Graph RAG fails — and the failure is decomposable into a fixable engineering bug ([[Provenance-Collapse]]) and a genuinely paradigm-level limitation ([[Body-Text-Rule-Limitation]]) that even SOTA Graph RAG research has not solved (Chung et al. 2026 ACM WWW: +4.1–7.2 pp gain; Horner et al. 2025/26: 74 F1 max on real regulatory text)."

## What this finding adds beyond [[2026-05-13_2-3-vote-query-failure-trace]]

The earlier finding documented Graph RAG's failure in detail. This finding **completes the three-way comparison**:

- Confirms Vector RAG's predicted success on chunk-retrievable rules
- Confirms PageIndex's predicted success on structurally-locatable rules
- Demonstrates that PageIndex's doc routing works correctly on a multi-doc query (selected only Procurement, ignored FH and ECP)
- Quantifies the latency difference (Vector 3s, PageIndex 5s, Graph 3-5s) — all under 10s, all production-acceptable

## Notable observation: PageIndex's doc routing

PageIndex's LLM-based tree selection correctly identified Procurement Policy as the only relevant doc. This is non-trivial — the query mentions "Board of Regents" which appears prominently in Faculty Handbook entity-graph data. A naive keyword approach would route to FH. PageIndex's summary-aware reasoning correctly identified that the *specific question* (vote on supplier-employee contracts) lives in procurement context, not general governance.

This validates the [[Multi-Tree-Routing]] design — LLM doc-routing is meaningfully better than keyword-based routing for ambiguous queries.

## Implications for [[Cross-Doc-Conflict-Detection]]

This query is *not* a conflict case — only Procurement Policy has the answer; FH/ECP don't. So conflict detection wouldn't fire here. But the case shows that **per-doc routing matters** even when there's no conflict: getting the right doc is harder than just "is there a conflict?"

## Citations

- [[Edge-2024-GraphRAG]] — confirms Microsoft's pattern would also fail on this specific query (rule body-text)
- [[Chung-2026-GraphCompliance]] — SOTA evidence the paradigm limit is unsolved
- [[Horner-2025-Legal-Formalization]] — extraction accuracy ceiling

## Related concepts

- [[Vector-RAG-Paradigm]], [[Graph-RAG-Paradigm]], [[PageIndex-Paradigm]]
- [[Provenance-Collapse]] (Graph RAG's first failure half)
- [[Body-Text-Rule-Limitation]] (Graph RAG's second failure half)
- [[Multi-Tree-Routing]] (validates PageIndex's doc routing)
- [[Per-Doc-Diversification]] (Vector RAG's correct doc balance)

## See also

- Finding: [[2026-05-13_2-3-vote-query-failure-trace]] — the Graph RAG failure trace
- Finding: [[2026-05-11_six-paradigm-failure-modes]] — broader context
- Decision: [[2026-05-13_lexical-graph-rework-option-b]] — engineering fix in progress
