# Finding: Test-Dataset Pilot Launched + Graph RAG Keyword-Retrieval Bug Empirically Confirmed

**Tags**: #thesis-finding #engineering-bug #multi-doc

## Date

2026-05-20

## Headline

Two finding-grade events in one session:

1. **The 14-question test-dataset pilot is built and live.** Authored from byte-verified LlamaParse JSON; covers 7 archetypes × 2; saved to [`data/test_set/test_questions_pilot.json`](../../data/test_set/test_questions_pilot.json). First several questions tested through the React frontend across all 3 modes.
2. **The pilot immediately surfaced a clean, reproducible Graph RAG failure pattern that — until today — looked like the [[Body-Text-Rule-Limitation|paradigm-level limitation]]. A diagnostic Cypher audit reclassifies the core issue as an *implementation bug in the keyword-retrieval rank* at lopsided multi-doc scale, not a paradigm limitation.** This is the single most important finding of the session.

The Graph RAG schema itself is fine (post-[[2026-05-14_option-b-lexical-graph-rework-success|lexical-graph rework]]). The entities and provenance are correctly stored. The bug is in *which* entities the keyword search surfaces *first* under `LIMIT N` when one document is ~50× larger than the smallest.

## What was tested (history of change)

### Step 1 — pilot authoring (this session)

Authored 14 pilot questions following the [[Query-Archetype-Taxonomy]] (2 per archetype × 7 archetypes), grounded in byte-verified text extracted from the LlamaParse JSON for Docs 3, 4, 5, 6, 7, 8, 9. See [[2026-05-20_test-dataset-pilot-design-adr|the design ADR]] for the why behind each question and the schema.

Schema per question: `id, archetype, question, expected_answer, source {doc_name, page_number, section}, verbatim_source_text, difficulty, paradigm_predictions {normal, graph, pageindex}, rationale`.

### Step 2 — live testing in the React frontend

User tested several questions across all 3 modes:

| Q | Archetype | Predicted (G) | Normal RAG | Graph RAG | PageIndex |
|---|---|---|---|---|---|
| **Q-1.1** *(24-hour incident reporting)* | local_fact | partial | ✅ "...within **24 hours**" [Source 1] | ❌ **abstained completely** | ✅ "...within **24 hours**" [Source 1][Source 2] |
| **Q-3.2** *(ICOI Committee → President)* | relational | **correct** | ✅ full correct answer with citations to Sources 1 and 3 | ❌ **abstained**, said sources contained "tenure review committees and export control review" | (not tested yet) |
| **Q-5.1** *(ICOI vs individual COI)* | cross_doc_disambiguation | correct | (not tested in screenshots) | ⚠️ partial — got the ICOI half but said it couldn't find individual COI; retrieved wrong-topic FH sources (Sexual Misconduct p98, Ann Arbor Resources p19) | (not tested) |
| **Q-5.2** *(where institutional data defined)* | cross_doc_disambiguation | correct | (not tested) | ❌ failed completely — said "institutional data is not defined in any of the provided excerpts"; retrieved ECRT/OIE Office + sexual misconduct sources, completely wrong docs | (not tested) |
| **Q-6.1** *(political campaign on U-M email lists)* | negation_scope_sensitive | correct | ❌ **abstained** — pulled "product endorsements, lobbying, and university news communications" instead of the explicit Doc 4 p2 prohibition paragraph. Likely a chunking-boundary issue. | (not tested) | (not tested) |
| **Q-6.2** *(subsidized devices)* | negation_scope_sensitive | partial | ✅ correct — "Subsidized devices are treated as **personally owned**, not university-owned" with three sources | (not tested) | (not tested) |
| **Q-7.1** *(vacation carryover)* | unanswerable | should_abstain | ✅ correctly abstained, but with rich grounding — surfaced a Faculty Handbook paragraph noting "vacation allowance varies by faculty track and appointment" referring to Regents Bylaw 5.15 and SPG 201.64-1, then said *"I don't have enough information in the provided sources to answer this question"*. **Better behaviour than expected** — the system gave the user partial context AND abstained on the specific number. | (not tested) | (not tested) |

**Pattern across the Graph RAG failures (Q-1.1, Q-3.2, Q-5.1, Q-5.2)**: the sources retrieved are dominated by **wrong-topic Faculty Handbook chunks** (tenure committees, sexual misconduct, Ann Arbor resources, ECRT/OIE office) even when the question is clearly about a specific small policy doc (ICOI, individual COI, data privacy, device security).

### Step 3 — the diagnostic Cypher audit ([`_diagnose_graphrag.py`](../../_diagnose_graphrag.py))

Read-only audit of the `thesis-mdv2` graph to determine whether the failures are **extraction** (entities missing) or **retrieval** (entities present but unreachable). Findings:

#### 3.1 Entities ARE in the graph (extraction worked)

| Entity sought | Present? | Type |
|---|---|---|
| `ICOI Committee` | ✅ yes | Committee |
| `Institutional Conflict of Interest Committee` | ✅ yes | Committee |
| `institutional data` (and `Institutional data`, `INSTITUTIONAL DATA`) | ✅ yes (multiple casings/forms) | Data |
| `Institutional Data Resource Management Policy (SPG 601.12)` | ✅ yes | Policy |
| `Public Act 317 of 1968`, `Covered Official`, `VPRI`, `Board of Regents`, `ORSP` | ✅ all yes |  |

Doc 6 (Institutional COI) and Doc 9 (Data Privacy) sampling confirmed the right entities are linked to the right chunks.

#### 3.2 Faculty Handbook dominates the entity graph 60-40

Per-doc entity count (sorted):

| Document | Entities | Chunks | % of all entities |
|---|---:|---:|---:|
| **Faculty Handbook** | **3,807** | 529 | **59.7 %** |
| Export Control Policy | 573 | 68 | 9.0 % |
| Environmental / Climate Action | 507 | 66 | 7.9 % |
| Procurement Policy | 319 | 47 | 5.0 % |
| Individual COI in Research (Doc 7) | 151 | 14 | 2.4 % |
| Institutional COI in Research (Doc 6) | 147 | 16 | 2.3 % |
| Data Privacy SPG 601.12 (Doc 9) | 108 | 13 | 1.7 % |
| Information Security SPG 601.27 | 106 | 9 | 1.7 % |
| Sexual & Gender-Based Misconduct SPG 601.89 | 105 | 24 | 1.6 % |
| Device Security SPG 601.33 | 86 | 12 | 1.3 % |
| Acceptable Use SPG 601.07 | 61 | 12 | 1.0 % |
| Policy Hierarchy | 42 | 9 | 0.7 % |
| **Total** | **6,381** | **877** | 100 % |

**Faculty Handbook contains more entities than all 11 other docs combined** (3,807 vs 2,574). This is the dominant-doc condition we predicted in [[Multi-Doc-Entity-Disambiguation]] would stress the retrieval pipeline.

#### 3.3 Keyword substring search returns 100 % Faculty-Handbook entities in the top-25

Substring search for `'committee'` (the keyword that *should* find the ICOI Committee for Q-3.2):

Top-25 entities matched — **all 25 are from Faculty Handbook**. Including:
- `faculty committee`, `Conflict of Interest Review Committee`, `Research Policies Committee (RPC)`, `Animal Care and Use Committee (IACUC)`, `Doctoral Dissertation Committees`, `SACUA`, `Faculty Judicial Committee`, `Mental Health Advisory Committee`, `Senate Advisory Committee`, etc.

**Zero hits from Doc 6** (where the actual `ICOI Committee` entity lives). The ICOI Committee exists in the graph (verified in §3.1) but it never appears in the top-25 of a substring-match search for `'committee'`.

Substring search for `'institutional'`:

Top-25 entities matched — **all 25 are from Faculty Handbook**. Including:
- `Office for Institutional Equity` (matched the keyword purely on the office name)
- `Institutional Review Boards (IRBs)` (×5 duplicates)
- `institutional structure of this and other universities`
- `Institutional Biosafety Committee`
- `Principles of Faculty Involvement in Institutional and Academic Unit Governance`
- `institutional discipline`, `University's institutional values`, `institutional responsibilities`

**Zero hits from Doc 9** — where `institutional data` exists as a top-quality Data-type entity. The keyword `'institutional'` is so common in FH's vocabulary (institutional equity, institutional review boards, institutional values, institutional biosafety...) that it crowds out the only-place-it-actually-matters smaller doc.

## The reclassification — F1 + F2 are bugs, not paradigm limits

Before today's audit, [[2026-05-11_six-paradigm-failure-modes|Failure #1 keyword false-positives]] looked like a paradigm-level Graph-RAG flaw (keyword retrieval is inherently brittle). Today's audit shifts the framing:

| Failure mode | Old framing | New framing (post-audit) |
|---|---|---|
| **F1 — Keyword false-positives** | Paradigm-level Graph-RAG brittleness | **Implementation bug**: the `LIMIT N` clause in `search_by_keywords` fires before any ranking or per-doc balancing → Neo4j's natural storage order returns FH entities first → smaller-doc entities never appear in top-K |
| **F2 — Dominant-document drowning** | Paradigm-level + scale-induced | **Implementation bug, magnified by FH being ~60 % of all entities**: with one dominant doc, the per-doc-cap diversification (60 %) doesn't help because the FH entities included are already wrong-topic — diversification works on which doc but not on which topic |
| F3 — Body-text rule limitation (conditional/clausal rules) | Paradigm | **Still paradigm-level** (Niklaus 2018, Horner 2025, Chung 2026; per [[Body-Text-Rule-Extraction-Research-2026-05-13]]). Q-1.1 partly tests this. |
| F4 — Cross-doc shared entities | Paradigm | **Fixed engineering-wise** by [[Lexical-Graph-Schema]] (Option B). Provenance is correctly preserved per-mention. The remaining cross-doc retrieval gap is downstream of F1 — once the right entities are returned, cross-doc context works. |
| F5 — Per-doc diversification insufficient at lopsided scale | Mixed | **Implementation bug**: per-doc cap fires *after* `LIMIT` instead of *before*. Pre-LIMIT per-doc allocation (round-robin) would prevent FH from monopolising the candidate pool in the first place. |

This is **good news for the thesis**: F1, F2, F5 are fixable engineering work — and we now have a measured baseline to demonstrate the fix against. F3 remains the legitimate paradigm finding.

## Fix paths (all stay vectorless — preserves paradigm comparison)

Four levers, can be combined:

1. **Per-doc-balanced retrieval** (~1 hr) — allocate `ceil(K / N_docs)` entity slots per doc *before* the global `LIMIT`. Round-robin across docs so smaller docs are guaranteed a slot. Same logic as [[Multi-Tree-Routing]]'s per-doc allocation for PageIndex; same logic as [[Per-Doc-Diversification]]'s Fix #5 for chunks — apply the same pattern at the entity-retrieval layer.

2. **Length-based scoring** (~30 min) — `ORDER BY length(e.name) ASC` before LIMIT. Shorter entity names are more focused. `ICOI Committee` (14 chars, central) outranks `voting membership of the ICOI Committee` (38 chars, peripheral) and `Records of requests brought to the ICOI Committee and recommendations made by the ICOI Committee` (96 chars, peripheral).

3. **Multi-keyword AND filtering** (~30 min) — instead of `OR` on the keyword tokens, require entity name to match *multiple* high-value keywords. "Which **ICOI** **Committee** makes recommendations" should require ICOI ∩ Committee, not the union.

4. **Rare-term keyword extraction from the question** (~1 hr) — prioritise discriminative terms (`ICOI`, `VPRI`, `601.12`, `2/3 vote`) over common terms (`committee`, `policy`, `research`). The current question-side keyword extractor is presumably uniform-weight tokenisation; it should bias toward rare terms with high IDF in the corpus vocabulary.

**Deferred until Round-3 Graph-RAG research returns** ([[Graph-RAG-Round-3-Research-2026-05-20]], pending), so the fix lands on canonical-production patterns rather than my engineering intuition. The research prompt was authored with this concrete diagnostic data as required reading so the recommendations come back grounded in our actual failures, not generic theory.

## Why this matters for the thesis

The thesis comparison sharpens dramatically:

- **Before audit**: "Graph RAG fails on shared-entity / cross-doc questions" → could be dismissed as immature engineering.
- **After audit**: "Graph RAG's keyword-retrieval rank degenerates under one-doc dominance, with verified entity-extraction quality and verified provenance preservation; the fix is implementation-level and stays vectorless; we have a measured before/after baseline." → defensible as a system + paradigm contribution.

The Q-3.2 result (Graph RAG abstaining on what should be its strongest archetype — pure entity-role relationship) is the single most diagnostically valuable data point. It proves the paradigm has the right shape but the implementation needs the production-pattern fix.

## What was deliberately NOT done

- **Implementation deferred** — the user requested we wait for the Round-3 Deep Research to return before implementing, so the fix is grounded in production-pattern citations (Microsoft GraphRAG, LightRAG, HippoRAG, neo4j-graphrag-python) rather than my hypothesis. Research prompt with the diagnostic findings embedded as grounding context is being run separately.
- **No changes to the graph schema** — the lexical-graph schema is correct. Only the retrieval Cypher needs updating.
- **No re-ingestion** — the entities are in the graph; only retrieval needs to be fixed.

## Related concepts

- [[Graph-RAG-Paradigm]] — the paradigm; this finding adds an empirical data point on its multi-doc retrieval behaviour
- [[Graph-RAG-Keyword-Brittleness]] — the named failure mode (new concept note)
- [[Multi-Doc-Entity-Disambiguation]] — adjacent concept; updated with the 60 % dominance datapoint
- [[Per-Doc-Diversification]] — the analogous fix pattern from Normal RAG / PageIndex
- [[Lexical-Graph-Schema]] — schema is fine; only retrieval is broken
- [[Body-Text-Rule-Limitation]] — the *other* Graph RAG limitation (still paradigm-level; not affected by this finding)
- [[Test-Dataset-Pilot]] — the 14-question pilot that surfaced the bug
- [[Query-Archetype-Taxonomy]] — the taxonomy each pilot question maps to

## See also

- Pilot file: [`data/test_set/test_questions_pilot.json`](../../data/test_set/test_questions_pilot.json)
- Diagnostic script: [`_diagnose_graphrag.py`](../../_diagnose_graphrag.py)
- Diagnostic output (raw): captured in upgrade.md §13 (2026-05-20 entry)
- Decision: [[2026-05-20_test-dataset-pilot-design-adr]]
- Pending research: [[Graph-RAG-Round-3-Research-2026-05-20]]
- Prior multi-doc failure-mode characterisation: [[2026-05-11_six-paradigm-failure-modes]]
- Lexical-graph schema rework: [[2026-05-14_option-b-lexical-graph-rework-success]]
