# Chunk Enrichment

**Tags**: #provenance #multi-doc

## Definition

**Chunk enrichment** is our [[Graph-RAG-Paradigm]] technique for augmenting retrieved entities with their full source-paragraph text from the Qdrant chunk store. The entity's own `text_span` is typically a short verbatim quote (one sentence or less); the LLM needs more context to answer well. Chunk enrichment fetches the full chunk(s) from the page where the entity was extracted and substitutes that as the source text.

## Why it exists

GPT-5.4's entity extraction prompt asks for `text_span: "exact phrase copied from the text"` — a short verbatim quote anchoring the entity to its location. For example:

```
{
  "name": "Sabbatical Leave",
  "type": "Benefit",
  "text_span": "Sabbatical leaves are typically granted for one academic year"
}
```

This is fine for citation provenance but **too short for the answer LLM to reason from**. The actual answer to "What is the sabbatical policy?" lives in the paragraph(s) around this sentence, which include eligibility, approval process, conditions, etc.

Chunk enrichment replaces the short `text_span` with the full chunk text from the same page.

## How it works

Implementation in [`src/graph_rag/graph_retriever.py`](../../src/graph_rag/graph_retriever.py) — `_enrich_with_chunks()` method.

End of retrieval (before passing to answer LLM):

```python
def _enrich_with_chunks(self, sources):
    self._page_chunk_cache.clear()
    
    for source in sources:
        # cache key uses (page, doc_name) per multi-doc fix
        cache_key = (source.page_number, source.doc_name)
        if cache_key not in self._page_chunk_cache:
            chunks = self.vector_store.get_chunks_by_page(
                source.page_number,
                limit=8,
                doc_name=source.doc_name
            )
            self._page_chunk_cache[cache_key] = chunks
        
        chunks = self._page_chunk_cache[cache_key]
        
        # Prefer chunks whose section matches; fall back to all chunks
        matching = [c for c in chunks if source.section and 
                    source.section.lower() in (c.get("section") or "").lower()]
        candidates = matching if matching else chunks
        
        # Concatenate all candidate chunks into the LLM context
        full_text = "\n\n".join(c.get("text", "").strip() 
                                for c in candidates if c.get("text", "").strip())
        if full_text:
            source.text_span = full_text  # MUTATES the source
```

Key details:
- **Cache key is `(page, doc_name)`** — critical for multi-doc correctness (added in the [[2026-05-11_doc-aware-extraction-prompt]] / multi-doc upgrade work)
- **Section-matching preference**: prefers chunks whose section text matches the entity's recorded section
- **Concatenates** all candidates — gives LLM full page content
- **Limit 8 chunks per page** — caps context size for large pages

## A critical limitation discovered: provenance-driven not query-driven

In the [[2026-05-13_2-3-vote-query-failure-trace]], chunk enrichment failed to retrieve the right Doc 3 chunks. Why?

The fetch happens for `(entity.page_number, entity.doc_name)` — the entity's *recorded* provenance, not the query's intent. Combined with [[Provenance-Collapse]] (where shared entities have first-doc provenance only), this means:

1. Query mentions "Board of Regents"
2. Graph search finds Board-of-Regents entities — all with Faculty Handbook provenance (Doc 3's mention was collapsed)
3. Chunk enrichment fetches FH page chunks for those entities — Doc 3 page 3 (where the actual answer is) is never queried

**The fix** — post [[2026-05-13_lexical-graph-rework-option-b]] — is for chunks to be reachable as **first-class nodes** in the graph (`:Chunk` nodes connected via `:MENTIONED_IN` edges). Then chunk retrieval can traverse from entity to all its mentions, not just the recorded one.

## Before/after the upgrade

| Aspect | Pre-upgrade | Post-upgrade (Option B) |
|---|---|---|
| Chunks fetched per entity | Only chunks from the entity's recorded `(page, doc_name)` | All chunks where the entity is `:MENTIONED_IN` |
| Multi-doc visibility | Doc 1 mentions only (after [[Provenance-Collapse]]) | All docs' mentions surfaced |
| Cache key | `(page, doc_name)` | Could be just `chunk_id` (since chunks are graph nodes) |

## Why it matters for the thesis

Chunk enrichment is the bridge between [[Graph-RAG-Paradigm]]'s structured retrieval and [[Vector-RAG-Paradigm]]'s text-rich context. It's also implicitly a small **hybrid pattern** — Graph for entity routing, Vector store for chunk text.

The body-text rule limitation ([[Body-Text-Rule-Limitation]]) is partially mitigated by chunk enrichment: even though the graph doesn't lift conditional rules into triples, when an entity from the rule's vicinity is retrieved, the surrounding chunk text reaches the answer LLM. So as long as graph traversal can reach an entity in the right vicinity, the rule text follows.

This is exactly why [[Provenance-Collapse]] is so damaging — it prevents graph traversal from reaching the right vicinity in non-first-ingested docs.

## Related concepts

- [[Graph-RAG-Paradigm]] — the paradigm this enriches
- [[Provenance-Collapse]] — limits chunk enrichment's reach
- [[Lexical-Graph-Schema]] — proposed fix that makes chunks first-class nodes
- [[Vector-Store-Qdrant]] — where the chunks live

## See also

- Implementation: [[Graph-Retriever]] (specifically `_enrich_with_chunks`)
- Finding: [[2026-05-13_2-3-vote-query-failure-trace]] — concrete failure trace
- Decision: [[2026-05-13_lexical-graph-rework-option-b]] — fixes the limitation
