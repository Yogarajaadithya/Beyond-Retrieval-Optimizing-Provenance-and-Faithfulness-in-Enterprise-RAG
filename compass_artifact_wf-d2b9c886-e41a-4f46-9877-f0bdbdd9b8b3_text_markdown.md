# Graph RAG with Neo4j: A Decision-Ready Report and Architecture Spec for a 12-Document Policy Corpus

## TL;DR
- **F1 (keyword false-positives) and F2 (dominant-doc drowning) are fundamentally retrieval-signal problems, not graph-topology problems.** No production GraphRAG system (Microsoft GraphRAG, LightRAG, HippoRAG/2, neo4j-graphrag-python, GraphCompliance) uses pure substring matching on entity names as its primary retrieval signal — they all use either embeddings (HippoRAG, LightRAG, Microsoft Local Search, every Neo4j retriever except `Text2CypherRetriever`), Lucene-tokenized full-text + BM25 (Neo4j fulltext index, `HybridRetriever`), or community summaries (Microsoft Global/DRIFT). To stay "as vectorless as possible," the highest-leverage move is to swap `WHERE e.name CONTAINS keyword` for a **Neo4j Lucene full-text index on Entity.name with BM25 scoring** plus IDF-style downweighting — this preserves the vectorless framing because BM25 is lexical, not semantic.
- **F3 (conditional/clausal rule extraction) is genuinely unsolved at production quality as of late 2026.** GraphCompliance (Chung et al., arXiv:2510.26309, accepted WWW '26) defines a 4-tuple Compliance Unit schema `⟨subject, conditions, constraint, context⟩` and reports +4.1–7.2 pp micro-F1 over RAG baselines on 300 GDPR scenarios, but extraction itself is still a single offline LLM call and the paper does not benchmark conditional-clause extraction fidelity separately. **Stop trying to lift "X must happen within Y if Z" rules into clean triples**; keep the rule text in `Chunk.text` and retrieve chunks alongside entities — which is exactly what the lexical-graph rework already enables.
- **For a 12-doc corpus with one 585-chunk dominant document, the most cost-effective architecture is a hybrid lexical-only retriever (Neo4j fulltext BM25 on Entity.name + Chunk.text → 1-hop entity expansion → MMR + IDF reweighting) with optional VectorCypherRetriever as a thesis-comparison branch.** Microsoft-style hierarchical communities are overkill below ~50 docs; HippoRAG-style Personalized PageRank is the single most promising vectorless-leaning upgrade if F4 (cross-doc shared entities) becomes the dominant failure.

---

## 1. Executive Summary — Verdicts on F1–F5

| Failure | One-line verdict | Best vectorless-leaning fix | Paradigm cost |
|---|---|---|---|
| **F1 — Substring false positives** | Solvable. The fix is BM25/Lucene full-text + IDF, not embeddings. | Neo4j `CREATE FULLTEXT INDEX` on `Entity.name` (and `Chunk.text`); query via `db.index.fulltext.queryNodes` with Lucene operators (`AND`, `~`, phrase quotes). | None — BM25 is lexical. |
| **F2 — Dominant-document drowning** | Partially solvable. Per-doc cap helps; the real fix is IDF + topical communities, not embeddings. | (a) Use BM25 (already downweights common terms via IDF); (b) Add Leiden community labels to entities so the retriever can require the question's matched community before counting hits; (c) Tighten per-doc cap to **≤2 chunks** from any single doc unless the query explicitly names that doc. | None if BM25-only; minor cost if you add community detection (one-time index step). |
| **F3 — Conditional/clausal rules** | **Unsolved at production quality.** GraphCompliance is the SOTA and is still a research prototype on GDPR only; even it does not separately benchmark conditional-clause extraction fidelity. | **Don't fix in the graph.** Keep rule text in `Chunk.text`, ensure chunks are retrieved alongside entity neighborhoods, and let the answer LLM reason over the text. | None — this is the honest answer. |
| **F4 — Cross-doc shared entities** | Solvable. Lexical-graph rework already preserves per-mention provenance. The remaining issue is *ranking*: dominant-doc mentions still surface first. Fix with PPR or query decomposition. | Personalized PageRank seeded on the query's matched entities, with restart probability spread across docs — biases toward bridge entities that connect docs (HippoRAG pattern, vectorless if you skip synonym edges). | Low — PPR runs in Neo4j GDS without embeddings. |
| **F5 — Per-doc diversification insufficient at lopsided scale** | Solvable. Combine BM25 IDF + tighter per-doc cap (≤2) + community-aware MMR. | Replace count-based 60% cap with **score-mass cap** (no single doc may contribute more than X% of the top-K BM25 score sum). | None. |

**Honesty contract:** F3 is genuinely unsolved. F1, F2, F4, F5 are solvable without embeddings, but each requires moving from `CONTAINS` substring match to Lucene/BM25 — which is still lexical, not semantic, and therefore preserves the "as vectorless as possible" framing of the thesis. The only failure that *might* push you to embeddings is multi-hop cross-doc disambiguation (F4 + variant of Q-C), and even there HippoRAG's PPR approach gets most of the way without putting embeddings on the retrieval critical path.

---

## 2. Decision Framework: When to Use Graph RAG

### When Graph RAG wins over Vector RAG
- Questions require **multi-hop reasoning** across entities (HippoRAG 2 reports +7 F1 over NV-Embed-v2, the state-of-the-art embedding retriever, on associative tasks; arXiv:2502.14802).
- Corpus has **dense entity overlap** across documents (cross-doc reasoning; Microsoft GraphRAG, Edge et al., arXiv:2404.16130).
- Answers require **global/holistic** synthesis ("themes across the corpus") — vector RAG demonstrably collapses on this; GraphRAG global search was designed for it.
- **Provenance and auditability** are first-class requirements (e.g., regulatory, legal) — graph paths give explicit traceability.
- The corpus has **explicit relational structure** the LLM can recover (org charts, policy cross-references, citation graphs).

### When Graph RAG is a poor fit
- Corpus is small (<5 docs), highly self-contained, with little cross-doc reasoning required.
- Questions are mostly **semantic-similarity / paraphrase** ("find me the policy about X") — pure vector RAG wins on cost and latency.
- Update frequency is high and you don't need temporal reasoning (vector store re-indexes are cheap; graph rebuilds are not).
- You don't have budget for **extraction costs** (Graph RAG indexing requires LLM calls per chunk for entity/relation extraction).

### Scale-specific decision matrix

| Corpus size | Best pattern | Notes |
|---|---|---|
| 1–5 docs | Long-context LLM or PageIndex (vectorless tree). | Graph RAG overkill. |
| **5–20 docs (USER)** | **Lexical-graph + BM25 entity index + 1-hop expansion + MMR**. Optional: VectorCypherRetriever as a comparison branch. Skip communities. | Communities don't pay off at this scale; per-doc cap is essential. |
| 20–100 docs | Lexical-graph + hybrid retriever (BM25 + vector rerank) + optional Leiden communities at level 0. | Microsoft GraphRAG starts paying off around 100 docs. |
| 100–1K docs | Microsoft GraphRAG (Local + Global + DRIFT) or LightRAG dual-level. | Hierarchical communities essential. |
| 1K–10K docs | Microsoft GraphRAG with dynamic community selection (MSR 2024 optimization). | Cost matters; pre-compute summaries aggressively. |
| 10K+ docs | Sharded graph + HippoRAG 2 PPR + community summaries. | Enterprise pattern. |

### **The "one dominant document" row (your case)**

| Condition | What changes |
|---|---|
| One doc ≥10× any other in chunks/entities | (a) Per-doc cap must be **score-mass** based, not count-based; (b) BM25 IDF is your friend — common terms like "committee" inside the dominant doc get correctly downweighted; (c) Community detection on the dominant doc *internally* (sub-Leiden) helps localize sub-topics so the retriever doesn't conflate "tenure committee" with "ICOI committee"; (d) Consider **per-doc keyword inverse frequency** — if a keyword appears in N% of one doc's chunks but only one chunk of another, the rare-doc chunk should rank higher. |

---

## 3. Major Graph RAG Approaches — Comparative Analysis

### 3.1 Microsoft GraphRAG (Edge et al., arXiv:2404.16130, April 2024)
Pipeline: documents → LLM entity/relation extraction → graph construction → **Leiden hierarchical community detection** (Traag et al. 2019) → LLM-generated community summaries → query-time Local Search (entity-anchored), Global Search (map-reduce over community summaries), or **DRIFT Search** (community-primed local search; MSR Oct 2024).
- The paper notes: *"our analysis uses exact string matching for entity matching … However, softer matching approaches can be used with minor adjustments. Furthermore, GraphRAG is generally resilient to duplicate entities since duplicates are typically clustered together for summarization."*
- Local Search uses **vector search over entity embeddings + graph traversal + text chunk retrieval** — NOT pure substring matching. So Microsoft's own production answer to F1 is hybrid.
- **Helps F1**: Indirectly, via community-based reranking. **F2**: Yes — communities smooth out doc-size imbalance. **F3**: Has optional `extract_claims` for atomic claims but conditional clauses still flatten. **F4**: Yes — community summaries explicitly aggregate across docs. **F5**: Yes for global; not for local.

### 3.2 LightRAG (arXiv:2410.05779, Oct 2024; ACL Findings 2025)
Dual-level retrieval: at query time, an LLM extracts **low-level keywords** (specific entities) and **high-level keywords** (themes). These are matched to entities/relations using **vector similarity** in the published implementation (arXiv §retrieval). So LightRAG is NOT vectorless on the retrieval path despite its name.
- Cheaper than Microsoft GraphRAG (no community summarization step); incremental updates are O(new chunks), not O(corpus).
- **Helps F1**: Via embeddings, not lexical fix. **F2**: Modestly via dual-level. **F3**: No. **F4**: Yes, low/high split bridges docs. **F5**: No.

### 3.3 HippoRAG / HippoRAG 2 (Gutiérrez et al., NeurIPS 2024; arXiv:2502.14802, Feb 2025)
Neurobiologically inspired: LLM OpenIE → KG of phrase + passage nodes → **synonymy edges added when two entity-name embeddings have cosine ≥ 0.8** (default `SYNONYM_THRESH=0.8`, per the official OSU-NLP-Group/HippoRAG repo) → query-time NER + retrieval-encoder seed nodes → **Personalized PageRank** over the KG → top passages.
- HippoRAG 2 adds dense+sparse fusion and LLM-based triple filtering ("recognition memory"), and reports +7 F1 over NV-Embed-v2 (the state-of-the-art embedding retriever) on MuSiQue/2Wiki/HotpotQA at lower indexing cost than GraphRAG/RAPTOR/LightRAG.
- The synonymy edges (cosine ≥ 0.8 on entity name embeddings) are the **only embedding dependency**. If you skip them, you keep PPR — which is fully vectorless.
- **Helps F1**: Indirectly — PPR scoring is structural, not lexical, so it doesn't get fooled by substring matches once seed nodes are right. **F2**: Yes — PPR naturally normalizes against degree; bridge entities outrank high-frequency mentions. **F3**: No. **F4**: Strongly — PPR is the canonical answer to cross-doc shared entities. **F5**: Yes.

### 3.4 neo4j-graphrag-python (official Neo4j library)
Retriever catalog (`neo4j_graphrag.retrievers`):
- `VectorRetriever` — pure vector index search over `Chunk.embedding`.
- `VectorCypherRetriever` — vector seed, then user-defined Cypher expands neighborhood (e.g., "go 2–3 hops in entity graph").
- `HybridRetriever` — combines Neo4j vector index + Neo4j Lucene full-text index (BM25-style scoring).
- `HybridCypherRetriever` — hybrid seed + Cypher expansion. Neo4j's documented production answer to F1/F2.
- `Text2CypherRetriever` — LLM generates Cypher from natural language.
- Pipelines: `SimpleKGPipeline`, `LexicalGraphBuilder` (the user already uses this pattern), `SchemaFromTextExtractor`.
- Entity resolution: `SinglePropertyExactMatchResolver` (exact), `SpaCySemanticMatchResolver` (spaCy embeddings, cosine ≥ 0.8 default), `FuzzyMatchResolver` (RapidFuzz string similarity, no embeddings — this is the vectorless option).
- **Helps F1**: `HybridRetriever` or `FuzzyMatchResolver` for ingest-time dedupe. **F2**: `HybridCypherRetriever` with score-mass cap in Cypher. **F3**: No native support. **F4**: Lexical-graph builder + resolver. **F5**: Custom Cypher in retrieval_query.

### 3.5 GraphCompliance (Chung et al., arXiv:2510.26309, WWW '26)
Two-graph architecture: **Policy Graph** (regulatory text → premises + Compliance Units as 4-tuples `⟨subject, conditions, constraint, context⟩` with REFERS_TO edges) and **Context Graph** (scenario → SAO/ER triples). A "compliance gate" performs deterministic structural analysis before LLM judgment.
- Headline result: **+4.1–7.2 pp micro-F1** over LLM-only and RAG baselines on 300 GDPR scenarios. Chapter V (deontic decision-tree-like structure): 99.2% Recall, 4.4% FPR vs baseline 52.2% FPR.
- CUs are extracted by **a single offline LLM call** prompted with the 4-tuple schema. Cross-references are extracted via regex + small LLM.
- The schema *represents* conditionals (`condition` is a first-class field), but the paper does **not** independently benchmark conditional-clause extraction fidelity. GDPR-only evaluation; authors claim "policy-agnostic by design" but provide no cross-regulation evidence. Dataset (GCS-300) is not publicly released.
- **Helps F1**: Marginally (the gate is deterministic). **F2**: No direct fix. **F3**: Provides the *representation* but does not solve extraction. **F4**: Cross-reference edges help. **F5**: No.

### 3.6 Other recent work on conditional rule extraction
- **RAGulating Compliance** (Agarwal et al., arXiv:2508.09893, MasterControl AI Research, ISWC 2025 Companion): multi-agent SPO triplet extraction from regulations + grounded QA. Research prototype, no separate conditional slot.
- **PrivComp-KG** (Garza et al., arXiv:2404.19744, UMBC 2024): pre-built GDPR ontology + SWRL rule deduction. Uses a hand-crafted ontology, not extracted rules.
- **Kovari et al.** (arXiv:2505.11946, May 2025, EU AIMS5.0 project): EU AI Act compliance Q&A comparing Naive RAG vs Graph RAG. No conditional formalization.
- **Compliance-to-Code** (Li et al. 2025a, cited in GraphCompliance): compiles KG-derived requirements into executable checks. Closest to "rule → code" but still relies on offline LLM extraction.
- **Verdict on F3**: None of these solve conditional-clause extraction at production quality. The consensus is: leave rules in body text, retrieve text chunks alongside entities, let the answer LLM reason. **This is what the user is already doing.**

### 3.7 LlamaIndex / LangChain
- LlamaIndex `KnowledgeGraphIndex` (older, deprecated for new builds) and `PropertyGraphIndex` (current; supports schema-guided extractors and Neo4j store).
- LangChain `GraphCypherQAChain` and `Neo4jVector` — focused on Text2Cypher and hybrid vector+graph patterns.

### 3.8 PageIndex (your other paradigm — VectifyAI)
Vectorless reasoning-based RAG: documents → LLM-generated hierarchical TOC tree → LLM traverses tree to find relevant nodes. Mafin 2.5 (VectifyAI, released February 2026), built on PageIndex, achieved 98.7% on FinanceBench (with both ChatGPT-4o and DeepSeek-v3 backbones) vs ~50% for traditional vector RAG and ~31% for GPT-4o direct (VectifyAI/Mafin2.5-FinanceBench GitHub repository). Strong on single-document deep reading; weak on cross-doc and at scale (each query needs LLM-driven tree traversal). Complementary to Graph RAG, not a substitute.

---

## 4. Direct Verdicts on F1–F5 (with one-line implementation sketches)

### F1 — Substring match drowning ("committee" matching every committee)
- **Best vectorless fix:** Neo4j **Lucene full-text index** on `Entity.name` with BM25 scoring. The Apache Lucene IDF formula goes *negative* for terms appearing in >50% of indexed entities — exactly what you want for "committee" / "institutional" / "policy" inside the dominant doc.
- **Sketch:** `CREATE FULLTEXT INDEX entity_name_ft FOR (e:Entity) ON EACH [e.name]` then `CALL db.index.fulltext.queryNodes("entity_name_ft", "ICOI AND committee") YIELD node, score`.
- **Paradigm cost:** None. BM25 is lexical.
- **If you must accept the hybrid compromise:** `HybridRetriever` (vector + fulltext, RRF fused). Documented as Neo4j's production answer. **This breaks vectorless framing** — flag it in the thesis.

### F2 — Dominant-document drowning
- **Best vectorless fix:** Combine (a) BM25 (IDF downweights common terms automatically); (b) **score-mass per-doc cap** (no doc may contribute >40% of top-K cumulative BM25 score); (c) **Leiden communities on the dominant doc internally** so retrieval can localize within a sub-topic.
- **Sketch:** After BM25 yields candidates, in Cypher:
  ```
  WITH e, score, e.doc_id AS doc
  WITH collect({e:e, s:score, d:doc}) AS hits, sum(score) AS total
  UNWIND hits AS h
  WITH h, total, sum(h.s) OVER (PARTITION BY h.d) AS doc_mass
  WHERE doc_mass / total < 0.4 OR rank(h.s) <= 1
  ```
- **Paradigm cost:** None.

### F3 — Conditional/clausal rule extraction
- **Verdict: Genuinely unsolved.** Don't fight it.
- **Best practice (already what you do):** Keep rule text in `Chunk.text`. When entities are retrieved, **always also return their `MENTIONED_IN` chunks' text** so the answer LLM sees "report within 24 hours…" verbatim. Optionally tag chunks with a `Chunk.has_deadline` boolean (cheap LLM pass) to bias retrieval toward rule-bearing chunks for "how many hours" / "within how long" questions.
- **Implementation sketch:** Cypher returns `chunk.text` alongside entity neighborhood; add a `:Rule` label on chunks containing modal verbs ("must", "shall", "within N hours/days") via a one-time regex/LLM pass.
- **Paradigm cost:** None. This is the documented consensus.

### F4 — Cross-doc shared entities
- **Best vectorless fix:** **Personalized PageRank** seeded on query-matched entities, computed in Neo4j GDS (`gds.pageRank.stream` with `sourceNodes`). Bridge entities (those mentioned across docs) get higher PPR mass, surfacing cross-doc reasoning.
- **Sketch:** `CALL gds.pageRank.stream('entityGraph', {sourceNodes: $seedEntityIds, dampingFactor: 0.85, maxIterations: 20}) YIELD nodeId, score ORDER BY score DESC LIMIT 20`.
- **Paradigm cost:** None (pure graph algorithm). HippoRAG's synonymy edges add embeddings; skip them — PPR alone helps.

### F5 — Per-doc diversification insufficient
- **Best vectorless fix:** Replace count-based 60% cap with **BM25-score-mass cap** (no doc >40% of total top-K score). Optionally add **query-aware doc filter**: if the query LLM-classifies as "scoped to one doc family" (SPG vs Faculty Handbook vs Title IX), pre-filter candidates to that doc family before BM25.
- **Sketch:** Two-stage Cypher with `WHERE doc.family = $predictedFamily OR $predictedFamily IS NULL`.
- **Paradigm cost:** None (the LLM doc-family classifier is a one-call LLM step, not retrieval embeddings).

---

## 5. Neo4j-Specific Implementation Guide

### 5.1 Replace `e.name CONTAINS keyword` with a Lucene full-text index

```cypher
// One-time: create full-text indexes
CREATE FULLTEXT INDEX entity_name_ft IF NOT EXISTS
FOR (e:Entity) ON EACH [e.name];

CREATE FULLTEXT INDEX chunk_text_ft IF NOT EXISTS
FOR (c:Chunk) ON EACH [c.text];

// Query-time: Lucene query for entities
CALL db.index.fulltext.queryNodes("entity_name_ft", $luceneQuery)
YIELD node AS e, score
WHERE score > $minScore
WITH e, score
// 1-hop expansion preserving provenance
OPTIONAL MATCH (e)-[:MENTIONED_IN]->(c:Chunk)-[:PART_OF]->(d:Document)
OPTIONAL MATCH (e)-[r:RELATES_TO]-(other:Entity)
RETURN e, score, collect(DISTINCT {chunk: c, doc: d}) AS provenance,
       collect(DISTINCT {rel: type(r), neighbour: other.name}) AS neighbourhood
ORDER BY score DESC
LIMIT 20
```

The `$luceneQuery` should be built from the user question by extracting capitalized phrases as exact-quoted terms (`"ICOI Committee"`) and content words as `AND`-joined required terms, with `~` fuzzy on long entity names. This single change addresses F1 directly.

### 5.2 Score-mass diversification (fixes F5)

```cypher
CALL db.index.fulltext.queryNodes("entity_name_ft", $luceneQuery)
YIELD node AS e, score
MATCH (e)-[:MENTIONED_IN]->(c:Chunk)-[:PART_OF]->(d:Document)
WITH e, score, d.id AS doc_id
WITH collect({e:e, s:score, d:doc_id}) AS hits, sum(score) AS total_score
UNWIND hits AS h
WITH h, total_score,
     reduce(s = 0.0, x IN [hit IN hits WHERE hit.d = h.d] | s + x.s) AS doc_mass
WHERE doc_mass / total_score < 0.4
WITH h
ORDER BY h.s DESC
RETURN h.e AS entity, h.s AS score
LIMIT 10
```

### 5.3 Personalized PageRank for cross-doc bridges (fixes F4)

```cypher
// Build a named GDS projection once
CALL gds.graph.project('entityGraph', 'Entity', {
  RELATES_TO: {orientation: 'UNDIRECTED'}
});

// At query time, with seed entity IDs from BM25:
CALL gds.pageRank.stream('entityGraph', {
  sourceNodes: $seedIds,
  dampingFactor: 0.85,
  maxIterations: 20
}) YIELD nodeId, score
WITH gds.util.asNode(nodeId) AS e, score
MATCH (e)-[:MENTIONED_IN]->(c:Chunk)-[:PART_OF]->(d:Document)
RETURN e.name, score, collect(DISTINCT d.id) AS docs
ORDER BY score DESC
LIMIT 15
```

### 5.4 Lexical-graph schema (the user already has this)

```
(:Document {id, title, family})
  <-[:PART_OF]-(:Chunk {id, text, index, doc_id, has_deadline})
    <-[:MENTIONED_IN]-(:Entity {name, label, canonical_id})
      -[:RELATES_TO]->(:Entity)
```

Add for F3 mitigation: `Chunk.has_deadline` boolean, `Chunk.modal_verbs` array (`["must","shall"]`). Add for F2: `Entity.community_id` (Leiden output), `Entity.doc_idf` (precomputed inverse-doc-frequency over the corpus's docs).

### 5.5 Entity resolution at 12-doc scale (cross-doc ORSP, Board of Regents, VPRI)

The user's MERGE-on-name plus lexical-graph provenance already handles distinct-mention preservation. For the canonicalization layer:
- **First pass:** `SinglePropertyExactMatchResolver` (vectorless) — merge `(:Entity {name: "ORSP"})` instances across docs.
- **Second pass (vectorless option):** `FuzzyMatchResolver` (RapidFuzz `fuzz.WRatio` ≥ 0.85) — catches "U-M ORSP" vs "Office of Research and Sponsored Projects" only if abbreviations are spelled out; misses true synonyms.
- **Second pass (hybrid option, breaks vectorless framing):** `SpaCySemanticMatchResolver` at `similarity_threshold=0.8` — uses spaCy static embeddings (`en_core_web_lg`); cheap, deterministic, no LLM at inference, but technically vector-based.

### 5.6 Optional: VectorCypherRetriever as a thesis-comparison branch

If the thesis benchmarks Vector RAG and Graph RAG separately, a third "Graph+Vector hybrid" branch using `VectorCypherRetriever` over `Chunk.embedding` with the same lexical-graph schema gives a fair head-to-head and lets you quantify exactly how much the vector dependency adds. From Neo4j's documented pattern:

```python
retrieval_query = """
WITH node AS chunk
MATCH (chunk)<-[:MENTIONED_IN]-(e:Entity)-[r:RELATES_TO*1..2]-(other:Entity)
RETURN chunk.text AS context,
       collect(DISTINCT e.name) AS seed_entities,
       collect(DISTINCT other.name) AS neighbours
"""
retriever = VectorCypherRetriever(driver, "chunk_embedding", retrieval_query, embedder)
```

### 5.7 Text2Cypher — when worth it

Per Neo4j's Text2Cypher guide (Gilmore, Feb 2026), Text2Cypher is unreliable for production unless paired with full-text index hints in the schema prompt and few-shot examples. For a 12-doc thesis corpus, **skip Text2Cypher** — the entity-anchored retrieval pattern is more reliable and more comparable across paradigms.

---

## 6. Knowledge Graph Construction Best Practices

- **Extraction:** Stick with LLM-based (your GPT-5.4 "Level-2" prompt is appropriate). The `--doc-context` per-doc domain hint is a documented best practice (Edge et al. 2024 emphasizes "user persona / domain priming"). Cap completion tokens generously per chunk; 8K is fine.
- **Schema-guided vs schema-free:** For a 12-doc policy corpus with known domains (research compliance, IT, HR, conflict of interest, Title IX), **schema-guided** with a Pydantic/JSON-schema for entity types (`Office`, `Committee`, `Role`, `Policy`, `Definition`, `Rule`, `Process`, `System`, `DataCategory`) and relation types (`REPORTS_TO`, `DEFINED_IN`, `APPLIES_TO`, `REVIEWS`, `OWNS`, `REQUIRES`) outperforms open extraction. Allow `:Other` for novel types.
- **Validation:** Reject triples where subject or object is empty or matches a stopword list ("policy", "university" alone). Reject if both endpoints are abstract nouns with no document anchor.
- **Resolution:** Exact-match first, then `FuzzyMatchResolver` (vectorless). For acronym-to-expansion canonicalization, maintain a hand-curated alias file (`ORSP → Office of Research and Sponsored Projects`, `VPRI → Vice President for Research`) — 12 docs is small enough for this to be tractable.
- **Incremental vs full rebuild:** At 12-doc scale, full rebuilds are <1 hour and cheaper to reason about than incremental update bugs. Rebuild on every corpus change.

---

## 7. Retrieval Strategies — What Mitigates F1 Without Embeddings

| Strategy | Vectorless? | Helps F1? | Notes |
|---|---|---|---|
| Substring `CONTAINS` (current) | Yes | **No — actively causes F1** | Baseline. |
| Lucene full-text + BM25 | Yes | **Yes** | IDF auto-downweights "committee", "institutional"; phrase quoting fixes exact-name matches; this is the primary recommendation. |
| Personalized PageRank | Yes | Yes (indirectly via structural scoring) | Best fix for F4; supplementary for F1. |
| Leiden communities + community-aware match | Yes | Partial | Adds topic filter on top of BM25. |
| `HybridRetriever` (vector + fulltext, RRF) | **No** | Yes | Production gold standard but breaks vectorless framing. |
| `VectorCypherRetriever` (vector seed + Cypher) | **No** | Yes | Neo4j's documented answer. Breaks framing. |
| HippoRAG-style synonymy edges (cosine ≥0.8) | **No** | Yes | Soft variant; embeddings live in the graph, not in the retrieval decision per se — defensible "translucent" compromise. |
| Text2Cypher | Yes (if no embedded examples) | Sometimes | Unreliable at small schemas without fine-tuning. |

---

## 8. Hallucination Reduction Through Graph Structure

Graph RAG reduces hallucination primarily through **provenance**: every retrieved entity has a `MENTIONED_IN` edge to a chunk and a `PART_OF` edge to a document. Post-generation, you can validate that every claim in the LLM's answer corresponds to an entity or relation in the retrieved subgraph — if it doesn't, flag as potential hallucination.

Concrete pattern for this thesis:
- After answer generation, run a second LLM pass: "List every entity and every claim in this answer." For each, check `MATCH (e:Entity {name: $name})` exists in the retrieved subgraph; for each claim, check the supporting chunk text is in the retrieved context.
- Report **citation density** (entities cited / entities in answer) as a graph-aware metric alongside RAGAS faithfulness.

Tredence (2026) frames this as "visual path provenance." One controlled study, *"Ontology-grounded knowledge graphs for mitigating hallucinations in large language models for clinical question answering"* (Journal of Biomedical Informatics, 2026, PMID 41610815), reports that an ontology-grounded Graph RAG framework achieved 98% accuracy (59/60 questions) vs. 37% for ChatGPT-4 and 52% for DeepSeek-R1 alone, reducing hallucination rates from ~63%/48% to 1.7%. Take that magnitude with the standard skepticism for single-domain studies, but the direction is robust.

---

## 9. Evaluation and Benchmarks

- **Multi-hop QA benchmarks:** HotpotQA, MuSiQue, 2WikiMultiHopQA. HippoRAG 2 reports superior performance over GraphRAG, RAPTOR, LightRAG on all three at lower indexing cost (arXiv:2502.14802). StepChain GraphRAG (arXiv:2510.02827) reports +2.57 EM / +2.13 F1 over HopRAG averaged across the three. EcphoryRAG (arXiv:2510.08958) improves the average EM from 0.392 to 0.474 (+8.2 pp) and average F1 to 0.547 across 2WikiMultiHop, HotpotQA, and MuSiQue, including a 24.5% relative EM gain on HotpotQA alone over the strong HippoRAG baseline.
- **Critical finding** (Yasaman Zarrinkia, Venkatesh Srinivasan, Alex Thomo, *"The Reasoning Bottleneck in Graph-RAG: Structured Prompting and Context Compression for Multi-Hop QA,"* arXiv:2603.14045v2, 18 Mar 2026): Evaluating KET-RAG (a leading Graph RAG) on HotpotQA/MuSiQue/2Wiki, **77–91% of questions have the gold answer in retrieved context but accuracy is only 35–78%, with 73–84% of errors being reasoning failures.** The retrieval is mostly fine; the LLM downstream often fails. This means: improving retrieval beyond a certain point yields diminishing returns; **invest equally in answer-stage prompting**.
- **For your thesis:** Build a question-typed eval (factual / definitional / multi-hop / conditional-rule / cross-doc) and report per-type accuracy. Your 14-question pilot is the start; expand to 50–100. Report retrieval-recall@K *and* answer accuracy separately to isolate the failure stage.

---

## 10. Production Considerations

- **Observability:** Log every retrieval as `(query, Lucene_query, seed_entities, returned_entities_with_scores, returned_chunks_with_doc_ids, doc_mass_distribution)`. For the thesis, this is the dataset you need to diagnose F1/F2/F4 reproducibly.
- **Caching:** Cache Leiden community assignments, entity IDF scores, and PPR results per query.
- **Multi-tenancy / ACL:** Not relevant for thesis scope. For enterprise, Neo4j supports per-node labels for ACL filtering at query time.
- **Failure modes:** When BM25 returns zero hits, fall back to Lucene fuzzy (`name~`) and report abstention reason rather than fabricating.

---

## 11. Recent Advances (2024–2026) Worth Tracking

- **HippoRAG 2** (Feb 2025) — current SOTA for vectorless-leaning multi-hop.
- **DRIFT Search** (MSR Oct 2024) — community-primed local search.
- **Dynamic Community Selection** (MSR 2024) — cost-reducing global search optimization.
- **Graphiti / Zep** (arXiv:2501.13956, Jan 2025) — temporal KG on Neo4j; bi-temporal model (`t_valid`, `t_invalid`) for agent memory. Not directly relevant to static policy corpora but worth knowing.
- **StepChain GraphRAG** (arXiv:2510.02827) — BFS reasoning over query-time graph.
- **GraphCompliance** (arXiv:2510.26309, WWW '26) — most relevant to policy domain; but F3 still unsolved.
- **EcphoryRAG** (arXiv:2510.08958) — improves over HippoRAG on EM/F1 averages.

---

# ARCHITECTURE SPEC — 10 PILLARS (paste into Claude Code)

> Spec for upgrading Graph RAG on the 12-document U-M policy corpus (Neo4j `thesis-mdv2`, lexical-graph schema). Each pillar annotates which of F1–F5 it addresses. Paradigm note: **all pillars except 7 are vectorless**. Pillar 7 is optional and is the documented hybrid compromise — flag in thesis if used.

### Pillar 1 — Replace substring matching with Lucene full-text BM25 on entities  `[fixes F1, partially F2]`
- Create `CREATE FULLTEXT INDEX entity_name_ft FOR (e:Entity) ON EACH [e.name]`.
- Create `CREATE FULLTEXT INDEX chunk_text_ft FOR (c:Chunk) ON EACH [c.text]`.
- Replace `WHERE e.name CONTAINS keyword` with `CALL db.index.fulltext.queryNodes("entity_name_ft", $luceneQuery)`.
- Build `$luceneQuery` per question: extract capitalized phrases as quoted exact terms (e.g., `"ICOI Committee"`), join content words with `AND`, append `~0.7` for long entity names to allow fuzzy match.
- Drop a per-query stopword list (`policy`, `university`, `institutional` standalone, `committee` standalone) — require these only as part of multi-term `AND` queries.
- Acceptance test: F1 questions in the 14-question pilot (ICOI, institutional data) now return the correct entity in top-5.

### Pillar 2 — IDF-aware entity scoring and score-mass per-doc cap  `[fixes F2, F5]`
- Precompute and store on each entity: `Entity.doc_idf = log(N_docs / N_docs_mentioning_entity)`.
- At query time, blend BM25 score with `doc_idf`: `final_score = bm25_score * (1 + alpha * doc_idf)`, with `alpha ≈ 0.5`.
- Replace count-based 60% per-doc cap with **score-mass cap**: no single document may contribute more than 40% of the sum of top-K scores. Implement in Cypher with window-style aggregation.
- For "scoped to one doc family" queries, run a 1-call LLM doc-family classifier (output: `{SPG, FacultyHandbook, TitleIX, ResearchCompliance, IT, Other, Unscoped}`) and pre-filter candidates when classification confidence > threshold.
- Acceptance test: For F2 questions, no more than 2 of top-5 chunks come from Faculty Handbook unless the question explicitly references Faculty Handbook content.

### Pillar 3 — Leiden communities within the dominant document  `[fixes F2, F5]`
- Run `gds.leiden.write` on the entity subgraph restricted to Faculty-Handbook-mentioned entities; write `Entity.fh_community_id`.
- Run a second Leiden pass on the corpus-wide entity graph; write `Entity.corpus_community_id`.
- Generate one-sentence LLM summaries per community (cached); store on a `:Community` node connected to its members.
- At query time, after BM25 retrieves seed entities, re-rank candidates so that entities in the *same community* as the top-scored seed get a community-coherence boost.
- Acceptance test: "tenure committee" and "ICOI committee" land in different communities.

### Pillar 4 — Personalized PageRank for cross-doc bridge entities  `[fixes F4, supplements F1]`
- Build a named GDS projection: `gds.graph.project('entityGraph', 'Entity', {RELATES_TO: {orientation: 'UNDIRECTED'}})`.
- At query time, after BM25 yields seed entities, call `gds.pageRank.stream` with those seeds as `sourceNodes`, damping 0.85.
- Combine PPR score with BM25 score via reciprocal rank fusion (RRF, k=60).
- For multi-doc questions ("difference between institutional vs individual COI"), boost entities whose PPR mass is spread across ≥2 documents (compute a `doc_entropy` metric on `MENTIONED_IN` distribution).
- Acceptance test: Cross-doc question "difference between institutional vs individual COI" returns top entities mentioned in both SPG 601.12 and the COI-individual policy doc.

### Pillar 5 — Always co-retrieve chunk text alongside entities  `[handles F3, supplements all]`
- Every retrieval Cypher must `RETURN` not only entities and their neighborhoods but also the `Chunk.text` of every `MENTIONED_IN` chunk for top-K entities.
- Tag chunks with `Chunk.has_modal` (boolean) and `Chunk.has_deadline` (boolean) from a one-time regex+LLM pass over the corpus, detecting "must", "shall", "within N hours/days/business days".
- For questions classified as "rule" / "deadline" / "how long" / "how many hours", boost chunks with `has_modal=true` or `has_deadline=true` to the top of the context, *regardless of entity score*.
- Acceptance test: 24-hour lost-device question retrieves the SPG chunk containing "within 24 hours" verbatim; answer LLM produces "24 hours" with citation.

### Pillar 6 — Schema-guided extraction with deadline/rule annotations  `[partially F3]`
- Keep the existing `--doc-context` domain prompt.
- Extend the extractor to also produce per-chunk metadata: `{has_rule: bool, has_deadline: bool, modal_verbs: [...], time_expressions: [...]}` — write as Chunk properties, not as graph structure.
- **Do not** attempt to lift conditional rules into `(:Rule)-[:HAS_CONDITION]->(:Condition)` triples — research consensus (Niklaus 2018; GraphCompliance 2026) is that this is unreliable. Treat rule annotation as a *chunk-routing signal*, not as a queryable structure.
- Maintain a small hand-curated `aliases.yaml` mapping acronyms to canonical names (ORSP, VPRI, ICOI, IRB, SPG); apply during extraction.

### Pillar 7 — (Optional, breaks vectorless purity) Hybrid retriever as comparison branch  `[fixes F1, F2 cleanly]`
- Install `neo4j-graphrag-python`; use `HybridRetriever` (vector index on `Chunk.embedding` + fulltext index on `Chunk.text`, RRF-fused).
- Or use `HybridCypherRetriever` with a `retrieval_query` that expands from chunks to entities to neighborhoods.
- **Thesis labeling:** Frame this branch as "Graph RAG (hybrid)" — distinct from "Graph RAG (vectorless)". Report numbers for both. The hybrid branch is expected to dominate on F1/F2; the vectorless branch is the paradigm-pure result.
- Embedding model: `text-embedding-3-small` is sufficient; cost ~$0.02 per corpus rebuild at 877 chunks.

### Pillar 8 — Entity resolution: exact-then-fuzzy, vectorless  `[supports F4]`
- Run `SinglePropertyExactMatchResolver` (vectorless) after extraction.
- Run `FuzzyMatchResolver` (RapidFuzz, `similarity_threshold=0.85`) as a second pass.
- Do **not** run `SpaCySemanticMatchResolver` in the paradigm-pure branch (it uses spaCy static embeddings, default `en_core_web_lg`, threshold 0.8). Note in thesis that this is available but rejected for vectorless framing.
- Manually curate `aliases.yaml`; 12 docs is small enough for the half-hour of curation that catches ORSP/VPRI/ICOI variants.

### Pillar 9 — Observability and answer-stage validation  `[hallucination + diagnostics]`
- Log every query as `{question, lucene_query, doc_family_classification, seed_entities_with_scores, ppr_scores, returned_chunks_with_doc_ids, doc_mass_distribution, answer, citations}`.
- After answer generation, run a verification pass: extract every entity name and every numeric claim from the answer, check that each appears either in a retrieved entity or in retrieved chunk text. Flag and suppress unverified claims; report a `citation_density` metric.
- For thesis: report per-question-type metrics (`factual`, `definitional`, `multi-hop`, `conditional-rule`, `cross-doc`) with retrieval recall@K and answer accuracy separately, so retrieval failures are distinguishable from reasoning failures (per Zarrinkia et al. 2026, ~80% of errors at small scale are reasoning, not retrieval).

### Pillar 10 — Evaluation harness and paradigm-comparison protocol  `[thesis]`
- Build a 50–100 question gold set spanning the five question types; for each, record `gold_doc`, `gold_chunk_ids`, `gold_entities`, `expected_answer`, `question_type`.
- Run three retrieval branches per question: (a) Vector RAG, (b) Graph RAG vectorless (Pillars 1–6, 8, 9), (c) Graph RAG hybrid (Pillar 7) — and PageIndex if your paradigm-comparison includes it.
- Report Recall@K, MRR, answer accuracy (LLM-judge + human spot-check), citation density, and abstention rate per branch per question type.
- Document each F1–F5 failure with a reproducible 14-question regression subset; assert each pillar fix moves its target failure into the "solved" column or explicitly flag the residual.
- Final thesis claim should be empirically grounded: *"Vectorless Graph RAG with BM25 + PPR + score-mass diversification closes X% of the substring-matching gap to hybrid retrieval on the 12-doc U-M policy corpus, and is competitive with Vector RAG on cross-doc reasoning while losing on semantic paraphrase questions."* Pre-register the metric thresholds for "competitive."

---

## Caveats

- **F3 is genuinely unsolved** in production-grade form as of late 2026. GraphCompliance (Chung et al., 2026) is the closest research result and is GDPR-only; even it does not separately benchmark conditional-clause extraction fidelity. The honest recommendation is to stop fighting this in the graph and rely on chunk-text co-retrieval.
- **"Vectorless" is a soft constraint, not absolute.** Pillar 1 (Lucene BM25) is lexical, not semantic — it preserves vectorless framing. Pillar 7 (Hybrid Retriever) breaks it and should be a separately labeled thesis branch.
- **The 12-doc scale is genuinely awkward.** Most published GraphRAG results assume ≥100 docs; the dominant-document drowning failure (F2/F5) is a small-corpus artifact that goes away at 100+ docs because IDF-style downweighting has more documents to work against. Document this as a scale-specific finding in the thesis — it's interesting in itself.
- **All accuracy numbers quoted are from single-domain studies** (HotpotQA/MuSiQue/2Wiki/GDPR/finance/clinical). They do not transfer cleanly to a 12-doc university policy corpus; treat them as directional, not predictive.
- **Microsoft GraphRAG, LightRAG, and HippoRAG 2 all use embeddings somewhere on the retrieval critical path** in their reference implementations. The "fully vectorless" Graph RAG branch you're building is genuinely a thesis contribution — there is no published production system that is BM25 + PPR + Cypher only.