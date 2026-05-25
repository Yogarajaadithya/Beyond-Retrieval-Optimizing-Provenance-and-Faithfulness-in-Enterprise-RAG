# Multi-Document Vectorless/Tree-Based Retrieval at Scale: Diagnosing Four Problems in a PageIndex Implementation

## TL;DR

- **One of the four diagnosed problems (Problem 3, no native cross-document reasoning) is paradigm-inherent to open-source PageIndex**: VectifyAI itself ships no built-in multi-document mechanism — the project's own README (VectifyAI/PageIndex, retrieved May 2026) lists "Multi-Document Search" as an "upcoming tutorial," and the recommended workaround is an external router (SQL-by-metadata, vector-by-semantics, or LLM-by-description). The other three problems are all engineering-fixable within the vectorless paradigm.
- **The 100-second tree-walk on the 145-page Faculty Handbook is partly an implementation choice, not a paradigm law.** PageIndex's public open-source retrieval tutorial uses a *one-shot whole-tree* LLM call (the entire TOC fits in one prompt and the LLM returns a JSON node list); VectifyAI's own hosted API additionally uses value-function MCTS. RAPTOR (Sarthi et al., ICLR 2024, Section 3 — "Querying") explicitly found that *collapsed-tree* retrieval beats layer-by-layer tree traversal on QA accuracy — but RAPTOR is embedding-based, so adopting it would compromise the "vectorless" comparison. The honest finding is: a one-shot LLM call over a 185-node tree on a frontier model is inherently in the 5–30s range for long-summary trees; ~100s indicates that the current implementation is descending sequentially rather than using the one-shot pattern, which is fixable.
- **For doc routing at 3–10 docs, replace the "first top-level node's summary" signal with an LLM-generated one-sentence doc description** — this is exactly what VectifyAI's official "Doc Search by Description" tutorial recommends as the lightweight pattern, and it directly addresses the Q2/Q4 routing failures. Embedding-based pre-filter (RouterRetriever, Lee et al., AAAI 2025) only pays off above ~100 documents.

## Key Findings

1. **PageIndex has no canonical multi-document pattern in the open-source library.** The README's "What's coming" section explicitly lists "Multi-Document Search" as a future tutorial. VectifyAI's docs site provides three retrofitted workarounds — Search by Metadata (Query-to-SQL), Search by Semantics (vector pre-filter with a DocScore formula), and Search by Description (LLM router over LLM-generated one-sentence doc descriptions). VectifyAI's enterprise-only "PageIndex File System" (PageIndex Team blog, May 2026) adds a corpus-level virtual-node tree, but it is not in the open-source repo.
2. **The current "first top-level node's summary" routing signal is strictly worse than every documented PageIndex alternative.** All three official tutorials use either structured metadata or a whole-tree-derived summary as the routing signal.
3. **Comparable hierarchical methods (RAPTOR, MemWalker, ReadAgent, GraphReader, LATTICE) build one tree per document but apply different traversal mechanics.** Only LATTICE (Gupta et al., "LLM-guided Hierarchical Retrieval," arXiv 2510.13217, Oct 2025) and Microsoft GraphRAG (Edge et al., 2024) build a corpus-level hierarchy with a root router; RAPTOR/MemWalker/ReadAgent/PageIndex are per-document trees plus an external multi-doc orchestrator.
4. **PageIndex's published open-source tree-walk is a single LLM call**, not a per-level descent. The DeepWiki line-numbered reference and the official "LLM Tree Search" tutorial both show one prompt containing the full tree and one JSON output of node_ids. Per-level sequential descent (which the thesis stack appears to implement) is the *slow* pattern; one-shot is the documented baseline; hybrid LLM + MCTS is the hosted-API pattern (not open-sourced).
5. **The 98.7% FinanceBench number is not independently reproduced.** It is published only by VectifyAI's own Mafin2.5-FinanceBench repository, on the FinanceBench public set with VectifyAI's own evaluation code. PageIndex has no peer-reviewed paper; the closest peer-reviewed analogues are RAPTOR (Sarthi et al., ICLR 2024) and ReadAgent (Lee et al., ICML 2024). MemWalker remains an arXiv preprint (arXiv:2310.05029, 2023), not peer-reviewed.
6. **The default `max_page_num_each_node=10` / `max_token_num_each_node=20000` parameters have no published ablation.** They are config defaults in `run_pageindex.py`; no GitHub issue gives tuning guidance.

## Q1 — Multi-document vectorless/tree-based retrieval at scale

**What the literature / production systems do.**
VectifyAI's own open-source `PageIndex` (VectifyAI/PageIndex GitHub, 30.8k stars as of May 2026) explicitly states "PageIndex currently enables reasoning-based RAG within a single document by default. For users who need to search across multiple documents, we provide three best-practice workflows" (tutorials/doc-search README, VectifyAI 2026). The three workflows are:
- **By Metadata** — Query-to-SQL: an LLM converts the user query to a SQL filter against a document-metadata table; selected `doc_id`s are then routed to per-tree retrieval. (docs.pageindex.ai/tutorials/doc-search/metadata, last updated March 30, 2026.)
- **By Semantics** — chunk all documents, embed with any encoder, vector-search to get top-K chunks, then aggregate to a `DocScore = (1/√(N+1)) · Σ ChunkScore(n)` per document, route the top-scoring docs to per-tree retrieval. *This breaks the vectorless promise* — VectifyAI's own scaling recommendation for diverse-topic corpora reintroduces vectors at the routing layer. (docs.pageindex.ai/tutorials/doc-search/semantics.)
- **By Description** — LLM generates a one-sentence description per tree (from the tree structure), and at query time an LLM router receives `{doc_id, doc_name, doc_description}` for every document and emits a JSON list of relevant doc_ids. Marked "lightweight approach that works best with a small number of documents." (docs.pageindex.ai/tutorials/doc-search/description.)

VectifyAI's enterprise-only "PageIndex File System" (PageIndex Team blog, May 3 2026, pageindex.ai/blog/pageindex-filesystem) goes further: a **single corpus-level tree** with virtual topic/metadata nodes synthesized by LLM clustering, query-dependent tree shape, and per-node decision between layer-wise descent and dynamic flattening. This is **not** in the open-source repo and the post is marketing copy, but it is the only public statement of what VectifyAI considers "tree search at scale."

**Comparable hierarchical methods.**

| System | Per-doc tree? | Corpus-level tree? | Multi-doc mechanism | Vectorless? |
|---|---|---|---|---|
| RAPTOR (Sarthi et al., ICLR 2024, arXiv 2401.18059) | Yes (recursive cluster-summarize bottom-up) | No (treats whole corpus as one tree at indexing) | Implicit via collapsed-tree retrieval | No — uses SBERT embeddings |
| MemWalker (Chen, Pasunuru, Weston, Celikyilmaz; arXiv 2310.05029, 2023 — preprint only) | Yes (summary tree per document) | No | None — single doc | Yes |
| ReadAgent (Lee, Chen, Furuta, Canny, Fischer; ICML 2024, arXiv 2402.09727) | "Gist memory" pages, not tree | No | None | Yes |
| GraphReader (Li et al., EMNLP Findings 2024, arXiv 2406.14550) | Graph per doc, not tree | No | None | Hybrid (uses key-element matching) |
| Microsoft GraphRAG (Edge et al., arXiv 2404.16130, 2024) | No — corpus-level knowledge graph + community hierarchy | Yes (Leiden community tree) | Native: global search runs map-reduce over all community summaries | Hybrid |
| HiRAG (Huang et al., Findings EMNLP 2025) | No — corpus-level hierarchical KG | Yes | Native | No — embedding-based |
| FunnelRAG (Zhao et al., Findings NAACL 2025, arXiv 2410.10293) | No — coarse-to-fine flat | N/A | Native progressive funnel | Hybrid |
| LongRAG (Jiang et al., 2024, arXiv 2406.15319) | No — long-unit chunking | No | Top-K over long units | No — uses BGE |
| LATTICE — "LLM-guided Hierarchical Retrieval" (Gupta, Chang, Bui; arXiv 2510.13217v1, 15 Oct 2025) | No | **Yes** — single semantic tree over corpus, LLM beam-search traversal with calibrated relevance | Native — logarithmic search in corpus size | Yes (search LLM) |
| **PageIndex (VectifyAI, open-source)** | Yes | No (enterprise "File System" promises it; not OSS) | External: SQL / vector / LLM-router | Yes (in OSS) |

**How this addresses Problem 3 (no native cross-document reasoning).** It establishes that "one-tree-per-doc + external router" is in fact the dominant pattern in 2023–2024 published vectorless work (MemWalker, ReadAgent, PageIndex itself). A unified corpus-level tree appears only in 2025 (HiRAG, LATTICE) and in GraphRAG (which is graph- and embedding-based). For a 3-to-10-doc thesis, the per-doc + LLM router pattern is *not* embarrassing — it is the SOTA pattern for purely vectorless systems. The Microsoft GraphRAG map-reduce pattern (global search over community summaries) is the natural cross-doc upgrade if you accept some hybridization.

**Caveats.** VectifyAI's "PageIndex File System" is enterprise-only marketing copy as of May 2026; there is no open implementation, no public benchmark, no peer review. LATTICE is a recent preprint (Oct 2025), not yet peer-reviewed; its reported numbers are on BRIGHT StackExchange subsets ("LATTICE yields the highest average recall (74.8%) and substantially outperforms BM25 across all subsets (avg +9.5 pp) and ReasonIR-8B on average (+4.0 pp)," Figure 1 caption), not on policy documents.

## Q2 — Tree-walk latency: inherent or fixable?

**How PageIndex actually traverses (open-source).** VectifyAI's official "LLM Tree Search" tutorial (docs.pageindex.ai/tutorials/tree-search/llm) shows a *single* LLM call:

```
prompt = f"""You are given a query and the tree structure of a document.
You need to find all nodes that are likely to contain the answer.
Query: {query}
Document tree structure: {PageIndex_Tree}
Reply in the following JSON format:
{ "thinking": <reasoning>, "node_list": [node_id1, ...] }
"""
```

The tutorial adds "In our dashboard and retrieval API, we use a combination of LLM tree search and value function-based Monte Carlo Tree Search (MCTS). More details will be released soon." The MCTS variant is *not* in the open-source library. The DeepWiki-indexed `pageindex/retrieve.py` (commit 8f1ed778) shows only three tool functions — `get_document`, `get_document_structure` (strips the `text` field), `get_page_content` — that an external agent calls iteratively; the open-source library exposes no built-in recursive descent. **The "VectifyAI tree-walk does sequential LLM calls descending the hierarchy" assumption in the diagnostic is likely incorrect — or specific to whichever cookbook the thesis stack invoked.**

**Algorithmic complexity.**
- One-shot whole-tree call: **O(1) LLM calls per query**, but prompt size = O(N_nodes × avg_summary_tokens). For the 632 KB Faculty Handbook tree this is roughly 150–200K input tokens — well within frontier-model context (Gemini 1.5 Pro, Claude 3.5/4, GPT-4.1) but slow (5–30s typical TTFT for that prompt size).
- Per-level descent with branching factor B and depth D: **O(B × D) sequential calls**. For the Faculty Handbook this would be roughly 4–6 levels × 5–10 children = 20–60 calls × ~2s each = 40–120s. *That matches the observed 100s.*
- Beam search with width W: **O(W × D)**, parallelizable across siblings within a level.

**Published faster alternatives.**
- **RAPTOR collapsed-tree** (Sarthi et al., ICLR 2024, arXiv 2401.18059, Section 3): flatten the tree, embed every node, cosine-similarity to query, retrieve until token budget. Verbatim: "The collapsed tree approach consistently performs better. We believe collapsed tree retrieval is better due to offering greater flexibility than tree traversal; i.e., by searching through all the nodes simultaneously, it retrieves information that is at the correct level of granularity for a given question" (tested on 20 stories from the QASPER dataset, Figure 3). Latency is ~vector-search speed (milliseconds). **But this is embedding-based**, so adopting it would silently turn PageIndex into RAPTOR — i.e., it would compromise the vectorless paradigm comparison.
- **LATTICE beam-traversal** (Gupta et al., arXiv 2510.13217, Oct 2025): logarithmic in corpus size with calibrated relevance scores combined into a path-relevance metric across branches. Best-first with a beam, parallelizable. Reported on BRIGHT subsets, no policy-document evaluation.
- **HIRO** (arXiv 2406.09979, 2024): hierarchical querying with adaptive thresholds; reports shorter contexts than RAPTOR tree traversal but longer than collapsed-tree.
- **PageIndex Hybrid Tree Search** (docs.pageindex.ai/tutorials/tree-search/hybrid): VectifyAI's own answer to its latency problem — combine LLM tree search with a value function built from chunk embeddings (chunk the node, vector-search, aggregate to node score), parallel queue. This is **the same compromise as RAPTOR's collapsed tree**: it reintroduces embeddings.
- **GraphReader** (Li et al., EMNLP Findings 2024): "outperforms GPT-4 with a 128k input length" via graph exploration with a 4k window; the agent uses predefined functions over the graph, which is naturally parallelizable.

**Is ~100s expected for 185 nodes?** If the implementation is iterative descent: yes, 40–120s is the expected band. If it is one-shot whole-tree: 5–30s is expected (large prompt latency on frontier models). The 100s observation thus suggests the thesis implementation invokes a per-level or per-node descent pattern. Independent evidence: VectifyAI/PageIndex Issue #106 ("Self-hosted latency benchmark request," Taooo-habitus, Feb 9 2026, status: Open) reports 125–140s for tree *generation* (not retrieval) on a 128-page scanned PDF with concurrent requests, confirming the order-of-magnitude latency cost of this paradigm even when parallelized.

**Caveat.** The honest paradigm-level statement is: **vectorless reasoning-based retrieval pays a 10–50× latency tax over vector RAG** because every retrieval decision is an LLM inference. The Tao An piece "The Hidden Cost of 98% Accuracy" (Medium, April 2025) summarizes: "Tree search prioritizes accuracy over speed" — quoting VectifyAI's own copy — and notes that PageIndex publishes no latency numbers. This is the most cite-worthy framing for the thesis.

## Q3 — Document routing: SOTA signal

**Routing literature.**
- **RouterRetriever** (Lee, Soldaini, Cohan, Seo, Lo; AAAI 2025, Proc. AAAI 39:11995–12003, doi:10.1609/aaai.v39i11.33306; preprint arXiv:2409.02685): mixture-of-expert *embedding* models with a routing mechanism over a pilot library; gains average +2.1 nDCG@10 over MSMARCO-trained baseline on BEIR. Embedding-based; designed for many domains.
- **Adaptive-RAG** (Jeong et al., NAACL 2024): T5-Large classifier on three-way query-complexity labels; reduces cost.
- **LTRR — Learning To Rank Retrievers** (Diaz et al., arXiv 2506.13743, 2025): trains a router over multiple retrievers; surveys the routing-LLM literature and concludes corpus-similarity is a reliable training-free criterion.
- **RAGRouter** (Zhang et al., arXiv 2505.23052, 2025): uses document embeddings + RAG capability embeddings with contrastive learning.

**For tree-based retrieval — what should the routing LLM see?** PageIndex's own three official routing recipes are graded by docs.pageindex.ai by document count and metadata availability:

| Signal | Source | Best at scale |
|---|---|---|
| First top-level node summary (current thesis impl) | None — implementation invention | Unreliable |
| Structured metadata + Query-to-SQL | docs.pageindex.ai/tutorials/doc-search/metadata | When clean metadata exists |
| LLM-generated one-sentence doc description | docs.pageindex.ai/tutorials/doc-search/description | 3–~50 docs |
| Vector DocScore aggregated over all chunks | docs.pageindex.ai/tutorials/doc-search/semantics | Diverse topics, scale |
| Full TOC (titles only) | Implicit in LATTICE | Untested in PageIndex |

**How this addresses Problem 1 (doc-selection shallowness).** The current first-top-level-node-summary signal is *unrepresentative by construction* — the diagnostic confirms this exactly: the Faculty Handbook's first node summary describes the Ann Arbor Campus/Mission page only. The official Doc Search by Description tutorial fixes this by prompting an LLM to write a one-sentence description *from the whole tree structure*, then routing on those descriptions. The cost is one extra LLM call at index time per document (a one-time offline cost).

For 3–10 documents at thesis scale, an LLM-as-router over LLM-generated descriptions is the right choice on three grounds:
1. **Cost.** ~10 doc descriptions of ~30 tokens each plus query = ~500 input tokens per routing call. Cheaper than the current first-node-summary scheme if first-node summaries are long.
2. **Faithfulness.** Description is computed from the whole tree, so it sees the ORSP and international-initiatives content that the FH's page-1 summary misses.
3. **No paradigm break.** Stays vectorless.

**When this stops working.** RouterRetriever's MoE-embedding routing is shown to outperform LLM routing only over many expert corpora; for 3–10 docs the LLM-router pattern dominates on cost-quality. Above ~100 docs (LATTICE/RAGRouter-Bench territory), embedding pre-filters become necessary.

**Caveat.** PageIndex's "Doc Search by Description" page explicitly warns it "works best with a small number of documents." The thesis target of 10 is in scope.

## Q4 — Tree-construction granularity: principled guidance?

**RAPTOR's choices and ablations.** Sarthi et al. (ICLR 2024) use fixed 100-token leaf chunks, GMM clustering on UMAP-reduced SBERT embeddings, and stop at a tree height where further clustering yields ≤1 cluster. Appendix B contains an ablation on the *clustering mechanism* (GMM vs. recency-based clustering), not on chunk size; the 100-token chunk size is stated in Section 3 without a systematic sweep. The Stanford CS224N project "Expanding Horizons in RAPTOR" (Stanford CS224N final reports, 2024) notes: "One notable issue is the tendency to produce relatively flat tree structures, which may not adequately represent the complexity of the information within large documents" — directly echoing the 185-flat-nodes Faculty Handbook problem.

A 2025 follow-up by Yang et al. (Frontiers in Computer Science, Oct 2025, doi:10.3389/fcomp.2025.1710121) proposes replacing GMM with **layer-aware Leiden community detection** to dynamically tune clustering granularity per depth. This is the only published systematic study of the granularity problem.

**PageIndex-specific guidance.** None. The `max_page_num_each_node` (default 10) and `max_token_num_each_node` (default 20000) parameters are defined in `run_pageindex.py` with no ablation in the README, blog, or any GitHub issue. The behavior is mechanical: when a node exceeds both thresholds, it is recursively reprocessed via `process_no_toc` mode (DeepWiki page 2.2-document-processing-flow, citing `pageindex/page_index.py`: "This recursive processing ensures that even very large documents (e.g., 500+ page technical manuals) are broken down into manageable hierarchical chunks"). No tuning guidance has been published by VectifyAI.

**What changes if we make the Faculty Handbook tree coarser.** Mechanically, larger `max_page_num_each_node` (say 25 instead of 10) would reduce node count from 365 → ~150 by stopping subdivision earlier. On the one-shot tree-walk pattern this reduces prompt size and latency proportionally; on a per-level descent it reduces depth × branching. The cost is coarser retrieval granularity — the retrieved "node" may contain a 25-page section, expanding downstream answer-LLM context.

**How this addresses Problem 4.** The unprincipled-granularity diagnosis is correct: there is no published RAPTOR-style or PageIndex-style ablation of node-count effects. The thesis itself can contribute a small ablation (node count × latency × answer F1 over the 4-query suite, varying `max_page_num_each_node` ∈ {5, 10, 25, 50}) — this would be a genuine contribution.

**Caveat.** A flat 185-top-level-node tree on a 145-page handbook is a symptom of PageIndex's TOC-detection falling back to per-section parsing without aggregation. Inspecting whether the FH PDF has a usable TOC may dominate any parameter tuning.

## Q5 — Cross-document synthesis in tree/vectorless retrieval

**Published patterns.**
- **Naive concat (current).** Per-doc top-K, concatenate, send to answer LLM. Used as baseline in MemWalker, RAPTOR.
- **Map-reduce over per-doc answers (Microsoft GraphRAG global search).** Each community/document is processed independently to produce a partial answer with importance score; partial answers are aggregated in a reduce step. Verbatim from microsoft.github.io/graphrag/query/global_search/: "At the map step, community reports are segmented into text chunks of pre-defined size. Each text chunk is then used to produce an intermediate response containing a list of points, each of which is accompanied by a numerical rating indicating the importance of the point. At the reduce step, a filtered set of the most important points from the intermediate responses are aggregated and used as the context to generate the final response." (Edge et al., arXiv 2404.16130, 2024.) Resource-intensive but the canonical pattern for corpus-wide synthesis.
- **DRIFT search** (Microsoft Research blog, "Introducing DRIFT Search," Oct 2024): combines global community-level retrieval with local entity-neighborhood drill-down; a hybrid of map-reduce + local.
- **Sub-agent per document** (SPD-RAG, arXiv 2603.08329 — preprint, treat with caution): a coordinator dispatches one agent per document, then a synthesizer reduces; reports superlinear coordinator overhead growth.
- **LLM×MapReduce** (Zhou et al., 2025, cited in SPD-RAG): formalizes inter-chunk dependency and inter-chunk conflict in map-reduce over long contexts.
- **Cross-tree reasoning** (LATTICE, Oct 2025; PageIndex File System, May 2026 marketing): single hierarchy over the corpus.

**Does map-reduce stay vectorless?** Yes — the GraphRAG global-search algorithm uses LLM-generated community summaries as context and aggregates LLM outputs; embeddings are used for entity extraction during indexing but not for the global-search retrieval path. Adapting it to PageIndex: at query time, run tree-walk on each routed doc independently, ask each to produce a candidate answer + importance score, then have a reducer LLM synthesize. This is **vectorless** if the doc-routing step is also vectorless (i.e., LLM-by-description, not Doc Search by Semantics).

**How this addresses Problem 3.** Naive concat is paradigm-acceptable for the thesis. Map-reduce is the rigorous upgrade and stays vectorless if implemented with the description-router; it is the single most defensible thesis upgrade for Q3-style cross-doc synthesis queries.

**Caveat.** Microsoft notes global search is "resource intensive" and DRIFT was introduced explicitly because naive map-reduce is wasteful when most communities are irrelevant.

## Q6 — Academic standing of vectorless/reasoning-based retrieval

**Is PageIndex peer-reviewed?** No. The framework is published only on GitHub (VectifyAI/PageIndex, MIT licensed, 30.8k stars), VectifyAI's company blog (pageindex.ai/blog), the docs site (docs.pageindex.ai), and one tech-press piece (VentureBeat, "This tree search framework hits 98.7%…", 2025). There is no arXiv paper, no conference publication, no peer-reviewed venue. The framework's intellectual ancestry is given as "inspired by AlphaGo" in the README.

**Closest peer-reviewed equivalents.**
- **RAPTOR** (Sarthi, Abdullah, Tuli, Khanna, Goldie, Manning; ICLR 2024, arXiv 2401.18059) — tree-organized retrieval (but embedding-based, so not strictly vectorless).
- **ReadAgent** (Lee, Chen, Furuta, Canny, Fischer; ICML 2024, arXiv 2402.09727) — gist memory and look-up, vectorless.
- **GraphReader** (Li et al., EMNLP Findings 2024, arXiv 2406.14550) — graph variant.
- **MemWalker** (Chen, Pasunuru, Weston, Celikyilmaz; arXiv 2310.05029, 8 Oct 2023) — the closest direct precursor: builds a summary tree of a long document and navigates it with an LLM agent. **Note: arXiv preprint only; no evidence of peer-reviewed acceptance found in OpenReview or proceedings.**
- **LATTICE** (Gupta et al., arXiv 2510.13217, 2025) — recent, not yet peer-reviewed.

**Independent evaluations of PageIndex.** Limited. The Tao An piece "The Hidden Cost of 98% Accuracy" (Medium, April 2025) is a critical analysis flagging the absence of latency/throughput/cost numbers from VectifyAI's evaluation. Several Medium/Towards-AI walkthroughs (Vishal Mysore, Shubham Vedi, Rishabh Tripathi 2026) reimplement and use PageIndex but do not constitute peer review. **No reproduction of 98.7% on FinanceBench by an independent group has been published.** VectifyAI's own evaluation code (VectifyAI/Mafin2.5-FinanceBench) is on GitHub; the system tested is Mafin 2.5 (not the bare open-source PageIndex), and the comparison numbers for "traditional vector RAG ~30–50%" are from VectifyAI's own bar chart with no third-party reproduction.

**Caveat for the thesis.** Cite PageIndex as a *system* (VectifyAI 2025–2026, GitHub), cite RAPTOR and ReadAgent as the *peer-reviewed equivalents the paradigm comparison rests on*, MemWalker as the closest preprint precursor, and flag the 98.7% number as vendor-self-reported and unreplicated.

## Q7 — Concrete recommendation for the thesis

**Per-problem classification.**

| Problem | Verdict | Fix | Cost |
|---|---|---|---|
| **P1 — Doc-selection shallowness** | **Engineering-fixable.** | Replace first-top-level-node-summary with VectifyAI's official "Doc Search by Description" pattern: generate one LLM-written sentence per document from its tree, route by querying an LLM with the {doc_id, doc_name, doc_description} list. | ~1 hour of code; ~10 extra index-time LLM calls (one per doc, one-time). Stays vectorless. |
| **P2 — Tree-walk latency** | **Mixed: paradigm-inherent (10–50× tax vs. vector RAG) + engineering-fixable (one-shot whole-tree vs. iterative descent).** | (a) Confirm whether the current implementation is iterative descent; if so, switch to PageIndex's official one-shot LLM tree-search prompt (docs.pageindex.ai/tutorials/tree-search/llm), expected 10–30s on 185-node tree vs. observed 100s. (b) Document the residual latency as a paradigm-level cost finding (cite Tao An 2025; VectifyAI's own admission "Tree search prioritizes accuracy over speed"). Do **not** adopt collapsed-tree retrieval or hybrid value-function search — both reintroduce embeddings and compromise the comparison. | (a) ~3 hours: rewrite tree-walk loop. (b) Free — it's a written thesis finding. |
| **P3 — No native cross-document reasoning** | **Paradigm-inherent for OSS PageIndex; engineering-fixable via map-reduce.** | Keep naive concat as the baseline; add a map-reduce variant (per-doc partial answer + reducer LLM) modeled on Microsoft GraphRAG global search. Stays vectorless if the router (P1) is description-based. Report both variants in the thesis. | ~6 hours: implement map-reduce pipeline + add 1 LLM call per selected doc + 1 reducer call. |
| **P4 — Tree granularity unprincipled** | **Engineering-fixable + thesis contribution opportunity.** | Run an ablation: `max_page_num_each_node` ∈ {5, 10, 25, 50} × node count × tree-walk latency × answer F1 on the 4-query suite (or expanded to 10 docs). VectifyAI's own ablation is absent; the thesis would publish the first one. Cite Yang et al. 2025 (Frontiers Comp Sci) as the only related ablation. | ~1 day: 4 reindexes × 10 docs + reruns. |

**(a) Doc routing — TOC titles vs. doc-catalog vs. embedding pre-filter.**
At 3–10 docs, **LLM-generated doc descriptions** is the right choice. Rationale: (1) preserves vectorless purity; (2) is VectifyAI's own recommended pattern at this scale; (3) the routing LLM sees a coherent one-sentence summary of *the whole document* rather than its first page, which directly fixes the Q2/Q4 misrouting. Full-TOC-titles is an alternative worth trying but the description-pattern is cheaper at query time (1 sentence × N docs vs. N TOC-title lists × M sections). Embedding pre-filter (à la RouterRetriever, RAGRouter) only earns its complexity above ~100 docs.

**(b) Latency — accept-and-document vs. parallelize vs. coarsen vs. collapsed-tree.**
The right answer is *all of the above except collapsed-tree*:
- **Accept-and-document** the residual 5–30s per query as a paradigm-level cost. This is a *thesis finding*, not a bug. Cite VectifyAI's own admission and Tao An 2025.
- **Switch to one-shot whole-tree LLM call** (PageIndex official pattern) — likely eliminates the 100s outlier on Faculty Handbook.
- **Parallelize multi-tree walks** across documents — embarrassingly parallel; map-reduce already implies this.
- **Coarser trees** via P4 ablation — already on the agenda.
- **Reject collapsed-tree / hybrid value-function retrieval** for the thesis: both reintroduce embeddings and would silently transform PageIndex into RAPTOR or PageIndex-Hybrid, breaking the paradigm comparison. Note them in the discussion as the latency-purity tradeoff.

**(c) Cross-doc synthesis — naive concat vs. map-reduce.**
**Map-reduce, modeled on Microsoft GraphRAG global search** (Edge et al., 2024). It stays vectorless provided the router stays vectorless (LLM-by-description from P1). Naive concat should remain as the *baseline* so the thesis can publish a delta. The map-reduce variant directly addresses Q3 (compliance for research integrity AND export controls) and Q4 (conditions for sharing — academic-freedom vs. export restrictions): each doc produces a partial answer, the reducer synthesizes the conflict.

**(d) Tree granularity.**
Run the {5, 10, 25, 50} ablation. Cite Yang et al. (Frontiers Comp Sci 2025, doi:10.3389/fcomp.2025.1710121) as the only related work and the Stanford CS224N project's observation that RAPTOR produces "relatively flat tree structures." This is a publishable mini-contribution.

## Synthesis

**Per-problem one-line verdicts.**
- **P1 (Doc-selection shallowness): engineering-fixable.** Replace first-node-summary with VectifyAI's official "Doc Search by Description" pattern (docs.pageindex.ai/tutorials/doc-search/description).
- **P2 (Tree-walk latency): split verdict.** Paradigm-inherent 10–50× tax over vector RAG (VectifyAI 2026 docs: "Tree search prioritizes accuracy over speed"; Tao An, Medium, 2025) is a written finding. The 100s outlier is engineering-fixable by switching to the one-shot tree-walk pattern (docs.pageindex.ai/tutorials/tree-search/llm).
- **P3 (No native cross-document reasoning): paradigm-inherent in open-source PageIndex** (VectifyAI/PageIndex README: "Multi-Document Search" listed as a future tutorial, May 2026); **engineering-fixable** via Microsoft GraphRAG-style map-reduce (Edge et al., arXiv 2404.16130, 2024) without breaking vectorlessness.
- **P4 (Tree granularity unprincipled): engineering-fixable + thesis contribution.** No PageIndex ablation exists; RAPTOR's clustering-mechanism ablation (Sarthi et al., ICLR 2024, Appendix B) addresses clustering choices not chunk size, and the layer-aware Leiden study (Yang et al., Frontiers Comp Sci 2025) is the only related granularity work.

**Single most relevant paper/system for doc routing at this scale.**
VectifyAI's own **"Doc Search by Description"** tutorial (docs.pageindex.ai/tutorials/doc-search/description, last updated March 30, 2026). It is the SOTA pattern for vectorless LLM-as-router over 3–10 long documents — exactly the thesis scale — and is the only routing pattern whose recommendation is published by the system's own authors. Cite alongside RouterRetriever (Lee, Soldaini, Cohan, Seo, Lo, AAAI 2025) for the broader routing literature.

**Blunt answer.** "One tree per doc + first-summary LLM router + sequential tree-walk" is:
- **Not embarrassing on the tree-per-doc choice** — it is the dominant pattern in 2023–2024 published vectorless work (MemWalker, ReadAgent, PageIndex itself). Corpus-level trees are a 2025 innovation (LATTICE; PageIndex File System) and still mostly proprietary or unreleased.
- **Behind SOTA on the routing signal** — using only the first top-level node's summary is strictly worse than VectifyAI's own three published patterns. This is the most clearly fixable problem and is the right place to spend implementation budget.
- **Possibly behind SOTA on the tree-walk implementation** — the documented one-shot pattern is faster than per-level descent for the FH tree. The 100s on Faculty Handbook is the diagnostic signature of an implementation mismatch, not a paradigm law. Once corrected, the residual 5–30s latency is the real, defensible paradigm finding.

The thesis is well-positioned. The single highest-leverage change is the doc-routing fix (P1), which costs almost nothing and resolves the only diagnostic failures (Q2, Q4 misrouting). The second-highest-leverage change is map-reduce cross-doc synthesis (P3), which is principled, vectorless, and publishable. P2 and P4 are best handled as thesis findings + a small ablation rather than as engineering work.

## Recommendations

**Staged plan, in priority order.**

1. **Implement Doc Search by Description (P1) — Week 1.** One LLM call per cached tree to generate a one-sentence description; replace Step A's first-top-level-summary input with the description list. Rerun the 4-query suite. *Threshold to revisit:* if Q2 or Q4 still misroute, escalate to full-TOC-titles as the routing signal or to a vector DocScore (with disclosure that purity is broken).
2. **Confirm and fix tree-walk pattern (P2 engineering part) — Week 1.** Inspect the current tree-walk loop in the thesis stack. If iterative-descent, refactor to one-shot whole-tree LLM call (docs.pageindex.ai/tutorials/tree-search/llm). Rerun Q2. *Threshold:* if FH latency drops to <30s, document as fixed; if not, document as paradigm tax.
3. **Add map-reduce cross-doc synthesis (P3) — Week 2.** Per selected doc: run tree-walk, produce partial answer + importance. Reducer: synthesize. Run as a second condition alongside naive concat on Q3, Q4. *Threshold:* if map-reduce wins by ≥10% F1 with ≤2× latency, adopt as default.
4. **Granularity ablation (P4) — Week 3.** Re-index FH at `max_page_num_each_node` ∈ {5, 10, 25, 50}; measure node count, latency, F1.
5. **Document residual latency as paradigm finding (P2 written part) — Throughout.** Cite VectifyAI's own admission, Tao An 2025, RAPTOR collapsed-tree comparison (with disclosure that collapsed-tree breaks vectorlessness). This is the strongest empirical contribution of the thesis on the cost side of the paradigm tradeoff.

**Hard "don't do" list.**
- Do **not** adopt RAPTOR collapsed-tree retrieval or PageIndex Hybrid Tree Search to fix latency — both reintroduce embeddings and silently convert PageIndex into a hybrid; the paradigm comparison collapses.
- Do **not** adopt Doc Search by Semantics (DocScore) as the multi-doc router — VectifyAI lists it but it breaks vectorlessness at the routing layer.
- Do **not** report the 98.7% FinanceBench number without flagging it as vendor-reported and unreplicated.

## Caveats

- VectifyAI is the sole publisher of PageIndex's existence. The 98.7% FinanceBench claim is reproduced only in VectifyAI's own Mafin2.5-FinanceBench GitHub repo, with no independent replication. Treat all VectifyAI marketing claims (including the "PageIndex File System") as vendor copy.
- MemWalker, LATTICE, SPD-RAG, and several other cited systems are arXiv preprints, not peer-reviewed. Use with caution; flag in the bibliography.
- PageIndex's public open-source tree-walk algorithm is *not* fully documented in the README; the most authoritative public statement of the one-shot pattern is in the LLM Tree Search tutorial (docs.pageindex.ai) and DeepWiki's indexed source. The discrepancy between this and the user's diagnostic ("VectifyAI tree-walk does sequential LLM calls") is significant and may itself be an implementation question worth a direct issue/Q to the VectifyAI Discord.
- The thesis's existing diagnostic that "the first top-level node's summary is unrepresentative" is correct and well-supported by the 185-node Faculty Handbook example. This is a real bug, not a paradigm limitation.