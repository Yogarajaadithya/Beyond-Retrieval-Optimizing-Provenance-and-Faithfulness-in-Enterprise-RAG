# Finding: Doc 3 (Procurement Policy) Ingested Across All 3 Modes

**Tags**: #multi-doc

## Date

2026-05-13

## Summary

Doc 3 — **"Procurement Policy — Procurement General Policies and Procedures"** (13 pages, U-M) — was ingested into all three retrieval modes using the existing CLIs. Total time: ~10 minutes. Final 3-doc state achieved.

## Run details

### Normal RAG ingest

```bash
python ingest.py --input "data/documents/Doc_3/Procurement Policy — Procurement General Policies and Procedures.json"
```

- Loaded 13 pages from LlamaParse JSON
- [[Hierarchical-Chunking]] produced **47 chunks**
- Embedded via ada-002 (3 batches of 16)
- Pushed to Qdrant: **655 → 702 points** (+47 for Doc 3)
- Latency: ~2 min total

### Graph RAG ingest

```bash
python ingest_graph.py \
  --input "data/documents/Doc_3/Procurement Policy — Procurement General Policies and Procedures.json" \
  --doc-context "University Procurement Policy covering procurement authority, purchasing with sponsored funds, ethical conduct (conflicts of interest, gratuities, confidentiality), financial controls, IT security, taxes, donations, and the procure-to-pay process." \
  --yes
```

- Extracted from 13 pages using GPT-5.4 with the [[2026-05-11_doc-aware-extraction-prompt|Level-2 prompt]]
- Total raw: **435 entities, 358 relationships**
- **Zero JSON parse errors** (confirms [[2026-05-11_bump-token-caps-for-quality|token caps fix]] still effective)
- After Neo4j MERGE: **339 net new entities (96 merged with existing)**, 356 net new relationships
- Final: **4,883 → 5,222 entities; 5,082 → 5,438 relationships**
- Latency: ~3 min total

### PageIndex tree build

```bash
python -m src.pageindex_rag.tree_builder --pdf "data/documents/Doc_3/Procurement Policy — Procurement General Policies and Procedures.pdf"
```

- **No formal TOC in the PDF** → PageIndex auto-generated via `process_no_toc` path
- **100% TOC verification accuracy** (Doc 3's 13 pages perfectly mapped)
- Tree saved to `data/pageindex/Procurement Policy — Procurement General Policies and Procedures_tree.json`
- 82 KB file size, 36 top-level nodes (flat structure — no nesting; expected for a short operational manual)
- Latency: ~3 min total

## Final 3-doc state

| Store | Doc 1 (FH) | Doc 2 (ECP) | Doc 3 (Procurement) | Total |
|---|---|---|---|---|
| **Qdrant chunks** | 585 | 70 | 47 | **702** |
| **Neo4j entities** | 4,174 | 709 | 339 | **5,222** |
| **Neo4j relationships** (cumulative) | — | — | — | **5,438** |
| **PageIndex trees** (KB) | 632 | 73 | 82 | 3 trees, ~787 KB |

## Key findings from this ingestion

### Finding A — 96 entities merged: cross-doc overlap as expected

Of Doc 3's 435 raw entities, **only 339 created new nodes**. The other 96 merged with existing Faculty Handbook or Export Control Policy entities. This represents **real cross-doc topical overlap** — exactly the kind of multi-doc confusion the professor's correction wanted us to surface.

Examples likely included in the 96 merges: "University of Michigan", "Office of the Provost", "Board of Regents", "Conflicts of Interest", "Sponsored Projects" — entities mentioned in multiple docs.

### Finding B — Process is now the dominant entity type

After 3 docs, entity type distribution:

| Type | Count after 3 docs |
|---|---|
| **Process** | 908 (now #1) |
| Policy | 867 |
| Role | 821 |
| Organization | 731 |
| Department | 487 |
| ... | (22 more types) |

Procurement Policy is process-heavy ("strategic sourcing", "contract negotiations", "supplier management", "procure-to-pay process"), driving Process to the top spot. Confirms the [[2026-05-11_doc-aware-extraction-prompt|Level-2 prompt's loosened taxonomy]] is working — GPT-5.4 is correctly categorizing process-oriented language.

### Finding C — Conflict-of-Interest collapse confirmed at 3-doc scale

Procurement Policy explicitly has a "A. CONFLICTS OF INTEREST" subsection on page 3. After ingestion, querying the graph for `name CONTAINS 'conflict of interest'` returns:

> 5 results, **all from Faculty Handbook**, zero from Procurement Policy

The Procurement Policy's CoI entity was merged into Faculty Handbook's first-ingested version. This is exactly the [[Provenance-Collapse]] §5 finding **reproduced at 3-doc scale, on a topically-overlapping pair where the finding is now domain-meaningful**:

- Faculty Handbook CoI is about research COI (faculty earning outside income, etc.)
- Procurement Policy CoI is about vendor COI (university employee affiliated with supplier)

These are *different concepts* with the same name. Collapsing them loses semantic distinction. This is a vivid worked example for the thesis.

## Notable observations

### Doc 3 had no formal TOC

Most PDFs have a built-in table of contents that PageIndex uses for tree construction. Doc 3 (Procurement Policy) didn't — its TOC equivalent is just the numbered section headings (I, II, III, ...) on each page. PageIndex's `process_no_toc` fallback correctly auto-generated a tree from the section structure with **100% verification accuracy**.

### Latency was fast due to parallel execution

Graph RAG ingest and PageIndex tree build ran in parallel (different services: Neo4j vs file-system; both call GPT but at low enough rate to avoid throttling). No rate-limit issues at this small scale.

### Doc 3 + Doc 2 + Doc 1 in graph: ~10 min total of GPT calls

Confirms the incremental-ingestion property of the multi-doc architecture: from now on, each new doc costs only the time to process that doc, not re-ingestion of existing data.

## Predicted impact on existing diagnostic suite

The 4-query [[Diagnostic-Suite]] was designed around Doc 1 + Doc 2 content. With Doc 3 added:

- **Q1 (BIS, Doc-2-only)**: unchanged behavior expected — BIS is still ECP-only
- **Q2 (ORSP, shared entity)**: now likely shared across **all 3 docs** (research administration is ubiquitous) — Graph RAG provenance collapse failure should be more obvious
- **Q3 (cross-doc synthesis)**: may now span 3 docs instead of 2 — multi-tree routing's behavior at N=3 is a new test
- **Q4 (conflict probe)**: international research sharing also touches Procurement (international purchases, sanctioned country lists in Procurement Policy section X) — may trigger 3-way retrieval

Re-running [`run_diagnostics.py`](../../run_diagnostics.py) at 3-doc state is a planned follow-up.

## Related concepts

- [[Multi-Doc-Entity-Disambiguation]]
- [[Provenance-Collapse]] (vivid 3-doc demonstration)
- [[Multi-Tree-Routing]]

## See also

- Decision: [[2026-05-11_doc-aware-extraction-prompt]]
- Decision: [[2026-05-11_bump-token-caps-for-quality]]
- Concept: [[Graph-RAG-Paradigm]]
