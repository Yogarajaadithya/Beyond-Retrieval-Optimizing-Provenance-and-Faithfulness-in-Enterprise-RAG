# Body-Text Rule Limitation

**Tags**: #paradigm-limitation #thesis-finding #provenance

## Definition

The **body-text rule limitation** is the inability of entity-extraction-based knowledge graphs to lift **conditional rules** ("if X then Y") expressed in document body text into structured graph relationships. Such rules — common in policy, legal, and regulatory documents — exist only as natural-language sentences and cannot reliably be transformed into (subject, predicate, object) triples by current LLM-based extractors.

This is a **paradigm-level limitation** of Graph RAG, **not** an implementation bug — confirmed by convergent evidence from four independent 2024–2026 research groups.

## How it manifests in our system

The canonical example comes from our Procurement Policy, page 3:

> "In accordance with Michigan Public Act 317 of 1968, the university may not enter into a contract with any supplier affiliated with a university employee without first disclosing certain information to the Regents and receiving approval via a **2/3 vote of the Board of Regents**."

This is a **conditional rule**: IF (action = enter contract) AND (counterparty = supplier affiliated with employee) THEN (requirement = 2/3 vote of Board of Regents).

When GPT-5.4 extracts entities from this page, it produces:
- Entity: "Board of Regents" (Committee)
- Entity: "Michigan Public Act 317 of 1968" (Regulation)
- Entity: "supplier" (Organization)
- Entity: "university employee" (Role)

It does **not** produce:
- Entity: "2/3 vote" or any threshold variant
- Relationship: "supplier-affiliated-with-employee → requires → 2/3-vote"

After full ingestion of all 3 docs, querying the graph for any entity name containing "2/3", "two-thirds", or "two thirds" returns **zero results**. The rule itself does not exist in the knowledge graph.

When a user asks "What vote is required for a Board-of-Regents supplier-employee contract?", Graph RAG cannot answer — see [[2026-05-13_2-3-vote-query-failure-trace]].

## Why this is paradigm-level, not implementation

A natural objection: "rewrite the prompt to extract rules better." Deep research ([[Body-Text-Rule-Extraction-Research-2026-05-13]]) shows this is **not a solved problem**:

- Best published full-rule extraction accuracy on real regulatory text: **P = 80.6%, R = 69.2% (~74 F1)** — [[Horner-2025-Legal-Formalization]]. Only on one curated corpus with heavy prompt engineering.
- SOTA Graph RAG specifically targeting this problem ([[Chung-2026-GraphCompliance]]) gains only **+4.1 to +7.2 percentage points micro-F1** over standard Graph RAG.
- Every production Graph RAG framework surveyed (Microsoft, AWS, LightRAG, HippoRAG, KGGen, RAGulating Compliance) **falls back to attaching the rule text to entities** and letting the LLM reconstruct rules at query time — which is hybrid Graph + Vector, not graph-only.
- Microsoft GraphRAG's own `extract_claims` workflow is **off by default** because "claim extraction generally requires prompt tuning to be useful."
- The most influential legal-LLM benchmark, [[Guha-2023-LegalBench]], does **not** include conditional rule extraction as a task — the field has not converged on how to evaluate it.

This is genuinely unsolved at production quality as of mid-2026.

## Why this is a thesis-strengthening finding

The three paradigms in our comparison handle this differently:

| Paradigm | Mechanism for body-text rules | Result on 2/3-vote query |
|---|---|---|
| [[Vector-RAG-Paradigm]] | Retrieves chunks containing the rule text; LLM reads and answers | **Succeeds** |
| [[Graph-RAG-Paradigm]] | Cannot lift rule into triple structure | **Fails** — literature-confirmed paradigm limitation |
| [[PageIndex-Paradigm]] | Navigates document structure to find the section; returns raw text | **Succeeds** — avoids the problem by design |

This is the **paradigm-selection framework** the thesis is producing: not "Graph RAG is bad" but "Graph RAG has a documented, citation-strong limitation for clause-form policy questions that the other two paradigms avoid by their nature."

## How the thesis frames this

After the engineering side of the 2/3-vote failure is fixed via [[2026-05-13_lexical-graph-rework-option-b]], the paradigm-level claim is clean:

> "Even with a textbook-correct Graph RAG implementation (per neo4j-graphrag-python's canonical pattern), conditional rules in body text remain invisible to entity-extraction knowledge graphs. This is a paradigm-level limitation confirmed by convergent evidence in 2024–2026 research. Vector RAG retrieves such rules via chunk text; PageIndex avoids the problem by structural navigation. Choosing between paradigms must account for whether the corpus contains such clause-form rules."

Citations to support this claim: [[Niklaus-2018-OpenIE-Survey]] (foundational), [[Chung-2026-GraphCompliance]] (SOTA), [[Horner-2025-Legal-Formalization]] (best extraction number), [[Guha-2023-LegalBench]] (benchmark gap).

## Optional empirical validation

Per the deep research recommendation, a 1-day prompt experiment could turn this from a literature-only claim to a literature-and-evidence claim:
- Add a "Rule" entity type to the extraction prompt with `condition`, `agent`, `action`, `requirement` slots
- Re-extract all 3 docs
- Measure: did the 2/3-vote rule become a Rule entity? What fraction of conditional rules in the docs were captured?
- Expected outcome per literature: 60–80% accuracy on simple rules — confirms the limitation empirically

See [[2026-05-13_optional-rule-entity-validation-experiment]] for the plan.

## 2026-05-25 update — F3 splits into F3-tagged (fixed) vs F3-untagged (remains)

The Round-3 Graph-RAG pillar implementation landed on 2026-05-25 ([[2026-05-25_pillar-1-bm25-implemented-verified|finding]]). **Pillar 5.2 + 5.3** explicitly target this limitation by approaching it from a different angle than entity extraction: instead of trying to *extract* body-text rules into the graph, *tag* the chunks that carry them and route question-class-aware retrieval to those chunks directly.

### How Pillar 5 attacks the problem

1. **Pillar 5.2 — chunk tagging** ([`_tag_chunks_pillar52.py`](../../_tag_chunks_pillar52.py)): runs once over every `:Chunk` node; sets two boolean properties via Python regex on chunk text:
    - `has_deadline = true` if the chunk text contains a temporal-obligation pattern (`\d+ (hours?|days?|weeks?)`, `within \d+`, `immediately`, `promptly`, `no later than`, `prior to`, `by the end of`, `as soon as possible`, `without delay`)
    - `has_modal = true` if it contains an obligation/prohibition modal (`must`, `shall`, `required to`, `prohibited`, `may not`, `shall not`, `is responsible for`)
    - In `thesis-mdv2`: **63 / 877 chunks tagged `has_deadline`**, **203 / 877 `has_modal`**, 28 carry both
2. **Pillar 5.3 — question-class boosting** ([`graph_retriever.py`](../../src/graph_rag/graph_retriever.py) `_classify_question`): detects deadline/modal questions via string-signal matching on the query (`"within"`, `"how many hours"`, `"must"`, `"required"`, `"who is responsible"`, …). When tags match, a parallel BM25-on-`chunk_text_ft` retrieval with `WHERE c.has_deadline = true OR c.has_modal = true` runs *before* the entity-mediated path, claiming early `seen_chunks` slots so tagged chunks survive into top-K after diversification.

### F3 split

| Sub-class | Definition | Status |
|---|---|---|
| **F3-tagged** | Body-text rules where the chunk carrying the rule contains a modal verb or temporal expression that Pillar 5.2's regex catches | ✅ **Fixed via Pillar 5** |
| **F3-untagged** | Deeper body-text content where the rule is expressed without modal verbs or explicit deadlines — e.g., conditional logic in declarative prose, multi-sentence rules where the obligation is in a different sentence than the trigger | **Remains paradigm-level limit** per Niklaus 2018 / Horner 2025 / Chung 2026 |

### The canonical Q-1.1 case

Q-1.1 — *"Within how many hours must a lost, stolen, or compromised personally owned device... be reported under U-M's Security of Personally Owned Devices policy?"* — had been **the** demonstrable failure case for F3. Through every prior pillar (1, 1.5, 2, 4), the answer was abstention. With Pillar 5.3 wired, the question is now classified as `['has_deadline', 'has_modal']`, the chunk-direct retrieval surfaces the exact chunk from SPG 601.33 §D Incident Reporting, and the LLM answers:

> *"Under U-M's Security of Personally Owned Devices policy, a personally owned device that... **must be reported within 24 hours**. [Source 1]"*

with correct citation to doc + page + section.

### Why this is *partial* not full

Pillar 5 closes a *class* of F3 (the one where chunk text contains generic structural patterns the regex catches). Deeper cases — implicit obligations without modal verbs, conditional rules spread across sentences, prose where the rule is the topic-comment structure of a whole paragraph — remain unsolved. Those still need the literature-confirmed paradigm-level fix (sophisticated rule-aware entity extraction, see Chung 2026's modest gains).

### Thesis framing shift

Rather than reporting *F3 is unsolved at production quality*, the thesis can now report a more nuanced finding:

> *"Body-text-rule limitations split into two grades. **F3-tagged** — rules whose chunk text carries detectable structural patterns — can be addressed by a chunk-tag + question-class-aware retrieval channel without modifying entity extraction, demonstrated here by closing the 24-hour incident-reporting test case in a vectorless Graph RAG pipeline. **F3-untagged** — rules without such patterns — remains the genuine paradigm-level limitation confirmed in Niklaus 2018 / Horner 2025 / Chung 2026."*

This is a stronger story than the original because it produces a measurable engineering contribution within a confirmed paradigm constraint, rather than just naming the constraint.

## Citations

Primary references for the thesis:
1. [[Chung-2026-GraphCompliance]] — authoritative SOTA paper, modest gains even with sophisticated approach
2. [[Horner-2025-Legal-Formalization]] — best extraction-accuracy number on real regulatory text
3. [[Niklaus-2018-OpenIE-Survey]] — foundational OpenIE survey explicitly noting "OpenIE systems do not distinguish between information asserted in a sentence and information that is only hypothetical or conditionally true"
4. [[Guha-2023-LegalBench]] — most influential legal-LLM benchmark does not include this task
5. Microsoft GraphRAG documentation — production-system admission

Supporting references:
- [[BijldeVroe-2021-MONTEE]] — modality loss harms KG construction
- [[Luo-2025-HyperGraphRAG]] — alternative n-ary representation, +7 F1 on legal subset

## Related concepts

- [[Graph-RAG-Paradigm]] — the paradigm where this limit lives
- [[Provenance-Collapse]] — the *other* half of the 2/3-vote failure (compounds with this one)
- [[PageIndex-Paradigm]] — paradigm that avoids this limit by structural reasoning
- [[Hybrid-Graph-Vector-Retrieval]] — the production workaround

## See also

- Finding: [[2026-05-13_2-3-vote-query-failure-trace]]
- Research: [[Body-Text-Rule-Extraction-Research-2026-05-13]]
- Optional experiment: [[2026-05-13_optional-rule-entity-validation-experiment]]
