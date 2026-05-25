# Tree Builder (PageIndex) — Implementation

**Tags**: #implementation

## Overview

The Tree Builder is the offline component that constructs a hierarchical tree (LLM-generated TOC) for each PDF document. The trees are cached to disk and loaded at query time by [[PageIndex-Pipeline]].

Main file: [`src/pageindex_rag/tree_builder.py`](../../src/pageindex_rag/tree_builder.py).

Built on top of VectifyAI's [PageIndex library](https://github.com/VectifyAI/PageIndex) — we wrap it with caching, error handling, and our project's conventions.

## What the tree contains

Each node represents a section of the document:

```json
{
  "node_id": "0000",
  "title": "Section title",
  "summary": "LLM-generated summary of this section's content",
  "start_index": 1,
  "end_index": 3,
  "nodes": [
    { ... child nodes ... }
  ]
}
```

For Faculty Handbook (185 top-level nodes, 365 total): nested hierarchy with child nodes.
For Procurement Policy (36 top-level, 36 total): flat — short doc, no nesting.

## TreeBuilder class

```python
class TreeBuilder:
    def __init__(self, model: str | None = None):
        self.model = model or os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")
        TREE_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    def build(self, pdf_path: str, force_rebuild: bool = False) -> list[dict]:
        pdf_path = Path(pdf_path)
        tree_path = self._tree_path(pdf_path)
        
        # Cache check
        if tree_path.exists() and not force_rebuild:
            with open(tree_path) as f:
                data = json.load(f)
            return data["structure"] if isinstance(data, dict) and "structure" in data else data
        
        # Build new
        opt = config(
            model=self.model,
            toc_check_page_num=20,
            max_page_num_each_node=10,
            max_token_num_each_node=20000,
            if_add_node_id="yes",
            if_add_node_summary="yes",
            if_add_doc_description="no",
            if_add_node_text="no",
        )
        tree = page_index_main(str(pdf_path), opt)
        
        with open(tree_path, "w") as f:
            json.dump(tree, f, indent=2, ensure_ascii=False)
        
        return tree
    
    def load(self, pdf_path: str) -> list[dict]:
        # Same as build but raises FileNotFoundError if no cache
        ...
    
    def _tree_path(self, pdf_path: Path) -> Path:
        return TREE_OUTPUT_DIR / f"{pdf_path.stem}_tree.json"
```

## Build process (what PageIndex does internally)

When the user runs `python -m src.pageindex_rag.tree_builder --pdf <path>`:

1. **Parse PDF**: PyMuPDF extracts text per page
2. **Find TOC pages**: scans first `toc_check_page_num=20` pages for a table of contents
3. **Either**:
   - **`toc found`** → extract TOC structure directly; map TOC entries to page ranges
   - **`no toc found` (process_no_toc path)** → LLM generates a TOC from scratch using page-level summaries
4. **Verify TOC**: cross-checks generated TOC entries against actual document page ranges
5. **Generate summaries**: for each TOC entry, LLM produces a short content summary
6. **Build tree structure**: nested JSON with `node_id`, `title`, `summary`, `start_index`, `end_index`, optional `nodes` (children)
7. **Save to disk**: cached at `data/pageindex/{pdf_stem}_tree.json`

Verbose console output during build (visible in our task notification outputs):

```
Building PageIndex tree for: Faculty Handbook.pdf
  Model: gpt-5.4
  This may take a few minutes (GPT calls)...
Parsing PDF...
start find_toc_pages
toc found
start detect_page_index
index found
process_toc_with_page_numbers
start_index: 1
start toc_transformer
start toc_index_extractor
Document validation: 145 pages, max allowed index: 145
start verify_toc
check all items
accuracy: 100.00%
Tree saved to: data\pageindex\Faculty Handbook_tree.json

Done — 185 top-level nodes
```

## Configuration parameters

- `toc_check_page_num=20` — look for TOC in first 20 pages
- `max_page_num_each_node=10` — each leaf node represents at most 10 pages
- `max_token_num_each_node=20000` — each node's content stays under 20K tokens for downstream LLM context
- `if_add_node_id="yes"` — assigns IDs like "0000", "0001", ...
- `if_add_node_summary="yes"` — generates per-node summaries (essential for [[Multi-Tree-Routing]] doc selection)
- `if_add_doc_description="no"` — skip doc-level description (we use first node summary instead)
- `if_add_node_text="no"` — don't include raw text in tree (fetched at query time from PDF)

## Cache behavior

Trees are cached by `pdf_path.stem`:

| PDF | Tree file |
|---|---|
| `data/documents/Doc_1/Faculty Handbook.pdf` | `data/pageindex/Faculty Handbook_tree.json` |
| `data/documents/Doc_2/Export Control Policy ... .pdf` | `data/pageindex/Export Control Policy ... _tree.json` |
| `data/documents/Doc_3/Procurement Policy ... .pdf` | `data/pageindex/Procurement Policy ... _tree.json` |

Tree files preserved across sessions — building is offline / once per doc. The `--rebuild` flag forces a re-build.

## Verification accuracy

PageIndex includes a `verify_toc` step that compares the generated TOC to the actual document page-range structure. All 3 of our docs achieved **100% verification accuracy**, including Doc 3 (Procurement Policy) which had no formal TOC and required `process_no_toc` auto-generation.

## Build cost / time

For our 3 docs:

| Doc | Pages | Build time | LLM cost (est.) |
|---|---|---|---|
| Faculty Handbook | 145 | ~5 min | ~$1.00 |
| Export Control Policy | 25 | ~3 min | ~$0.50 |
| Procurement Policy | 13 | ~3 min | ~$0.30 |

Total: ~$2 across all 3 docs for tree building. One-time cost (cached).

## Tree size on disk

| Doc | Top-level nodes | Total nodes | File size |
|---|---|---|---|
| Faculty Handbook | 185 | 365 | 632 KB |
| Export Control Policy | 36 | 36 | 73 KB |
| Procurement Policy | 36 | 36 | 82 KB |

File size scales with both node count and summary length. The 632 KB Faculty Handbook tree is the largest single file in `data/pageindex/`.

## Use of `if_add_node_text="no"`

We deliberately don't embed raw text into tree nodes. Instead, the actual page text is fetched at query time from the PDF (via the same PyMuPDF that was used to build the tree). This keeps tree files small + decouples tree from PDF text storage.

Trade-off: tree-walks require the PDF to be present at query time. Trees cached without PDFs are useless.

## CLI invocation

```
python -m src.pageindex_rag.tree_builder --pdf <path>
python -m src.pageindex_rag.tree_builder --pdf <path> --rebuild   # force rebuild
```

Runs as a Python module (not a script) because of the relative import from `.page_index`.

## Related concepts

- [[PageIndex-Paradigm]]
- [[Multi-Tree-Routing]] (uses these trees at query time)
- [[VectifyAI-PageIndex]] (the underlying library citation)

## See also

- Implementation: [[PageIndex-Pipeline]]
