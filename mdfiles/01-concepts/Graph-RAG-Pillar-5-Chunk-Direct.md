---
name: graph-rag-pillar-5-chunk-direct
description: Pillar 5 — regex-tag chunks (has_deadline, has_modal) and route question-class-aware queries through a chunk-direct BM25 retrieval channel; closes the F3-tagged subset of the body-text-rule limitation
metadata:
  type: concept
---

# Graph RAG Pillar 5 — Chunk-Direct Retrieval (F3-tagged fix)

**Tags**: #engineering-fix #multi-doc #vectorless #graph-rag-pillar #body-text-rules

## Definition

**Pillar 5** of the Round-3 Graph-RAG architecture rework, implemented as two paired pieces (5.2 + 5.3): regex-**tag** every `:Chunk` node with boolean properties indicating whether the chunk carries a modal or temporal obligation pattern, then **route** question-class-aware queries through a parallel BM25-on-chunk-text retrieval channel that runs *before* the entity-mediated path and filters for the matching tag. Closes the **F3-tagged** subset of [[Body-Text-Rule-Limitation|F3]] — the body-text-rule limitation that had been the only remaining paradigm-level Graph RAG failure mode after [[Graph-RAG-Pillar-1-Lucene-BM25|Pillar 1]] and [[Graph-RAG-Pillar-4-PPR|Pillar 4]]. Fully **vectorless** — uses Python regex for tagging and the same Lucene `chunk_text_ft` index Pillar 1 created.

Implemented 2026-05-25. Centrepiece write-up: [[2026-05-25_pillar-1-bm25-implemented-verified]] §"Pillar 5.2 + 5.3".

## Mechanism

The insight: entity extraction misses body-text rules because the rules live in unnamed prose ("must be reported within 24 hours"). Rather than try to *extract* those rules into the graph (which Niklaus 2018 / Horner 2025 / Chung 2026 confirm is hard at production quality), **mark the chunks that carry them** and let questions whose answer is structurally a rule retrieve those chunks directly.

### Pillar 5.2 — chunk tagging (one-time)

[`_tag_chunks_pillar52.py`](../../_tag_chunks_pillar52.py) runs once over every `:Chunk` in `thesis-mdv2`. Two boolean properties set via Python regex on chunk text:

| Property | Regex (essence) | Tagged count |
|---|---|---:|
| `has_deadline` | `\d+\s*(hours?\|days?\|...)`, `within \d+`, `immediately`, `promptly`, `no later than`, `prior to`, `by the end of`, `as soon as possible`, `without delay` | **63 / 877** |
| `has_modal` | `must`, `shall`, `required to`, `prohibited`, `may not`, `shall not`, `is responsible for` | **203 / 877** |
| both | (intersection) | 28 |

Re-runnable; idempotent — re-running overwrites with the same regex output.

### Pillar 5.3 — question-class boosting (runtime)

In [`graph_retriever.py`](../../src/graph_rag/graph_retriever.py):

1. **`_classify_question(query)`** — string-signal detection on the query:
    - `has_deadline` triggered by: `"within"`, `"how many hour"`, `"how many day"`, `"how long"`, `"how often"`, `"by when"`, `"when must"`, `"how soon"`, `"what timeframe"`
    - `has_modal` triggered by: `"must"`, `"shall"`, `"required"`, `"obligation"`, `"responsible for"`, `"prohibited"`, `"may not"`, `"allowed"`, `"permitted"`, `"who is responsible"`, `"who must"`
2. **In `retrieve()`** — when tags fire, call new `store.search_chunks_by_keywords(keywords, top_k=top_k*2, require_any_tag=tags)`. Returned chunks become synthetic `[chunk-direct: deadline+modal]` candidates and claim **early `seen_chunks` slots** *before* the entity-mediated path runs. Subsequent entity-mediated retrieval dedupes against these.
3. **`graph_store.search_chunks_by_keywords`** — uses the existing `chunk_text_ft` Lucene index (created back in Pillar 1's `_setup_schema`) with optional Cypher `WHERE c.has_deadline = true OR c.has_modal = true` filter applied between `db.index.fulltext.queryNodes` and the result hydration.

## Empirical effect — Q-1.1 (the canonical F3 case)

Q-1.1 — *"Within how many hours must a lost, stolen, or compromised personally owned device that accesses sensitive institutional data be reported under U-M's Security of Personally Owned Devices policy?"* — had been **the** demonstrable failure case for F3. Through Pillars 1, 1.5, 2, and 4, the answer was abstention.

With Pillar 5.3 wired:

```
Query: Within how many hours must a lost, stolen, or compromised personally owned
       device... be reported under U-M's Security of Personally Owned Devices policy?

Question tags:  ['has_deadline', 'has_modal']
Top source:     Access Control — SPG 601.33, page 1, §D Incident Reporting
                "Personally owned devices that access or maintain sensitive
                 institutional data and that are lost, stolen, ... or otherwise
                 compromised must be reported within 24 hours..."

LLM ANSWER:     "Under U-M's Security of Personally Owned Devices policy, a
                 personally owned device that... must be reported within 24 hours.
                 [Source 1]"
```

Cited with correct doc + page + section. The 24-hour rule is in chunk prose, not an extracted entity — Pillar 5 routed it through anyway.

## Why this is a *partial* F3 fix

Pillar 5 closes F3 only for questions whose answer text contains *generic structural patterns* the regex catches (modal verbs, temporal expressions). Questions where the obligation is implicit — no modal verb, no temporal expression, the rule expressed via topic-comment structure of declarative prose — still won't be tagged. The regex is a coarse classifier of paradigmatic chunk types, not a substitute for full rule-aware entity extraction.

The thesis now reports F3 in two grades:

| Sub-class | Status |
|---|---|
| **F3-tagged** — chunks with `has_deadline` or `has_modal` | ✅ **Fixed via Pillar 5** |
| **F3-untagged** — deeper body-text content without modal/temporal patterns | **Remains paradigm-level limit** per Niklaus 2018 / Horner 2025 / Chung 2026 |

See [[Body-Text-Rule-Limitation#2026-05-25 update — F3 splits into F3-tagged (fixed) vs F3-untagged (remains)|the F3 split discussion]] in the body-text-rule note.

## Why this matters for the thesis

The original F3 framing said *body-text rules are paradigm-level unsolved at production quality*. With Pillar 5, the thesis can report a stronger, more nuanced finding:

> *"Body-text-rule limitations split into two grades. **F3-tagged** rules can be addressed by a chunk-tag + question-class-aware retrieval channel without modifying entity extraction, demonstrated by closing the 24-hour incident-reporting test case in a vectorless Graph RAG pipeline. **F3-untagged** rules remain the genuine paradigm-level limitation confirmed in Niklaus 2018 / Horner 2025 / Chung 2026."*

That's a measurable engineering contribution **inside** a confirmed paradigm constraint — better thesis material than just naming the constraint.

## Code

- [`_tag_chunks_pillar52.py`](../../_tag_chunks_pillar52.py) — one-time chunk tagger (idempotent, re-runnable)
- [`src/graph_rag/graph_store.py`](../../src/graph_rag/graph_store.py) — `search_chunks_by_keywords` method
- [`src/graph_rag/graph_retriever.py`](../../src/graph_rag/graph_retriever.py) — `_classify_question`, chunk-direct branch in `retrieve()`
- Focused smoke test: [`_test_pillar5_q11.py`](../../_test_pillar5_q11.py)

## Related concepts

- [[Body-Text-Rule-Limitation]] — the paradigm-level limit Pillar 5 partially closes
- [[Graph-RAG-Pillar-1-Lucene-BM25]] — Pillar 5 reuses the `chunk_text_ft` index Pillar 1 created
- [[Graph-RAG-Pillar-4-PPR]] — Pillar 4 closes the *relational-but-keyword-missing* sub-case; Pillar 5 closes the *modal/temporal-prose* sub-case; complementary
- [[Graph-RAG-Paradigm]] — the paradigm this strengthens
- [[Lexical-Graph-Schema]] — the `:Chunk` node properties Pillar 5.2 sets live in this schema layer
- [[Niklaus-2018-OpenIE-Survey]] / [[Horner-2025-Legal-Formalization]] / [[Chung-2026-GraphCompliance]] — the citations confirming F3-untagged remains a paradigm limit

## See also

- Centrepiece finding: [[2026-05-25_pillar-1-bm25-implemented-verified]]
- Round-3 research: [[Graph-RAG-Round-3-Research-2026-05-20]]
- Earlier body-text-rule research: [[Body-Text-Rule-Extraction-Research-2026-05-13]]
