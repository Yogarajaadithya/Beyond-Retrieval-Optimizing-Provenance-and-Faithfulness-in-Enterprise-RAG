# Research Summary: Graph RAG at 12-Doc Lopsided Scale — Round 3 (Neo4j-Focused, Bug-Grounded)

**Tags**: #research #multi-doc #engineering-bug

## Status

⏸️ **Placeholder — research prompt drafted and handed to user 2026-05-20; awaiting Deep Research result.**

Will be filled with the actual research summary (per the pattern of [[Graph-RAG-At-Scale-Research-2026-05-13|Round 1]] / [[Body-Text-Rule-Extraction-Research-2026-05-13|Round 2 — body-text rule]] / [[PageIndex-Router-Split-Research-2026-05-20|PageIndex Router-Split]]) once the user runs the prompt through Claude.ai Deep Research and drops the transcript in `docs/`.

### Status update — 2026-05-25: ✅ research returned + Pillar 1 implemented same day

Transcript: [`docs/research_2026_05_25_graph_rag_round_3_neo4j.md`](../../docs/research_2026_05_25_graph_rag_round_3_neo4j.md) (40 KB).

**Headline verdicts on the five failure modes (F1–F5):**

| Failure | Verdict | Canonical fix |
|---|---|---|
| F1 — Substring false-positives | ✅ Solvable, vectorless | Neo4j Lucene full-text index on `Entity.name` + `Chunk.text`; BM25 IDF goes negative on terms in >50 % of indexed values (auto-downweights "committee", "institutional", "policy") |
| F2 — Dominant-doc drowning | ✅ Solvable, vectorless | BM25 IDF + score-mass per-doc cap (no doc >40 % of top-K cumulative BM25 score; replaces count-based 60 %). Optional Leiden communities on the dominant doc internally |
| F3 — Conditional rules | ⚠️ **Genuinely unsolved at production quality** | **Don't fix in graph.** Keep rule text in `Chunk.text`, co-retrieve chunks alongside entities. GraphCompliance (Chung et al., WWW '26, arXiv:2510.26309) is the closest research result — GDPR-only, doesn't separately benchmark conditional-clause fidelity, dataset (GCS-300) unreleased. Our existing chunk-co-retrieval approach is exactly right; stop fighting it |
| F4 — Cross-doc shared entities | ✅ Solvable, vectorless | Personalized PageRank in Neo4j GDS, seeded on BM25-matched entities. Bridge entities (mentioned across docs) get higher PPR mass. HippoRAG pattern minus its synonymy edges (which use embeddings) |
| F5 — Diversification insufficient | ✅ Solvable, vectorless | Same as F2 — score-mass cap. Plus optional 1-call LLM doc-family classifier for query pre-filtering |

**The single most important corrective to my hypotheses going in:** I proposed length-based scoring + multi-keyword AND + rare-term keyword extraction. **The canonical answer is just Lucene BM25** — a single primitive that subsumes all three. Apache Lucene's IDF math literally does the dominant-doc downweighting; I was hand-rolling what BM25 already does.

**Critical caveats the research surfaced:**
- **F3 is genuinely unsolved.** GraphCompliance reports +4.1–7.2 pp micro-F1 on GDPR, but does NOT independently benchmark conditional-clause extraction fidelity. Our existing chunk-co-retrieval approach (lexical-graph schema returns chunks alongside entities) is the documented consensus. Stop trying to lift "must X within Y if Z" rules into triples.
- **The 12-doc dominant-doc drowning is a small-corpus artefact** that goes away at 100+ docs because IDF has more documents to work against. **Document as a scale-specific thesis finding** — it's interesting in itself.
- **77–91 % of multi-hop errors are reasoning failures, not retrieval failures** (Zarrinkia et al., arXiv:2603.14045, Mar 2026, evaluating KET-RAG on HotpotQA/MuSiQue/2Wiki). Gold answer in retrieved context 77–91 % of time but accuracy only 35–78 %, with 73–84 % of errors being LLM reasoning failures. **Implication: improving retrieval beyond a certain point has diminishing returns.** Invest equally in answer-stage prompting; report retrieval-recall@K AND answer accuracy SEPARATELY in the thesis evaluation.
- **No published production GraphRAG system is "BM25 + PPR + Cypher only" (fully vectorless).** Microsoft GraphRAG, LightRAG, HippoRAG 2, every Neo4j retriever except `Text2CypherRetriever` use embeddings somewhere on the retrieval critical path. **The fully-vectorless Graph RAG branch this thesis is building is genuinely a thesis contribution.**

**Architecture spec — 10 pillars, each annotated with which of F1–F5 it addresses** (the deliverable section at the end of the transcript). Pillars 1–6, 8–10 are vectorless; Pillar 7 (Hybrid Retriever with embeddings) is offered as an optional comparison branch and explicitly flagged as breaking vectorless purity.

**Pillar 1 implemented same day (2026-05-25)** — full write-up in [[2026-05-25_pillar-1-bm25-implemented-verified]]. The Lucene BM25 fix takes the three previously-failing pilot questions (Q-3.2, Q-5.1, Q-5.2) from `abstain/wrong` to `correct, fully-cited`. F3 (Q-1.1) still abstains as predicted; consistent with the paradigm-level limitation.

**Next pillars to implement** (this session if time permits, else next session):
- Pillar 2 — score-mass per-doc cap + IDF blend on top of BM25 (defense-in-depth)
- Pillar 5 — always co-retrieve chunk text alongside entities (mostly already done; needs verification)
- Pillars 4 (PPR) and 9 (observability) — separate session each
- Pillar 7 (Hybrid Retriever with embeddings) — explicit thesis branch as the "vectorless vs hybrid" comparison condition

## Citations actually surfaced by the research

To add to `06-citations/` as they're used in thesis chapters:
- **Edge et al. 2024** — Microsoft GraphRAG (arXiv:2404.16130); already in vault as [[Edge-2024-GraphRAG]]
- **HippoRAG / HippoRAG 2** — Gutiérrez et al., NeurIPS 2024 + arXiv:2502.14802 (Feb 2025) — current SOTA for vectorless-leaning multi-hop, +7 F1 over NV-Embed-v2
- **LightRAG** — arXiv:2410.05779 (Oct 2024 / ACL Findings 2025)
- **GraphCompliance — Chung et al., WWW '26** (arXiv:2510.26309) — Compliance Unit 4-tuple `⟨subject, conditions, constraint, context⟩` schema; closest to F3 but GDPR-only
- **Zarrinkia, Srinivasan, Thomo — Reasoning Bottleneck** (arXiv:2603.14045, Mar 2026) — the 77–91 % "gold answer present but accuracy 35–78 %" finding; critical for thesis evaluation design
- **DRIFT Search** — MSR Oct 2024 community-primed local search
- **Graphiti / Zep** — arXiv:2501.13956 (Jan 2025); temporal KG on Neo4j; not directly relevant
- **StepChain GraphRAG** — arXiv:2510.02827; +2.57 EM / +2.13 F1 over HopRAG averaged on HotpotQA/MuSiQue/2Wiki
- **EcphoryRAG** — arXiv:2510.08958; +8.2 pp avg EM over HippoRAG
- **Mafin 2.5** — VectifyAI Feb 2026; 98.7 % on FinanceBench (vendor-self-reported, replication caveat from Round 2)
- **Ontology-grounded KG for clinical QA** — *Journal of Biomedical Informatics* 2026, PMID 41610815; 98 % accuracy on 60 questions vs 37 % ChatGPT-4 + 52 % DeepSeek-R1

## What this round was designed to answer

After 2026-05-20's pilot live-test surfaced systematic Graph RAG failures, the [[2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed|Cypher diagnostic]] reclassified the core issue from "paradigm limitation" to "implementation bug in keyword-retrieval rank under one-dominant-doc conditions". Round-3 research is scoped to **answer how production GraphRAG systems handle this exact failure pattern at our exact scale (12 docs, one ~50× larger than the others)**, and to ground any implementation fix on canonical production-tested patterns rather than my engineering intuition.

The research prompt was deliberately built around our **measured** failure data, not generic theory.

## The prompt (full text, handed to user 2026-05-20)

The prompt covers a standard Graph-RAG research scope (10 sections: foundations, major approaches, Neo4j deep dive, KG construction, retrieval strategies, scale-specific recommendations, hallucination reduction, evaluation, production, recent advances) **prefaced with a `REAL-WORLD CONTEXT` section that embeds our measured diagnostic findings** so the researcher must address them concretely.

Five named failure modes the research must address:

| Code | Failure | Empirical evidence |
|---|---|---|
| **F1** | Keyword false-positives (substring drowning) | Q-3.2 retrieved tenure-review committees instead of ICOI Committee; Q-5.2 retrieved Office for Institutional Equity instead of Institutional Data Resource Management Policy |
| **F2** | Dominant-document drowning | FH = 3,807 of 6,381 entities = 59.7 %; top-25 substring matches for both `'committee'` and `'institutional'` are **100 % Faculty Handbook**, zero hits from the smaller docs that contain the actually relevant entities |
| **F3** | Body-text-rule limitation | Q-1.1 (the 24-hour reporting rule); persistently paradigm-level per [[Body-Text-Rule-Extraction-Research-2026-05-13]] |
| **F4** | Cross-doc shared entities | Already fixed engineering-wise by [[Lexical-Graph-Schema]]; remaining gap is downstream of F1/F2 |
| **F5** | Per-doc diversification insufficient at lopsided scale | 60% cap fires *after* `LIMIT`, so smaller-doc entities are already truncated before diversification runs |

Plus targeted questions added on top of the standard research scope:

- **Q-A**: How do production GraphRAG systems (Microsoft GraphRAG, LightRAG, HippoRAG, neo4j-graphrag-python) handle keyword false-positives without re-introducing embeddings into retrieval?
- **Q-B**: What's the canonical pattern when one doc is ~10–50× larger than the others?
- **Q-C**: For cross-doc multi-hop questions at 12-doc scale, what's the production pattern (hierarchical community summaries, multi-hop Cypher, sub-agent per doc with reducer, ...)?
- **Q-D**: Has anyone made measurable progress on body-text-rule extraction beyond Niklaus 2018, Horner 2025, Chung 2026?
- **Q-E**: What ranking signal do production systems use *before* the `LIMIT` truncation? (Length-based scoring, IDF-like penalisation, doc-balanced sampling, ...)
- **Q-F**: Canonical question-side keyword extraction biased toward rare/discriminative terms?
- **Q-G**: Per-doc allocation **before** `LIMIT` — concrete Cypher patterns?

The prompt also includes an **honesty contract** (per the established pattern from Round-2 PageIndex research): if F3 is still genuinely unsolved at production quality as of 2026, the researcher must say so explicitly and tell us to stop trying to fix it in the graph — empty findings on a question are findings.

## Required deliverable

Per the prompt:

1. Executive summary (1 page) addressing F1–F5 explicitly
2. Decision framework (when to use Graph RAG vs not) with a row for "one-doc-dominates" scale conditions
3. Deep technical comparison of approaches
4. **Direct verdicts on F1–F5** — for each, name the best production-tested solution that stays vectorless, cite the source, give a one-line implementation sketch
5. Neo4j-specific implementation guide with code snippets that address F1–F5
6. **Architecture spec at the end** — 10 numbered pillars, each annotated with which of F1–F5 it addresses, ready to paste into Claude Code

## Hypotheses going in

These are my engineering-intuition hypotheses; the research will validate or correct them:

1. **F1 + F2 + F5 are likely solved in production by some combination of**:
   - Per-doc-balanced allocation *before* `LIMIT` (the same pattern as [[Multi-Tree-Routing|PageIndex per-doc allocation]] and [[Per-Doc-Diversification]])
   - Length-based focus scoring (`ORDER BY length(e.name) ASC`)
   - Multi-keyword `AND` filtering instead of `OR`
   - Question-side rare-term extraction (TF-IDF or LLM-instructed)
   - All four stay vectorless

2. **F3 is likely still paradigm-level** per Round-2 PageIndex research (which already established the body-text-rule literature is stagnant). Research will likely tell us: leave rules in chunks, return chunks alongside entities, let answer LLM read both.

3. **F4 is already solved** by the lexical-graph rework; remaining gap is downstream of F1/F2.

If the research confirms the production patterns I hypothesise, implementation is straightforward (~3–4 hrs). If it surfaces something unexpected (e.g., a published technique I haven't seen), we follow the published pattern.

## What we already have ready

To make the research-to-implementation cycle as short as possible, the supporting artefacts are already in place:

- **The pilot** ([`data/test_set/test_questions_pilot.json`](../../data/test_set/test_questions_pilot.json)) — 14 ground-truth questions to test the fix against
- **The diagnostic script** ([`_diagnose_graphrag.py`](../../_diagnose_graphrag.py)) — re-runnable to measure before/after entity-retrieval distribution
- **The lexical-graph schema** ([[Lexical-Graph-Schema]], implemented 2026-05-14) — no schema changes anticipated
- **The Graph RAG pipeline code** ([`src/graph_rag/graph_store.py`](../../src/graph_rag/graph_store.py) `search_by_keywords`) — single method to refactor

Once the research returns: implement the canonical pattern → re-run the diagnostic → re-run the pilot → verify Q-3.2, Q-5.1, Q-5.2 move to `correct` while Q-1.1 stays at `abstain` (because Q-1.1 tests F3 which is orthogonal to F1/F2).

## Citations expected to surface

Hypothesised based on Round-1 + Round-2 research:

- [[Edge-2024-GraphRAG]] — Microsoft GraphRAG; community detection as one way to balance dominant docs
- [[Guo-2025-LightRAG]] — LightRAG; dual-level retrieval as another
- [[Gutierrez-2024-HippoRAG]] — HippoRAG; personalized PageRank as a third
- New: anything published 2025–2026 on Neo4j-native ranking signals for entity retrieval

If anything new surfaces (new papers, new neo4j-graphrag library features), it goes into `06-citations/`.

## Related concepts

- [[Graph-RAG-Paradigm]]
- [[Graph-RAG-Keyword-Brittleness]] — the specific failure mode this research targets
- [[Multi-Doc-Entity-Disambiguation]]
- [[Lexical-Graph-Schema]]
- [[Body-Text-Rule-Limitation]]

## See also

- Finding that triggered this research: [[2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed]]
- Concept summarising the failure mode: [[Graph-RAG-Keyword-Brittleness]]
- Prior research rounds: [[Graph-RAG-At-Scale-Research-2026-05-13]], [[Body-Text-Rule-Extraction-Research-2026-05-13]], [[PageIndex-At-Scale-Research-2026-05-18]], [[PageIndex-Router-Split-Research-2026-05-20]]
- Diagnostic script: [`_diagnose_graphrag.py`](../../_diagnose_graphrag.py)
- Pilot dataset: [`data/test_set/test_questions_pilot.json`](../../data/test_set/test_questions_pilot.json)
- Transcript (pending): `docs/research_2026_05_2X_graph_rag_round_3.md` (TBD when user returns with result)
