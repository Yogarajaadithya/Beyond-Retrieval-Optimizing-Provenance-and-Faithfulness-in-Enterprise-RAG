# Decision: Use LlamaParse as Single Source of Provenance

**Tags**: #decision #provenance

## Status

✅ Accepted, in production for all ingestion since project inception.

## Date

2026-04-14 (carried forward from initial project setup)

## Context

The thesis claims **exact provenance tracking** as Contribution #1: every claim traceable to document → page → section → character offset. This claim depends on the source-of-truth for page-level metadata being clean and reliable.

PDF text extraction is notoriously messy: multi-column reading order, hyphenation artifacts, footers mixed into body, tables dumped as line-by-line text. PyMuPDF (the standard Python PDF library) handles basic text extraction but loses structure (heading levels, section boundaries) — and our [[Hierarchical-Chunking]] strategy depends on heading structure.

## Decision

Use [LlamaParse](https://www.llamaindex.ai/llamaparse) as the **single source of truth for page-level provenance** in [[Vector-RAG-Paradigm]] and [[Graph-RAG-Paradigm]]. Documents are pre-processed offline by LlamaParse → JSON output → stored as `data/documents/Doc_N/<name>.json`. The JSON has explicit `page_number`, `type` (heading/text/list/table), `level` (heading depth), `value` (clean text), and `bbox` (bounding box with confidence).

[[PageIndex-Paradigm]] is the exception: it reads the PDF directly via PyMuPDF because it builds its own structural tree (TOC) — pre-structured input would interfere.

## Alternatives Considered

| Alternative | Rejected because |
|---|---|
| **PyMuPDF directly for everything** | Heading/structure detection unreliable → breaks [[Hierarchical-Chunking]] → breaks provenance Contribution #1 |
| **pdfplumber / pdfminer.six** | Better than PyMuPDF for tables but still no heading-level structure |
| **OCR (Tesseract / Azure Document Intelligence)** | Overkill for born-digital PDFs; expensive; same heading-detection problem |
| **Manual LaTeX-style markup** | Doesn't scale to enterprise corpora |

LlamaParse's accurate mode produces the cleanest structured output for born-digital PDFs at a reasonable cost ($0.003/page for accurate; ~$0.50–1 total for our 3-doc corpus).

## Consequences

### Positive
- Reliable page numbers preserved end-to-end
- Heading structure powers [[Hierarchical-Chunking]]
- Bounding boxes available for future text-span-highlighting features
- Char offsets calculated cleanly from the structured JSON

### Negative / Constraints
- Adding new docs requires manual LlamaParse run (~5 min per doc)
- Paid service (free tier covers our scale; would cost more at 100+ docs)
- Item-type naming has minor inconsistency across LlamaParse versions (`paragraph` in Doc 1 vs `text` in Doc 2/3) — our [[Chunker-Strategies]] is type-agnostic so this doesn't break anything

### Locks-in
- Schema dependency: `pages[].items[].{type, value, bbox, level}` — if LlamaParse changes its output format meaningfully, we'd need a migration

## Hard rule documented in memory.md

> "DO NOT attempt to re-extract from PDF using PyMuPDF for Normal/Graph RAG — this would break provenance metadata quality compared to LlamaParse output."

## Related decisions

- [[2026-05-11_doc-aware-extraction-prompt]] — entity extractor reads the LlamaParse JSON
- [[2026-05-11_thesis-multidoc-database]] — multi-doc ingest depends on consistent LlamaParse output

## Related concepts

- [[LlamaParse-As-Provenance-Source]]
- [[Hierarchical-Chunking]]
