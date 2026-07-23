---
name: 2026-07-23-two-ingestion-and-pageindex-bugs
description: "Two real code bugs found and fixed 2026-07-23. (1) CHUNKER md-drop: Chunker read only LlamaParse item.value, silently dropping items whose text is in `md` (12-16% of items across corpora — 79+184 bulleted-list items where policy obligations live). Fixed with item_text()/strip_markdown() md-fallback that keeps list/table/text and drops header/footer/image noise. Affects Normal + Graph indexes for BOTH corpora (PageIndex reads PDF directly, unaffected). (2) PAGEINDEX docs_root default: PageIndexPipeline() defaulted docs_root=data/documents, a directory renamed to data/document1, so any bare instantiation crashed with 'No cached trees found'. One-line fix to data/document1."
metadata:
  type: finding
---

# Finding: Two code bugs fixed 2026-07-23 (chunker md-drop + PageIndex docs_root)

**Date**: 2026-07-23. Both surfaced while diagnosing corpus-2's low scores / re-running corpus-1 on gpt-5.1.

---

## Bug 1 — Chunker silently dropped `md`-only items (list/table content)

- **Where**: [`src/ingestion/chunker.py`](../../src/ingestion/chunker.py), the two text paths (`_section_chunk` line ~187, `_page_to_text` line ~400) read **`item.value`** only.
- **Cause**: LlamaParse leaves `value` **empty** for certain item types and stores the content in the **`md`** field. Those items were never chunked → never indexed.
- **Scale**: corpus 1 = 484/2962 items (16%, **151,001 chars**, 184 lists + 15 tables); corpus 2 = 227/1821 items (12%, 54,638 chars, 79 lists + 6 tables). **Bulleted lists are where policy obligations live**, so the loss was preferentially high-value.
- **Blast radius**: Normal RAG (Qdrant chunks) + Graph RAG (borrows the same chunks) for **both corpora**. **PageIndex is unaffected** — it reads the PDF directly via PyPDF2 and never touches the LlamaParse JSON. This made the 3-mode comparison asymmetric.
- **Fix**: new `item_text(item)` helper — returns `value`, else `strip_markdown(md)` for content types (`list/table/text/heading/title`), else `""` for page furniture (`header/footer/image/link`; excluding image also removes LlamaParse caption noise). `strip_markdown()` flattens bullets/pipes/emphasis/HTML to clean prose. All three chunker paths use it.
- **Verification**: corpus-2 evidence coverage 76%→97%, chunks 376→417, 18/19 previously-lost anchors recovered.
- **Reproducibility note**: the published indexes (`nestle_corpus2`, `thesis-mdv2`, `faculty_handbook`) were built with the buggy chunker and are **left as-is** for reproducibility of existing numbers. The fix was applied to **new** stores only (`nestle_corpus2_fixed`, `corpus2fixed`). Full impact analysis: [[2026-07-23_corpus2-ingestion-bug-and-retrieval-fix]].

## Bug 2 — PageIndexPipeline default `docs_root` pointed at a renamed directory

- **Where**: [`src/pageindex_rag/pipeline.py`](../../src/pageindex_rag/pipeline.py) `__init__`, line 89.
- **Cause**: default `docs_root = "data/documents"`. That directory was renamed to `data/document1` during the 2026-07-06 corpus-2 isolation work (which made `docs_root` a parameter but left the *default* stale — the code comment already said "Defaults to corpus 1's locations", confirming intent).
- **Symptom**: `PageIndexPipeline()` with no explicit `docs_root` finds no PDFs → loads 0 trees → constructor raises `RuntimeError: No cached trees found`. Any bare instantiation was broken (callers that passed explicit paths — the API, the ablation runner, `_run_corpus2_eval` — were fine).
- **Fix**: default → `data/document1`. Verified all 12 corpus-1 trees load (Faculty Handbook 185 nodes).

---

## Related
- [[2026-07-23_corpus2-ingestion-bug-and-retrieval-fix]] — full analysis + the fair post-fix table
- [[2026-07-23_corpus1-gpt51-model-controlled-eval]] — where bug 2 surfaced
- [[2026-06-03_codebase-cleanup-quality-review]] — earlier report-only bug list (this chunker bug was NOT among them; it needed the coverage diagnostic to surface)
