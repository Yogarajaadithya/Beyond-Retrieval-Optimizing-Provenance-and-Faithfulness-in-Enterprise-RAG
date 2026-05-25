# Session Log: Doc 3 + Real-User Failure + Deep Research + Reframing

**Tags**: #log #multi-doc

## Date

2026-05-13

## Context entering the session

State after [[2026-05-11_multi-doc-foundation]]:
- Doc 1 + Doc 2 ingested across all 3 modes
- 6 multi-doc failure modes characterized; 2 fixed
- [[2026-05-11_skip-graph-rag-schema-rework]] decided — provenance collapse documented, not fixed
- Doc 3 PDF + JSON staged in `data/documents/Doc_3/` (Procurement Policy)

## What was done

### 1. Doc 3 ingestion across all 3 modes (~10 min total)

- **Normal RAG**: 13 pages → 47 chunks → Qdrant **655 → 702 points**
- **Graph RAG**: 13 pages → 435 raw entities → **339 net new (96 merged)** → Neo4j **4,883 → 5,222 entities**
- **PageIndex**: PDF had **no formal TOC** → `process_no_toc` path → 100% verification accuracy → 82 KB tree (36 nodes)

Doc 3's heavy process-oriented language pushed `Process` to the #1 entity type in the graph (908). See [[2026-05-13_doc-3-ingested-across-all-3-modes]].

### 2. Cleanup + push preparation

Done before substantive work:
- Removed duplicate `guidelines_claude.md.md` artifact + root `__pycache__/`
- Updated CLAUDE.md, memory.md, to-do.md to current state
- Wrote [README.md](../../README.md) for the GitHub-facing repo
- Sanitized `.env` (replaced real values with placeholders) for git push
- After push: restored real `.env` values

### 3. Real-user query failure surfaced

The user tested Graph RAG in the frontend with a real procurement question:

> **"What vote of the Board of Regents is required to enter a contract with a supplier affiliated with a university employee?"**

Graph RAG returned (twice): *"I don't have enough information in the provided sources to answer this question."* — despite the answer being clearly in Doc 3 page 3.

**Trace**: searched the graph for "Regents" — 15 entities, all from Faculty Handbook, zero from Procurement Policy. Confirmation that [[Provenance-Collapse]] was hiding Doc 3's mention of Board of Regents. See [[2026-05-13_2-3-vote-query-failure-trace]].

### 4. Initial framing: documented as thesis finding

Initial interpretation: "this is §5 paradigm collapse in a real query — perfect thesis evidence." Logged to [upgrade.md](../../upgrade.md) §13 with that framing.

### 5. User pushed back: deep research issued

User's response (paraphrased): *"Graph RAG is famous and can't fail for these silly things — let Claude do a deep research and check internet how people have done it with 100 documents and how they have succeeded."*

This was a critical intervention. Two consecutive Deep Research rounds were issued:

**Round 1** — [[Graph-RAG-At-Scale-Research-2026-05-13]]: how production Graph RAG systems handle multi-doc entity disambiguation, body-text rules, hybrid retrieval, schema choices, and 100-doc-scale failures.

**Round 2** — [[Body-Text-Rule-Extraction-Research-2026-05-13]]: is conditional rule extraction into KGs solved at production quality?

### 6. Round 1 findings — reframing the failure

Headline finding:

> "The failure is **half engineering bug + half paradigm limitation**."

- **Engineering**: `ON MATCH SET e.type = $type` overwrites provenance. No production system does this — Microsoft GraphRAG appends to `text_unit_ids[]`, LightRAG joins source_id lists, neo4j-graphrag uses FROM_CHUNK edges. Fix is small.
- **Paradigm**: conditional rules in body text genuinely don't lift into triples. Documented OpenIE limitation since 2018.

Recommendation: **Option B — lexical-graph rework** (neo4j-graphrag-python pattern). 1–2 days. Strengthens thesis comparison by removing engineering-bug confound.

### 7. Round 2 findings — confirming the paradigm half

Round 2 specifically asked: is body-text-rule extraction into KGs solved?

Verdict (one sentence):

> "Genuinely unsolved at production quality."

Best published number: **74 F1** (Horner et al. 2025/26) on one curated corpus with heavy prompt engineering. SOTA paper specifically targeting the problem (GraphCompliance 2026) gains only **+4.1 to +7.2 pp micro-F1**. Microsoft GraphRAG's `extract_claims` is "off by default, requires prompt tuning."

Citation stack assembled:
1. [[Chung-2026-GraphCompliance]] — authoritative SOTA
2. [[Horner-2025-Legal-Formalization]] — best extraction accuracy
3. Microsoft GraphRAG docs — production admission
4. [[Guha-2023-LegalBench]] — benchmark gap

Plus a positive finding: [[PageIndex-Paradigm]] **avoids this limit** by structural reasoning over document hierarchy — clean thesis differentiator.

### 8. Reversal of skip-schema-rework decision

The earlier [[2026-05-11_skip-graph-rag-schema-rework]] was **half-wrong** — the engineering side of the failure is fixable, and not fixing it leaves the thesis open to "you attributed a fixable bug to the paradigm" reviewer pushback.

New decision: [[2026-05-13_lexical-graph-rework-option-b]] — adopt the neo4j-graphrag-python pattern. 1–2 days planned, not yet implemented.

### 9. Documentation reorganization

The user asked for an `mdfiles/` folder to be a thesis-writing knowledge base. Designed and committed to the structure ([[2026-05-13_documentation-folder-structure]]). Backfill started this session — see [[2026-05-14_documentation-folder-setup]] for the actual implementation work.

Saved both deep research transcripts to `docs/`:
- [`docs/research_2026_05_13_graph_rag_at_scale.md`](../../docs/research_2026_05_13_graph_rag_at_scale.md)
- [`docs/research_2026_05_13_body_text_rule_extraction.md`](../../docs/research_2026_05_13_body_text_rule_extraction.md)

## End-of-session state

- 3 docs ingested across all 3 modes
- Real-user failure trace documented in upgrade.md §13
- Two deep research transcripts saved
- Decision reversal: lexical-graph rework now scheduled
- Documentation folder backfill plan agreed; implementation begun

## Lessons / observations

- **User intervention was crucial**: my initial "this is paradigm-level §5" framing was half-wrong. The user's instinct that "Graph RAG can't be that bad" was correct — half the failure was a fixable engineering bug. Deep research confirmed.
- **Two-round deep research worked well**: Round 1 established the dual-cause framing; Round 2 confirmed the paradigm half is genuinely unsolved with strong citations.
- **Thesis narrative is now sharper**: instead of one murky claim ("Graph RAG has multi-doc problems"), we now have two cleanly separated findings: one engineering (being fixed), one paradigm (citation-strong).
- **Real-user queries are better diagnostic data than synthetic queries**: the 2/3-vote failure is more visceral than the synthetic Q2 in our diagnostic suite.

## What came next

- 2026-05-14: documentation folder backfill ([[2026-05-14_documentation-folder-setup]])
- Pending: actually implement Option B lexical-graph rework
- Pending: optional Rule-entity validation experiment
- Pending: re-run diagnostic suite at 3-doc state
- Pending: continue toward 10-doc corpus target

## Related concepts

- [[Provenance-Collapse]]
- [[Body-Text-Rule-Limitation]]
- [[Lexical-Graph-Schema]]
- [[PageIndex-Paradigm]] (the positive thesis finding)

## See also

- Decisions: [[2026-05-13_lexical-graph-rework-option-b]], [[2026-05-13_documentation-folder-structure]]
- Findings: [[2026-05-13_doc-3-ingested-across-all-3-modes]], [[2026-05-13_2-3-vote-query-failure-trace]]
- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]], [[Body-Text-Rule-Extraction-Research-2026-05-13]]
- Previous log: [[2026-05-11_multi-doc-foundation]]
- Next log: [[2026-05-14_documentation-folder-setup]]
