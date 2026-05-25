# Hierarchical Chunking

**Tags**: #provenance

## Definition

**Hierarchical chunking** is our chunking strategy for [[Vector-RAG-Paradigm]] that respects document structure: it accumulates text within a section heading, then either emits the section as a single chunk (if small enough) or splits it into fixed-size sub-chunks (if large), while preserving the section heading as metadata on every sub-chunk.

This is one of four chunking strategies implemented in [`src/ingestion/chunker.py`](../../src/ingestion/chunker.py). Hierarchical is the default and the one used for all production ingestions.

## The four strategies

| Strategy | Approach | Use case |
|---|---|---|
| **FIXED** | Sliding window with character-count + overlap | Baseline for ablation |
| **SECTION** | One chunk per heading-bounded section (any length) | Preserves semantic units |
| **HIERARCHICAL** | Section-aware, but splits large sections into fixed-size sub-chunks | **Default — production** |
| **SEMANTIC** | Sentence-level with cosine-distance breakpoints between consecutive sentences | Embedding-based natural boundaries |

All four produce `Chunk` objects with identical schema — only the segmentation logic differs.

## Why hierarchical specifically

Trade-off rationale:
- **Pure FIXED chunking** ignores structure, so a chunk can span "end of one section / start of next section" — bad for provenance and search relevance
- **Pure SECTION chunking** produces variable-size chunks; large sections (e.g., 5,000-char policies) overload embedding context and dilute retrieval signal
- **HIERARCHICAL** gets both — respects section boundaries when chunks are reasonably sized, but splits when they'd be too large
- **SEMANTIC** is interesting but adds embedding cost during chunking (extra API calls) and the cosine-distance heuristic can produce unintuitive splits

For our test corpus (university policy documents), HIERARCHICAL has been the right choice — sections are usually short enough to be single chunks, and only very long sections trigger sub-splitting.

## How it works (code path)

In [`src/ingestion/chunker.py`](../../src/ingestion/chunker.py) `_hierarchical_chunk()`:

```python
def _hierarchical_chunk(self, pages):
    # Step 1 — emit one chunk per heading-bounded section (SECTION strategy)
    section_chunks = self._section_chunk(pages)
    
    # Step 2 — for each section chunk:
    final_chunks = []
    for sc in section_chunks:
        if len(sc.text) <= self.chunk_size:  # default 1000 chars
            # Small section → emit as single chunk
            final_chunks.append(sc.model_copy(update={"strategy": HIERARCHICAL}))
        else:
            # Large section → split into fixed sub-chunks with overlap
            # preserving section + page metadata on every sub-chunk
            text = sc.text
            start = 0
            while start < len(text):
                end = min(start + self.chunk_size, len(text))
                final_chunks.append(Chunk(
                    doc_name=sc.doc_name,
                    page_number=sc.page_number,
                    section=sc.section,
                    section_level=sc.section_level,
                    text=text[start:end],
                    char_start=start,
                    char_end=end,
                    chunk_index=chunk_index,
                    strategy=HIERARCHICAL,
                ))
                start = end - self.chunk_overlap  # 200-char overlap
    return final_chunks
```

Key properties:
- Section metadata (`section`, `section_level`) is preserved on every sub-chunk — provenance never lost
- Page number is preserved (the section's first page in our implementation)
- Default chunk size: 1000 chars; overlap: 200 chars

## Observed chunk counts per doc

| Doc | Pages | Hierarchical chunks |
|---|---|---|
| Doc 1 — Faculty Handbook | 145 | 585 |
| Doc 2 — Export Control Policy | 25 | 70 |
| Doc 3 — Procurement Policy | 13 | 47 |

Roughly ~4 chunks per page on average. Faculty Handbook is slightly denser per page; the shorter policy docs produce fewer chunks per page (less raw text).

## Why it matters for the thesis

Chunking strategy directly affects:
- **Provenance quality**: hierarchical preserves section context on every chunk, so when a chunk is cited, we can report "page 109, section 'Sabbatical Leaves', characters 0–893"
- **Retrieval quality** ([[Vector-RAG-Paradigm]]): chunks aligned with semantic units (sections) produce more relevant retrieval than arbitrary fixed-window splits
- **The ablation study** (planned): all four strategies will be ablated to show their impact on retrieval and faithfulness metrics

## Future work

The four strategies are implemented but not yet ablated. The full thesis ablation will run:
- Normal RAG with FIXED chunking (baseline)
- Normal RAG with SECTION chunking
- Normal RAG with HIERARCHICAL chunking (current production)
- Normal RAG with SEMANTIC chunking

This is one of the 12 ablation experiments planned.

## Citations

- No direct citation for hierarchical chunking — it's a synthesis of common chunking patterns
- Related work on chunking-aware retrieval: LlamaIndex documentation on node parsing strategies

## Related concepts

- [[LlamaParse-As-Provenance-Source]] — provides the heading structure hierarchical chunking depends on
- [[Vector-RAG-Paradigm]] — the paradigm this serves
- [[Chunk-Enrichment]] — Graph RAG uses these chunks at query time

## See also

- Implementation: [[Chunker-Strategies]]
