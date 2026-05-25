# Decision: Bump Token Caps for Extraction Quality

**Tags**: #decision #multi-doc

## Status

✅ Accepted; in production. Direct user instruction during diagnostic re-run.

## Date

2026-05-11

## Context

During the first re-ingestion of Doc 1 with the new [[2026-05-11_doc-aware-extraction-prompt|Level-2 prompt]], approximately **half the pages returned 0 entities** with the error message:

```
[WARN] Page N: JSON parse error — Expecting ',' delimiter: line 1 column ~9XXX
```

The column number gave away the cause: GPT-5.4's response was being **truncated by the `max_completion_tokens=2000` limit** mid-string. The JSON output got cut off, then `json.loads` failed, and the page contributed 0 entities and 0 relationships.

This may have been silently happening with the OLD prompt too — the loosened taxonomy produces slightly longer responses, pushing more pages over the limit. Either way, it was now visibly broken.

Original code in [`src/graph_rag/entity_extractor.py`](../../src/graph_rag/entity_extractor.py):

```python
response = client.chat.completions.create(
    model=DEPLOYMENT,
    messages=[...],
    temperature=0,
    max_completion_tokens=2000,   # ← truncating mid-JSON
)
```

Also, the page text was truncated at `text[:3500]` chars before being sent to GPT — meaning dense pages had their content cut off before extraction even started.

## Decision

Two coordinated changes for extraction quality:

### 1. Bump `max_completion_tokens`: 2000 → 8000

Gives the model 4× output headroom. With the loosened taxonomy + dense pages, JSON output can run to 5000–7000 tokens; 8000 is conservative for any reasonable extraction.

### 2. Bump page text input cap: 3500 → 12000 chars

Allows dense pages to be **fully read** by the extractor rather than silently truncated. Most pages are well under 3500 chars; only dense policy pages were being cut.

## User instruction

The user's explicit guidance after seeing the JSON parse errors:

> "u can burn gpt calls doesn't matter focus on quality"

Translation: prioritize extraction completeness over per-call cost. This decision honors that.

## Alternatives Considered

| Alternative | Rejected because |
|---|---|
| **Smaller bump (e.g., 2000 → 4000)** | Conservative but still risks truncation on dense pages — initial proposal but rejected per user guidance |
| **No max_completion_tokens (unlimited)** | Possible but unpredictable cost; 8000 is enough headroom |
| **Chunk pages into sub-pages for extraction** | More LLM calls, more complexity; doesn't solve the per-call quality issue |
| **Switch to a model with larger output limit** | Already on GPT-5.4; not the bottleneck |

## Consequences

### Positive
- **Zero JSON parse errors** in re-ingestion (was ~50% page failure rate)
- **3× richer extraction**: Doc 1 went from 1,933 entities (old prompt + old caps) → 4,174 entities (new prompt + new caps) on the same source pages
- All dense pages fully extracted
- Combined with [[2026-05-11_doc-aware-extraction-prompt|Level-2 prompt]], produced the multi-doc-ready graph state

### Negative
- ~2× per-page token cost in the worst case (most pages don't use the full 8000 cap, only dense ones)
- Total ingestion cost increase: estimated ~+$1–2 per doc — negligible at thesis scale

## Cost analysis

For Doc 1 (145 pages):
- Old: ~145 × ~2000 tokens × $0.005/1k = ~$1.45
- New: ~145 × ~3500 tokens average × $0.005/1k = ~$2.50

Net additional cost across all 3 docs: roughly $3–4. Trivial.

## Related decisions

- [[2026-05-11_doc-aware-extraction-prompt]] — the prompt change that revealed the truncation
- [[2026-05-11_thesis-multidoc-database]] — clean re-ingest into new DB

## Related concepts

- [[Entity-Extractor]]
