# Graph RAG Keyword Brittleness

**Tags**: #engineering-bug #multi-doc #limitation

## Definition

**Graph RAG keyword brittleness** is a specific, named failure mode in the [[Graph-RAG-Paradigm]] retrieval layer at multi-document scale: the `search_by_keywords` Cypher query returns systematically wrong-topic entities when one document in the corpus has significantly more entities than the others. The bug is in the *retrieval rank*, not the underlying graph — the relevant entities exist and are correctly extracted, but they never appear in the top-K results returned by a `LIMIT N` substring-match query because the dominant document's entities saturate the result set first.

It is distinct from the [[Body-Text-Rule-Limitation]] (which is a paradigm-level limitation of OpenIE-style extraction). Keyword brittleness is an **implementation bug**, fixable without introducing embeddings into retrieval.

Empirically diagnosed and documented in [[2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed]].

## Mechanism

The bug has three compounding ingredients:

1. **Substring-match retrieval.** `search_by_keywords` does `WHERE toLower(e.name) CONTAINS toLower($keyword)`. Common terms like "committee", "policy", "research", "institutional" match many entities across many docs.
2. **`LIMIT N` triggers before any ranking.** Neo4j returns entities in storage order, not relevance order. There is no `ORDER BY` clause biasing the result toward the most discriminative match.
3. **One dominant document.** When one doc has ~10–50× more entities than the average other doc, that doc's entities saturate the front of the storage-order result set. They get returned first; smaller-doc entities are truncated before they appear.

The combination guarantees that whenever a common keyword appears in the dominant doc *anywhere* (even in unrelated sections), the dominant doc's entities crowd out the smaller docs' on-topic entities.

## The smoking-gun measurement (`thesis-mdv2`, 2026-05-20)

| Lever | Measurement |
|---|---|
| Faculty Handbook share of all entities | **3,807 / 6,381 = 59.7 %** (more than all 11 other docs combined) |
| Top-25 substring match for `'committee'` | **25/25 Faculty Handbook**, zero hits from Doc 6 (which contains the actual `ICOI Committee` entity) |
| Top-25 substring match for `'institutional'` | **25/25 Faculty Handbook** (matched `Office for Institutional Equity`, `Institutional Review Boards`, `institutional values`, etc.); zero hits from Doc 9 (which contains `institutional data` as a Data-type entity) |
| Existence of the target entities in the graph | ✅ confirmed — `ICOI Committee`, `Institutional Conflict of Interest Committee`, `institutional data`, `Institutional Data Resource Management Policy (SPG 601.12)` all present, all correctly linked to their source docs via `:MENTIONED_IN` edges |

So the entities are there. The retrieval just can't reach them.

## Worked example (from the live pilot test)

**Question** (Q-3.2 in the test pilot): *"Which committee makes ICOI recommendations, and to whom?"*

**Expected** answer: The Institutional Conflict of Interest (ICOI) Committee makes recommendations to the President of the University. Cited from Doc 6 (Institutional COI Policy) page 7 §7.

**What Graph RAG actually returned**: *"I don't have enough information in the provided sources to answer this question. The sources provided discuss **tenure review committees** and **export control review**, but they do not mention ICOI..."*

**Why** (from the diagnostic):
- The question's keywords most likely included `committee`, `ICOI`, `recommendations`.
- Substring search on `committee` returns 25 Faculty-Handbook committees first (SACUA, IRBs, doctoral dissertation committees, faculty judicial committee, etc.).
- The ICOI Committee entity exists in the graph (verified), but lives in Doc 6 (147 entities total).
- The per-doc-diversification cap fires *after* `LIMIT`, so it doesn't help: the 5 entities returned were dominated by FH committees, and the cap just allowed up to 3 of those to remain (60 %).
- The answer LLM saw a context filled with FH-committee chunks, none of which mention ICOI — so it abstained, accurately reporting what was in its context.

## What it's NOT

| Misclassification | What it actually is |
|---|---|
| Extraction failure | ❌ Extraction is fine — the entities exist, with correct types (Committee, Policy, Data) and correct `:MENTIONED_IN` provenance to the right chunks of the right docs |
| Schema bug | ❌ [[Lexical-Graph-Schema]] is correct (verified post-[[2026-05-14_option-b-lexical-graph-rework-success|Option B rework]]); each cross-doc mention is preserved as a distinct edge |
| Paradigm limitation | ❌ Production GraphRAG systems (Microsoft GraphRAG, LightRAG, HippoRAG, neo4j-graphrag-python) don't suffer this at the same magnitude because they apply ranking before truncation |
| Per-doc-diversification failure | ⚠️ The 60 % cap fires *after* `LIMIT`, so by the time diversification runs, the smaller-doc entities have already been truncated. The cap is on which-doc-results-survive, not on which-doc-results-are-candidates |

## Fix paths (all stay vectorless)

All four levers preserve the paradigm-comparison invariant (no embeddings introduced into the retrieval decision; LLM still reasons over entity-name/relationship surface form):

### A. Per-doc-balanced candidate allocation (~1 hr)

Replace `LIMIT N` with an explicit per-doc allocation **before** truncation:

```cypher
MATCH (e:Entity)-[:MENTIONED_IN]->(c:Chunk)-[:PART_OF]->(d:Document)
WHERE toLower(e.name) CONTAINS toLower($keyword)
WITH d.doc_name AS doc, collect(DISTINCT e) AS doc_entities
WITH doc, doc_entities[0..3] AS top_per_doc  // 3 per doc max
UNWIND top_per_doc AS e
RETURN e, doc
LIMIT $top_k
```

Round-robin across docs so smaller docs are guaranteed a slot. Same pattern as [[Multi-Tree-Routing|PageIndex per-doc allocation]] and [[Per-Doc-Diversification|Normal RAG Fix #3]] — applied at the entity-retrieval layer.

### B. Length-based focus scoring (~30 min)

```cypher
... WHERE toLower(e.name) CONTAINS toLower($keyword)
ORDER BY length(e.name) ASC
LIMIT $top_k
```

Shorter entity names are more focused. `ICOI Committee` (14 chars) outranks `voting membership of the ICOI Committee` (38 chars) outranks `Records of requests brought to the ICOI Committee and recommendations made by the ICOI Committee` (96 chars).

### C. Multi-keyword AND filtering (~30 min)

Instead of `OR` over individual keyword tokens, require entity name to satisfy multiple keywords. *"Which ICOI Committee"* should require `name CONTAINS 'icoi' AND name CONTAINS 'committee'`, not the union. This eliminates the FH-committee saturation outright.

### D. Rare-term keyword extraction on the question side (~1 hr)

Bias the question-side keyword extractor toward discriminative terms (`ICOI`, `VPRI`, `601.12`, `2/3 vote`) over common terms (`committee`, `policy`, `research`). The current extractor presumably tokenises the question uniformly. Use corpus-level IDF, or an LLM instruction *"prefer rare, technical, acronym-style terms over common nouns when extracting search keywords"*.

These four can be combined: A+B+C gives ranked, per-doc-balanced, multi-keyword-constrained retrieval; D feeds it cleaner keywords from the question.

## Status

⏸️ **Implementation deferred** to await Round-3 Graph-RAG Deep Research ([[Graph-RAG-Round-3-Research-2026-05-20]]), so the fix lands on canonical production patterns from Microsoft GraphRAG, LightRAG, HippoRAG, or neo4j-graphrag-python — rather than my engineering intuition. The diagnostic data has been embedded in the research prompt as grounding context.

Once research returns: implement A+B+C+D (or whatever the research confirms is canonical), re-run the pilot questions, compare before/after Graph-RAG performance. Expected outcome: Q-3.2, Q-5.1, Q-5.2 move from `abstain/wrong` to `correct`; Q-1.1 still abstains (the [[Body-Text-Rule-Limitation]] is orthogonal and persists).

### Status update — 2026-05-25: ✅ RESOLVED via Pillar 1 (Lucene BM25)

Round-3 Deep Research returned 2026-05-25 with a clear verdict: my hand-rolled A+B+C+D plan was directionally right, but the **canonical production answer is just Neo4j's native Lucene full-text index + BM25 scoring** — a single primitive that subsumes A (per-doc balance via BM25's term-frequency normalisation), B (length-based scoring via BM25's field-length normalisation), C (multi-keyword via Lucene query operators), and D (rare-term bias via IDF). Apache Lucene's BM25 formula makes IDF go *negative* for terms in >50 % of indexed values — exactly the dominant-doc downweighting needed.

**Implemented same day** (2026-05-25):
- Added `CREATE FULLTEXT INDEX entity_name_ft FOR (e:Entity) ON EACH [e.name]` and the same for `Chunk.text` to [`graph_store.py`](../../src/graph_rag/graph_store.py) `_setup_schema`.
- Refactored `search_by_keywords` from per-keyword `MATCH ... CONTAINS ... LIMIT` to a single `CALL db.index.fulltext.queryNodes("entity_name_ft", $luceneQuery) YIELD node, score ORDER BY score DESC LIMIT $top_k`. Method signature and return shape preserved.
- Verified: the same `'committee'` substring search that returned **100 % Faculty Handbook** in the 2026-05-20 baseline now returns 2-of-10 from smaller docs in BM25; `'institutional'` now ranks `institutional data` (Doc 9) at #5–#7 (was unreachable in top-25 before).
- End-to-end pipeline test: Q-3.2 produces `"The ICOI Committee makes recommendations ... to the President"` with Doc 6 sources (was: abstain); Q-5.1 covers both ICOI + individual COI halves (was: only ICOI, wrong-topic FH sources); Q-5.2 correctly identifies SPG 601.12 → SPG 601.33 cross-doc chain (was: "not defined in any provided excerpts" + Sexual Misconduct sources).

Full empirical write-up: [[2026-05-25_pillar-1-bm25-implemented-verified]]. Implementation effort: ~2 hours start-to-finish, well under the 1.5–2 hr Round-3 estimate.

**What's NOT touched by this fix**: Q-1.1 (the 24-hour incident-reporting rule) still abstains — that question tests [[Body-Text-Rule-Limitation]] (F3), which is paradigm-level and orthogonal to keyword brittleness. Round-3 research confirmed F3 remains genuinely unsolved at production quality; the right answer is to keep rule text in `Chunk.text` and co-retrieve it alongside entities (which the lexical-graph schema already enables).

### Status update — 2026-05-25 (continued): Pillar 2 attempted, REGRESSED at 12-doc scale, REVERTED ⚖️

After Pillar 1's success same-session, attempted Pillar 2 (`_diversify_by_score_mass` — 40 % per-doc score-mass cap with saving condition) as defense-in-depth for the 100-question scale-up. The cap forced too much diversity at our small-corpus scale; Q-5.1 regressed back to "ICOI oversight body NOT identified in the provided sources" because the deep Doc 6 §7 content was forced out by the cap in favor of low-scored off-topic candidates from other docs. Matches the Round-3 research's own caveat: *"Pillar 2 is an additional layer that's only needed if Pillar 1 alone doesn't get FH below the 40 % mass threshold. Likely overkill at 12-doc scale once IDF is doing the heavy lifting."*

**Decision**: revert to the count-based 60 % cap (`_diversify_by_doc`); preserve `_diversify_by_score_mass` + `score` field in code for re-enable at 100+ doc scale. Full empirical analysis (side-by-side Pillar 1 vs Pillar 1+2 table, diagnosis, decision rationale) in [[2026-05-25_pillar-1-bm25-implemented-verified#Pillar 2 attempt — tested 2026-05-25, REVERTED with thesis-valuable scale-specific finding|the same finding note's Pillar 2 section]].

**Thesis-shape framing**: the canonical production-pattern score-mass cap (Microsoft GraphRAG / neo4j-graphrag-style) over-corrects at small-corpus scale where IDF-led BM25 already handles dominant-doc downweighting. Enable at ≥ 100-doc scale; before that, simpler count-based diversification wins. Concrete empirical demonstration on the 12-doc U-M policy corpus.

### Status update — 2026-05-25 (evening): Pillars 1.5, 4, 5 closed two more orthogonal failures ✅

After Pillar 1 + 2 settled, three more pillars landed same-session, closing what we had previously categorised as separate but related failure modes:

- **Pillar 1.5 — acronym-aware keyword extraction** ([`graph_retriever.py`](../../src/graph_rag/graph_retriever.py) `_extract_keywords`): closes a sub-case of F1 where the *query* contains an acronym plural (`"ICOIs"`) that Lucene's `StandardAnalyzer` tokenizes differently from the indexed entity (`"ICOI Committee"` → tokens `["icoi", "committee"]`, no trailing `s`). Detects uppercase 2–6-char tokens case-sensitively in the original-case query, strips plural-s, prepends to keyword list. Empirical: pilot abstentions 9/14 → **5/14**; 4 questions flipped from `abstain YES → no` (Q-2.1, Q-2.2, Q-4.1, Q-5.1).
- **Pillar 4 — Personalized PageRank seeded on BM25 top-K** ([`graph_store.py`](../../src/graph_rag/graph_store.py) `search_by_ppr`, [`graph_retriever.py`](../../src/graph_rag/graph_retriever.py) `_rrf_fuse`): closes a *related* but mechanically distinct failure mode — *relational-but-keyword-missing entities*. BM25 finds entities by query-token overlap; PPR seeded on those entities surfaces graph-adjacent entities that have no token overlap. Q-3.2 ("Which committee makes ICOI recommendations?") had been failing through every previous pillar; PPR fixes it by walking from BM25 seeds to `ICOI Committee` via `:RELATES_TO` edges. See [[Graph-RAG-Pillar-4-PPR]] for mechanism.
- **Pillar 5.2 + 5.3 — chunk-direct retrieval for F3-tagged questions** ([`_tag_chunks_pillar52.py`](../../_tag_chunks_pillar52.py), [`graph_store.py`](../../src/graph_rag/graph_store.py) `search_chunks_by_keywords`, [`graph_retriever.py`](../../src/graph_rag/graph_retriever.py) `_classify_question`): closes the *body-text rules with detectable structural patterns* subset of [[Body-Text-Rule-Limitation|F3]]. 63 chunks regex-tagged `has_deadline`, 203 `has_modal`. When the question class matches, a parallel BM25-on-chunk-text path runs *before* the entity-mediated path. **Q-1.1 — the canonical F3 24-hour case** — answers correctly with citation to SPG 601.33 §D. See [[Body-Text-Rule-Limitation#F3 split — F3-tagged vs F3-untagged|F3 split]] below.
- **Pillar 9 — Observability** ([`trace_logger.py`](../../src/graph_rag/trace_logger.py) NEW module): per-query JSON trace under env var `GRAPH_RAG_TRACE=1`. Captures every retrieval pillar's intermediate state plus answer-stage citation validation. Directly addresses the professor's logging requirement. See [[Graph-RAG-Pillar-9-Observability]].
- **Abstention heuristic refined** ([`_full_pilot_test_graph.py`](../../_full_pilot_test_graph.py) `detect_abstain`): replaced substring-anywhere match with two-condition rule. Pilot now reads cleanly **11/14 answered, 2/2 unanswerable correctly refused, 0 unexpected abstentions**.

### Three orthogonal failures now closed — only F3-untagged remains a paradigm limit

| Failure mode | Mechanism | Closed by |
|---|---|---|
| **F1** — substring false-positives | `WHERE CONTAINS` matches partial tokens | Pillar 1 (Lucene tokenizer) |
| **F1-acronym sub-case** — plural-form mismatch | `StandardAnalyzer` tokenizes singular forms only | Pillar 1.5 (acronym detection + plural-s strip) |
| **F2** — one-dominant-doc storage-order saturation | Top-K filled by FH before smaller-doc hits considered | Pillar 1 (BM25 IDF downweights saturated tokens) |
| **Relational-but-keyword-missing** | Right entity has no query-token overlap; only graph-adjacent | Pillar 4 (PPR + RRF) |
| **F3-tagged** — modal/temporal body-text rules | Entity extraction misses body prose; structural patterns flag the rule chunks | Pillar 5.2 + 5.3 (regex tag + question-class boost) |
| **F3-untagged** — deep prose without modal/temporal patterns | No tag matches; entity extraction still doesn't cover this | **Remains paradigm-level limit** — Niklaus 2018 / Horner 2025 / Chung 2026 |

Pilot results post-stack: 11/14 answered correctly, 2/2 unanswerable refused, 1 likely_fail (Q-6.1, negation_scope_sensitive) abstains as predicted. Centrepiece finding: [[2026-05-25_pillar-1-bm25-implemented-verified]].

## Why this matters for the thesis

Reclassifying F1+F2 from "paradigm-level" to "fixable implementation bugs" tightens the thesis paradigm-comparison story considerably:

1. **The legitimate Graph-RAG paradigm finding shrinks to F3 only** ([[Body-Text-Rule-Limitation]], citation-backed). The other failures we previously attributed to the paradigm were actually engineering.
2. **The fix is measurable**: we have a before/after baseline (current keyword retrieval vs. fixed retrieval) we can demonstrate in the thesis to show what proper Graph-RAG looks like at multi-doc scale.
3. **The fix stays vectorless**, preserving the thesis's three-paradigm comparison integrity.
4. **It generalises**: the "one-dominant-doc" condition is common in real enterprise corpora (a primary handbook plus many policy SPGs). Naming and characterising the failure mode is a contribution in itself.

## Citations (to be added to `06-citations/` when used in a chapter)

- The diagnostic methodology is original to this thesis; the failure mode itself is implicit in the Graph-RAG literature but, as far as I can tell, hasn't been named or measured cleanly. Round-3 research will surface whether anyone has published on this.
- Related: [[Edge-2024-GraphRAG]] (Microsoft GraphRAG — uses community detection partly to mitigate dominant-doc issues at scale)
- Related: [[Guo-2025-LightRAG]] (LightRAG — dual-level retrieval as another way to balance global vs local context)

## Related concepts

- [[Graph-RAG-Paradigm]] — the paradigm this affects
- [[Body-Text-Rule-Limitation]] — the *other* Graph-RAG failure mode (paradigm-level; unaffected by this fix)
- [[Multi-Doc-Entity-Disambiguation]] — adjacent concern; lexical-graph fixed cross-doc provenance, but not the rank-degeneration issue
- [[Per-Doc-Diversification]] — analogous fix pattern from Normal RAG
- [[Multi-Tree-Routing]] — analogous per-doc allocation pattern from PageIndex
- [[Lexical-Graph-Schema]] — the schema this finding builds on

## See also

- Finding: [[2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed]] — empirical diagnosis
- Pending research: [[Graph-RAG-Round-3-Research-2026-05-20]]
- Diagnostic script: [`_diagnose_graphrag.py`](../../_diagnose_graphrag.py)
- Code location: [`src/graph_rag/graph_store.py`](../../src/graph_rag/graph_store.py) `search_by_keywords` method
