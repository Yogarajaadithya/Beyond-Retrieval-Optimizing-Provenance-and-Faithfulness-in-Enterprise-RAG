# PageIndex Paradigm

**Tags**: #paradigm #provenance

## Definition

PageIndex is a **vectorless, reasoning-based retrieval** paradigm developed by [VectifyAI](https://github.com/VectifyAI/PageIndex). Rather than embedding chunks for similarity search, it builds a **hierarchical tree** (essentially an LLM-generated table of contents) over each document. At query time, an LLM reasons over the tree structure to navigate to the most relevant section, then fetches the actual page content.

No embeddings, no chunking, no vector database needed for retrieval. The retrieval mechanism is **LLM reasoning over document structure**.

## How we use it

Full implementation in [`src/pageindex_rag/`](../../src/pageindex_rag/). See [[PageIndex-Pipeline]] and [[Tree-Builder]].

### Tree building (offline, once per doc)
- `TreeBuilder.build(pdf_path)` reads the PDF via PyMuPDF
- GPT-5.4 generates a hierarchical TOC: each node has `node_id`, `title`, `summary`, `start_index`, `end_index` (page range)
- Trees cached to `data/pageindex/{stem}_tree.json`
- If the PDF has no formal TOC, PageIndex uses its `process_no_toc` path to auto-generate one
- TOC verification runs after build — reports accuracy (100% on all 3 docs we ingested)

### Multi-tree routing (our extension)
Originally PageIndex supports one tree per pipeline instance. We extended it ([[Multi-Tree-Routing]]):
1. On `__init__`: discover all `data/pageindex/*_tree.json`, load each into `{doc_name: tree}` dict
2. On `retrieve(query)`:
   - **Step A** — LLM picks which 1–2 trees to enter (based on first-top-level-summary of each tree)
   - **Step B** — Run existing tree-walk on each selected tree (LLM navigates the tree to the right node)
   - **Step C** — Per-doc allocation: each tree gets `ceil(top_k / N)` slots, then clip to `top_k` overall

### Generation
Standard: GPT-5.4 receives `[Source N]` blocks with section + page-range provenance.

## Why it matters

PageIndex is the **third leg** of the thesis comparison. It's the most novel of the three paradigms — most existing RAG comparison literature is binary (Vector vs Graph).

It also has a critical property for the thesis: it **avoids the body-text rule limitation entirely** (see [[Body-Text-Rule-Limitation]]) by reasoning over document structure rather than extracting structured triples. When a query requires reading a conditional clause, PageIndex navigates to the section containing it and returns the raw text — letting the answer LLM read the rule directly.

## Strengths and weaknesses (thesis-relevant)

| Strength | Why |
|---|---|
| Multi-hop synthesis | Tree-walk navigates across sections naturally |
| Structure-aware retrieval | Section headings guide reasoning |
| No embedding required | Works on documents where embedding-quality is uncertain |
| **Avoids [[Body-Text-Rule-Limitation]]** | Retrieves raw page text where rules live |
| Per-document provenance native | Each tree node has explicit page ranges |

| Weakness | Why (originally — preserved as historical record) |
|---|---|
| Tree-walk slow on large trees | Faculty Handbook (185 nodes) takes ~100s per query; Procurement (36 nodes) ~3s |
| Doc-level selection too shallow at scale | First-top-level-summary heuristic misses tangential topics; doc catalog would help |
| Cost scales with tree size | More LLM calls per query on large trees |

### Status updates — the journey (chronological, wikilinks to detail)

- **2026-05-18 — Four problems classified via Deep Research + code check.** Only the doc-selection signal was a true bug; the latency outlier collapses into tree-granularity; cross-doc reasoning is paradigm-inherent to OSS PageIndex (map-reduce is the principled vectorless upgrade); the architecture itself is the dominant published vectorless pattern, not naive. See [[2026-05-18_pageindex-four-problems-classified]] and [[PageIndex-At-Scale-Research-2026-05-18]].
- **2026-05-18 — *Doc-level selection too shallow* → ✅ FIXED & verified (2-step).** Description-only routing implemented first but still misrouted Q2/Q4; escalated to **description + full section-title list** per doc with an inclusive prompt — Q2 → `['FH','ECP']`, Q4 → `['ECP','FH']`, no Q1/Q3 regression. Stays vectorless. ADR: [[2026-05-18_pageindex-doc-description-routing]].
- **2026-05-18 — *Tree-walk slow on large trees* → ⚖️ Re-diagnosed.** Not iterative descent — `tree_retriever.py` already uses the one-shot whole-tree pattern. The ~100s outlier is GPT-5.4 reasoning-token *variance* on the over-flat 185-node FH prompt (same FH tree took 6.7s in Q3, 100s in Q2 — same run). **P2 collapses into the tree-granularity problem (P4)**, not a parallelization gap.
- **2026-05-20 — P2/P3/P4 → ⏸️ DEFERRED to project wrap-up** per user decision. Round-2 practitioner research strengthened the case for a small-router/big-answerer pipeline split (Crespo "Haiku ≈ Sonnet on selection"; HiFi-RAG NeurIPS 2025 winner uses exactly this pattern), but implementation gates on deploying a second model on the Azure resource. System answers correctly today on the smoke-test queries; only latency is bothersome on Q2-style outliers. See [[PageIndex-Router-Split-Research-2026-05-20]] and [[to-do.md|to-do.md]] under "PageIndex latency polish — DEFERRED".

## Predicted winning archetypes

Per [[Query-Archetype-Taxonomy]], PageIndex predicts as the winner for:
- **Multi-hop synthesis** (tree navigates document structure)
- **Body-text rule retrieval** (succeeds where Graph RAG fails — see [[Body-Text-Rule-Limitation]])

## How it relates to the 2/3-vote failure

[[2026-05-13_2-3-vote-query-failure-trace]] documents Graph RAG failing on a clause-form rule. PageIndex is predicted to succeed on the same query by navigating to Procurement Policy → "Conflicts of Interest" section → finding the rule in raw text. This is the thesis-strengthening positive finding: the three paradigms have fundamentally different mechanisms for handling clause-form rules.

## Citations

- [[VectifyAI-PageIndex]] — the original PageIndex library and reference papers
- Comparable structure-aware approaches: RAPTOR, TreeRAG (variants of hierarchical retrieval)

## Related concepts

- [[Vector-RAG-Paradigm]] — similarity-based alternative
- [[Graph-RAG-Paradigm]] — structural-relationship alternative
- [[Multi-Tree-Routing]] — our multi-doc extension to PageIndex
- [[Body-Text-Rule-Limitation]] — what PageIndex avoids by design

## See also

- Implementation: [[PageIndex-Pipeline]], [[Tree-Builder]], [[Multi-Tree-Routing]]
- Findings: [[2026-05-11_six-paradigm-failure-modes]], [[2026-05-13_doc-3-ingested-across-all-3-modes]]
