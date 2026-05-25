---
name: graph-rag-pillar-1-lucene-bm25
description: Pillar 1 — Neo4j Lucene full-text indexes with BM25 scoring on Entity.name and Chunk.text, replacing substring CONTAINS retrieval; closes F1 + F2 keyword brittleness
metadata:
  type: concept
---

# Graph RAG Pillar 1 — Lucene BM25

**Tags**: #engineering-fix #multi-doc #vectorless #graph-rag-pillar

## Definition

**Pillar 1** of the Round-3 Graph-RAG architecture rework: replace the substring-`CONTAINS` Cypher retrieval with Neo4j's native **Lucene full-text indexes** on `Entity.name` and `Chunk.text`, scored by **Apache Lucene's BM25** formula. Closes [[Graph-RAG-Keyword-Brittleness|F1 + F2]] (substring false-positives and one-dominant-doc storage-order saturation) without introducing any embeddings — fully **vectorless**.

Implemented 2026-05-25, ~2 hours start to finish. Centrepiece write-up: [[2026-05-25_pillar-1-bm25-implemented-verified]].

## Mechanism

Apache Lucene's BM25 formula weights term-document matches by IDF (inverse document frequency). When a term appears in **more than 50 % of indexed values**, its IDF turns *negative* — it is treated as low-information and downweighted in scoring. This is the exact failure-condition for keyword brittleness: the dominant Faculty Handbook's entities saturated common substrings like `"committee"`, `"institutional"`, `"policy"`, so the desired smaller-doc entities never appeared in storage-order top-K. With BM25, those saturated terms automatically downweight, letting per-doc-specific entities rank competitively.

Two fulltext indexes added to [`src/graph_rag/graph_store.py`](../../src/graph_rag/graph_store.py) `_setup_schema`:

```cypher
CREATE FULLTEXT INDEX entity_name_ft FOR (e:Entity) ON EACH [e.name]
CREATE FULLTEXT INDEX chunk_text_ft  FOR (c:Chunk)  ON EACH [c.text]
```

`search_by_keywords` refactored to a single `CALL db.index.fulltext.queryNodes("entity_name_ft", $luceneQuery) YIELD node, score ORDER BY score DESC LIMIT $k`. The Lucene query is just `" ".join(keywords)` — Lucene's default operator is OR, so entities matching *more* rare keywords rank higher via accumulated IDF mass.

Return shape preserved — [`graph_retriever.py`](../../src/graph_rag/graph_retriever.py) needed no changes to consume the new method.

## Empirical effect

Same diagnostic Cypher run on 2026-05-20 (pre-fix, substring) vs 2026-05-25 (post-fix, BM25):

| Keyword | Pre — top-25 (substring CONTAINS) | Post — top-10 (Lucene BM25) |
|---|---|---|
| `"committee"` | **100 % Faculty Handbook**, zero hits from Doc 6 (`ICOI Committee` unreachable) | 2 of top 10 from smaller docs; `committee` (Doc 7) at #1, `ICOI Committee` (Doc 6) reachable |
| `"institutional"` | **100 % Faculty Handbook**, zero hits from Doc 9 (`institutional data`) | `institutional data` (Doc 9) at #5/#6/#7; `Office for Institutional Equity` (FH) **no longer in top-10** |

For pilot questions: Q-3.2 → `ICOI Committee` BM25 = 5.96 (top-2). Q-5.2 → `INSTITUTIONAL DATA` BM25 = 5.32 (top-1).

## Companion: Pillar 1.5 — acronym-aware keyword extraction

After Pillar 1 verified, a sub-case of F1 surfaced: pilot wordings like `"ICOIs"` (plural) tokenize differently from indexed entities like `"ICOI Committee"` (Lucene `StandardAnalyzer` produces `["icoi", "committee"]` — no trailing `s`). Added to `_extract_keywords` in [`graph_retriever.py`](../../src/graph_rag/graph_retriever.py):

- Detect uppercase 2–6-char tokens *case-sensitively* in the original-case query
- Strip trailing plural-`s`
- Prepend to keyword list ahead of regular content words (acronyms are high-IDF; deserve search priority)

Empirical effect: pilot abstentions **9/14 → 5/14** (Q-2.1, Q-2.2, Q-4.1, Q-5.1 flipped from `abstain YES → no`).

## Why this matters for the thesis

1. **Reclassifies [[Graph-RAG-Keyword-Brittleness|F1+F2]] from "paradigm-level" to "fixable implementation bug"** — tightens the thesis paradigm-comparison story considerably.
2. **The fix is mechanism-grounded** (Lucene BM25 IDF), not heuristic — citable and reproducible.
3. **Stays vectorless** — preserves the three-paradigm comparison integrity ([[Vector-RAG-Paradigm]] vs [[Graph-RAG-Paradigm]] vs [[PageIndex-Paradigm]]) without polluting Graph RAG with embeddings.
4. **Generalises** — the one-dominant-doc condition is common in real enterprise corpora; naming + measuring the fix is a contribution in itself.

## Code

- [`src/graph_rag/graph_store.py`](../../src/graph_rag/graph_store.py) — `_setup_schema` (index creation), `search_by_keywords` (BM25 retrieval), `search_chunks_by_keywords` (BM25 on chunks for Pillar 5)
- [`src/graph_rag/graph_retriever.py`](../../src/graph_rag/graph_retriever.py) — `_extract_keywords` (with Pillar 1.5 acronym detection)

## Related concepts

- [[Graph-RAG-Keyword-Brittleness]] — the failure mode this closes (F1 + F2)
- [[Graph-RAG-Paradigm]] — the paradigm this lives within
- [[Graph-RAG-Pillar-4-PPR]] — companion pillar; PPR is seeded on Pillar-1 BM25 top-K
- [[Graph-RAG-Pillar-5-Chunk-Direct]] — uses the same Lucene `chunk_text_ft` index for chunk retrieval
- [[Body-Text-Rule-Limitation]] — what Pillar 1 does **not** close (F3 paradigm-level limit; Pillar 5 closes the tagged sub-class)
- [[Lexical-Graph-Schema]] — the schema layer Pillar 1 builds on

## See also

- Centrepiece finding: [[2026-05-25_pillar-1-bm25-implemented-verified]]
- Earlier diagnosis: [[2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed]]
- Round-3 research that prescribed this fix: [[Graph-RAG-Round-3-Research-2026-05-20]]
- Diagnostic scripts: [`_verify_pillar1.py`](../../_verify_pillar1.py), [`_diagnose_graphrag.py`](../../_diagnose_graphrag.py)
