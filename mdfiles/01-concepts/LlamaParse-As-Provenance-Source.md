# LlamaParse as Single Source of Provenance

**Tags**: #provenance #decision

## Definition

[LlamaParse](https://www.llamaindex.ai/llamaparse) is an external pre-processing tool that converts PDF documents into structured JSON with rich per-item metadata. In our system, the LlamaParse JSON output (one per document) is the **single source of truth for page-level provenance** in Normal RAG and Graph RAG. PageIndex is the exception — it reads the raw PDF directly via PyMuPDF for its own internal tree-building.

## Why a separate pre-processing step

PDF text extraction is notoriously messy:
- Multi-column layouts produce wrong reading order with naive extractors
- Hyphenation at line breaks produces artifacts (`"sab-\nbatical"` → `"sab-batical"` instead of `"sabbatical"`)
- Headers, footers, and page numbers get embedded in body text
- Tables are dumped as garbled line-by-line text
- Headings are mixed with paragraphs (no structural distinction)

LlamaParse handles these with parser-aware processing and returns clean, structured output.

## The JSON structure

```json
{
  "pages": [
    {
      "page_number": 1,
      "page_width": 612,
      "page_height": 792,
      "success": true,
      "items": [
        {
          "type": "heading",
          "level": 2,
          "value": "Section Title",
          "md": "## Section Title",
          "bbox": {"x": 72, "y": 50, "w": 468, "h": 20, "confidence": 0.98}
        },
        {
          "type": "text",
          "value": "Paragraph text...",
          "md": "Paragraph text...",
          "bbox": {"x": 72, "y": 80, "w": 468, "h": 60, "confidence": 0.95}
        }
      ]
    }
  ]
}
```

Key fields:
- `page_number` — explicit, per page
- `type` — `heading`, `text` (newer LlamaParse versions; older used `paragraph`), `list`, `table`, `link`, `footer`, `image`
- `level` (headings only) — H1, H2, H3, ...
- `value` — clean plain text
- `md` — markdown-formatted text
- `bbox` — bounding box with `(x, y, w, h, confidence)`

## How we use it

| Mode | Reads | Why |
|---|---|---|
| **Normal RAG** ([[Vector-RAG-Paradigm]]) | LlamaParse JSON | Page numbers + heading structure for [[Hierarchical-Chunking]] |
| **Graph RAG** ([[Graph-RAG-Paradigm]]) | LlamaParse JSON | Per-page entity extraction with reliable page provenance |
| **PageIndex** ([[PageIndex-Paradigm]]) | PDF directly (via PyMuPDF) | PageIndex builds its own structural tree; pre-structured input would interfere |

Implementation: [[Document-Loader]] reads the JSON, parses into a `PageDocument` model.

## Item-type variation across documents

A subtle gotcha observed during Doc 2 ingestion: the LlamaParse output for our docs is not perfectly consistent in item-type naming:

| Doc | `type` values seen |
|---|---|
| Doc 1 (Faculty Handbook) | `heading`, `paragraph` |
| Doc 2 (Export Control) | `heading`, `text`, `list`, `table`, `link`, `footer`, `image` |
| Doc 3 (Procurement) | `heading`, `text`, `list`, `link`, `footer`, `image` |

This is likely a LlamaParse version difference between when Doc 1 was processed vs Doc 2/3. Our [[Chunker-Strategies]] is type-agnostic for content — it treats any non-heading item as body text — so the inconsistency doesn't break chunking. But it means the chunker also includes `footer` items (page footers, copyright notices), which add minor noise.

## Why we don't re-process PDFs with PyMuPDF for Normal/Graph RAG

A natural question: "couldn't we just use PyMuPDF directly and skip LlamaParse?"

Per [memory.md](../../memory.md):

> "DO NOT attempt to re-extract from PDF using PyMuPDF for Normal/Graph RAG — this would break provenance metadata quality compared to LlamaParse output."

The thesis claims **char-offset-level provenance** as Contribution #1. That claim depends on the source text being clean, structured, and page-aligned. LlamaParse delivers that; raw PyMuPDF doesn't.

## Cost / operational note

LlamaParse is a paid service (free tier ~1000 pages/day). For our 3 docs:
- Faculty Handbook: 145 pages (~$0.45 at accurate mode)
- Export Control Policy: 25 pages
- Procurement Policy: 13 pages
- Total: ~$0.50–1 across all docs

Pre-processing is offline / one-time. New docs are added to the pipeline after manual LlamaParse run + JSON output placed in `data/documents/Doc_N/`.

## Citations

- LlamaParse: https://www.llamaindex.ai/llamaparse (no academic citation; documentation only)

## Related concepts

- [[Hierarchical-Chunking]] — depends on LlamaParse's heading detection
- [[Entity-Extractor]] — reads LlamaParse JSON per page
- [[PageIndex-Paradigm]] — the exception that reads PDF directly

## See also

- Decision: [[2026-04-14_use-llamaparse-for-provenance]]
- Implementation: [[Document-Loader]]
- Note: item-type variation across docs documented in [[2026-05-11_normal-rag-doc-2-ingested]]
