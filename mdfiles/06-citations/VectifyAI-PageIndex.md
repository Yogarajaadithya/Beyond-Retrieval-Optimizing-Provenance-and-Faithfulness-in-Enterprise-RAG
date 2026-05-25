# VectifyAI — PageIndex

**Tags**: #citation

## BibTeX-like citation

```bibtex
@misc{vectifyai_pageindex,
  title={PageIndex: Vectorless and Reasoning-based Document Retrieval},
  author={{VectifyAI}},
  year={2024},
  howpublished={\url{https://github.com/VectifyAI/PageIndex}},
  note={Blog: \url{https://pageindex.ai/blog/pageindex-intro}}
}
```

## Summary

PageIndex is an open-source library by VectifyAI implementing **vectorless, reasoning-based document retrieval**. Builds a hierarchical tree (smart TOC) per document using an LLM, then navigates the tree at query time via LLM reasoning over node summaries. No embeddings, no chunking, no vector DB required for retrieval.

VectifyAI's blog claims **98.7% accuracy on FinanceBench** with this approach.

## Why we cite it

### As the foundational reference for [[PageIndex-Paradigm]]

PageIndex is the third paradigm in our thesis comparison. Without this library, our PageIndex implementation wouldn't exist — we use VectifyAI's algorithm directly (via the bundled `page_index` package in `src/pageindex_rag/page_index/`).

### As the basis for our multi-tree extension

Our [[Multi-Tree-Routing]] is an extension on top of VectifyAI's library:
- Their library: one tree per pipeline instance
- Our extension: discover all trees in a directory, LLM-route queries to selected tree(s), per-doc allocation, balanced merge

We cite the library + propose the multi-tree extension as a small but real contribution.

### As a thesis novelty angle

Most published RAG comparison literature is binary (Vector vs Graph). Including PageIndex as a **third paradigm** is novel — VectifyAI's approach has very little academic comparison work attached to it (the blog claim of 98.7% on FinanceBench is industry-only, not peer-reviewed).

The thesis can claim: *"We provide the first published peer-reviewable comparison of vectorless reasoning-based retrieval (PageIndex) against Vector RAG and Graph RAG on a multi-doc enterprise corpus."*

## What the thesis cites it for specifically

1. **Methodology chapter**: as the source of the PageIndex algorithm we use; cite VectifyAI's blog + GitHub
2. **Related Work**: note the absence of published peer-reviewed comparison and position our thesis as filling that gap
3. **Findings**: cite when reporting PageIndex's per-query latency (scales with tree size — observed on our docs)
4. **Discussion / Future Work**: cite VectifyAI's 98.7% FinanceBench claim as the industry benchmark; note our thesis evaluates on enterprise policy docs (different domain)

## Operational note

The VectifyAI library is **bundled** in our repo at `src/pageindex_rag/page_index/` rather than installed via pip. This is because:
- The package isn't on PyPI under a stable name as of our integration date
- We made small wrappers / config tweaks (see [[Tree-Builder]]) that benefit from co-located source

The bundled reference implementation lives next to our own code so we can read it during development and ensure correct usage.

## Tree-build cost and quality

| Doc | Pages | Build time | Final tree size | TOC verification |
|---|---|---|---|---|
| Faculty Handbook | 145 | ~5 min | 632 KB, 185 top-level nodes | 100% |
| Export Control Policy | 25 | ~3 min | 73 KB, 36 nodes | 100% |
| Procurement Policy | 13 | ~3 min | 82 KB, 36 nodes | 100% (auto-TOC) |

All three trees achieved 100% verification accuracy — strong endorsement of the library's tree-building quality on policy documents.

## Related concepts

- [[PageIndex-Paradigm]]
- [[Multi-Tree-Routing]] (our extension)
- [[Tree-Builder]] (our wrapper)
- [[Body-Text-Rule-Limitation]] — PageIndex naturally avoids this by retrieving raw page text via structural navigation

## See also

- Library: https://github.com/VectifyAI/PageIndex
- Blog: https://pageindex.ai/blog/pageindex-intro
- Implementation: [[Tree-Builder]], [[PageIndex-Pipeline]]
