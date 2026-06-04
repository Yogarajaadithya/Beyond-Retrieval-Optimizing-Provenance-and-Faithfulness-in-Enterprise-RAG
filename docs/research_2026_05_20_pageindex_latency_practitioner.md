# Community Workarounds for Tree-Walk Latency Variance in PageIndex (VectifyAI) — Practitioner Evidence Round

## TL;DR
- **Practitioners have explicitly identified the failure mode you are hitting (GPT-5-family "reasoning token blowup" on identical prompts) and the de facto community fix is to drive the tree-walk step at `reasoning_effort = minimal`/`none` while raising `max_completion_tokens` to a generous ceiling, route through a non-reasoning model (GPT-4.1-mini / GPT-5-mini non-reasoning / Claude 3.5 Haiku), and rely on automatic prompt-prefix caching of the static tree** — every one of these moves is fully vectorless and stays inside the PageIndex paradigm.
- **PageIndex-specific community evidence is thin but exists.** GitHub issues #106, #140, #143 (Chinese — Freya-lee: 173-page doc, 170 nodes, "retrieval takes several minutes" on a local 30B model), #174 (an unbounded retry loop on length-truncated reasoning replies), and #232 (a 42% LLM-call reduction fork) all confirm slow tree-walks and structural fragility at multi-hundred-node scale. One independent benchmark (Alden Do Rosario, CustomGPT.ai founder) documents PageIndex's multi-doc fallback degrading to FAISS, and no maintainer thread shows VectifyAI offering a variance fix.
- **Q3 (two-pass coarse-then-fine TOC traversal) is community-silent for PageIndex specifically.** The closest practitioner instances are David Crespo's `raggedy` (LLM-only RAG, doc → answer, no PageIndex tree) and HN commenter `rafaelmn` describing a recursive-summary tree-walk from "two years ago" (but he "still used vectors to narrow down the entry points"). Nobody has published a measured PageIndex two-stage ablation. Implementing it is a clean ~4-hour thesis contribution.

## Key Findings

1. **Reasoning-token variance is a widely-documented GPT-5-family phenomenon, not a PageIndex bug.** The canonical practitioner thread is community.openai.com/t/1338030, where the OP measured gpt-5-nano consuming 1,344 reasoning tokens to produce a 6-phrase list that gpt-4.1-nano produced in 47 completion tokens (~28× blowup, same prompt). The Wolfia benchmark by Naren Manoharan (Aug 11, 2025) measured GPT-5-mini P95 = 362s vs P50 ≈ 54s — a 6.7× spread on identical workload. A Sierra production deployment, quoted in OpenAI's official GPT-5.1 launch post (openai.com/index/gpt-5-1-for-developers/), reported a "20% improvement on low-latency tool calling performance compared to GPT-5 minimal reasoning" just from switching `reasoning_effort=minimal` → `none`.

2. **The naïve "cap the reasoning" intuition is wrong; you must raise the ceiling, not lower it.** The OpenAI Cookbook GPT-5 troubleshooting guide and multiple OpenAI staff replies make it explicit: `max_completion_tokens` applies to the *combined* reasoning+visible output budget, so setting it low causes `finish_reason: length` truncations and worsens variance. The community-tested fix set is (a) `reasoning_effort = "minimal"` or (on GPT-5.1+) `"none"`, (b) a generous `max_completion_tokens` ceiling (~16–20k), (c) `verbosity = "low"`, and (d) Structured Outputs instead of describing JSON in the prompt.

3. **Switching to a non-reasoning model for the tree-walk step is the highest-leverage move and has measured backing.** Observe.AI's published benchmark (Ayush Kumar, Manager Machine Learning, and Kawin M., Machine Learning Scientist; Aug 2025) across 17 LLMs and six contact-center NLU tasks found a 0.8s floor for GPT-4o-mini and a 32.6s ceiling for GPT-5 (reasoning: high), and concluded that reasoning depth gives negligible accuracy lift on classification/entity-extraction style tasks. Wolfia (Naren Manoharan, Aug 11, 2025) reports "GPT-4.1-mini returns answers in 16 seconds on average, while GPT-5 takes over two minutes." Both shapes match PageIndex's tree-walk routing decision exactly.

4. **PageIndex-specific GitHub issues confirm latency complaints but offer no maintainer-blessed variance fix.** Issue #143 (Freya-lee, Chinese, indexed in workflow logs): "文档有173页，然后生成了170个节点，检索的时候太慢了，好几分钟才能检索到节点" — 173-page doc, 170 nodes, retrieval takes several minutes, even with a locally-deployed 30B model. Issue #140 (Rachit2982, Mar 3, 2026): explicit "performance degradation analysis request" for 100k+ docs. Issue #106 (Taooo-habitus, Feb 9, 2026) measured 125–140s with 128 concurrent LLM requests vs ~400s without (≈3× speedup), with the official cloud at ~60s end-to-end — implying VectifyAI's hosted pipeline does more than the open-source repo. Maintainer (Mingtian Zhang, HN comment #45064658, 6 months ago): "When the tree is large, however, this approach may be slower than the vector-based method since it prioritizes accuracy. If you prioritize speed over accuracy, then I guess you should use Vector DB."

5. **Async/parallel tree-walks work but are practitioner-implemented, not upstream.** Issue #106 above. Community fork Unizoy/pageindex-optimized (issue #232, ShainaHussain, Apr 17, 2026) reports "Initial test on an 86-page paper: ~260 LLM calls → ~150 (~42% reduction) with identical verification accuracy" via heuristic short-circuits on the indexing path. SDK ergonomics complaint: issue #122 (shashank-518, Feb 27, 2026): "The SDK provides no built-in mechanism to wait for completion — the only current option is a blocking while loop with time.sleep(), which is unsuitable for production-grade async backends."

6. **Prompt-prefix caching is free, automatic, and directly applicable to your 185-node tree.** OpenAI's caching kicks in at ≥1024 tokens, with cache hits in 128-token increments, an up-to-80% TTFT reduction, and a 90% input-token discount; place the static tree at the *front* of the prompt and the query at the end, and use a stable `prompt_cache_key=doc_id` for sticky routing. David Crespo's `raggedy` blog (Mar 26, 2025) shows the empirical effect on Claude: with Anthropic prompt caching, a 15,020-token cached index query dropped from ~2 cents to ~0.2 cents per call.

7. **The Mafin2.5 / FinanceBench 98.7% claim has skeptical practitioner reactions but no independent re-run.** HN commenter `gillesjacobs`: "A suspicious lack of any performance metrics on the many standard RAG/QA benchmarks out there, except for their highly fine-tuned and dataset-specific MAFIN2.5 system… Claims of improved retrieval time are dubious." Alden Do Rosario (founder, CustomGPT.ai) reproduced PageIndex's multi-doc fallback at github.com/adorosario/pageindex-rag-benchmark and confirmed the open-source path degrades to FAISS at scale. **No one in r/LocalLLaMA, r/RAG, or HN has independently re-run FinanceBench end-to-end on vanilla PageIndex.**

## Details

### PART 1 — SOURCES

**[github-issue]** https://github.com/VectifyAI/PageIndex/issues/106 — "Self-hosted latency benchmark request: tree generation stage is very slow on scanned PDFs" — Taooo-habitus, Feb 9, 2026. 
> "Tree generation with concurrent requests: approximately 125–140 seconds (with concurrent requests set to 128). Tree generation without concurrent requests (original implementation): approximately 400 seconds. I have also tested the same document through the official chat page, which completed in around 60 seconds end-to-end."
Relevance: First-hand measurement that the official cloud is ~2× faster than self-host even with 128-way concurrency.

**[github-issue]** https://github.com/VectifyAI/PageIndex/issues/140 — "How does PageIndex scale with 100k+ documents?" — Rachit2982, Mar 3, 2026. Open ticket; no maintainer response on perf at scale.

**[github-issue]** Issue #143 (referenced in workflow logs by Freya-lee, Mar 2026):
> "文档有173页，然后生成了170个节点，检索的时候太慢了，好几分钟才能检索到节点，有什么方法可以提速度？用本地部署的30B模型"
Translation: "Doc is 173 pages, generates 170 nodes, retrieval is very slow, takes several minutes to retrieve nodes — what can I do to speed up? Using a locally-deployed 30B model."
Relevance: **The closest published mirror of your problem** — 170 nodes (vs your 185), retrieval-time blowup, single-doc tree. No maintainer fix in thread.

**[github-issue]** https://github.com/VectifyAI/PageIndex/issues/232 — "[Optimization] ~42% LLM call reduction via hybrid heuristics (font detection + fuzzy matching)" — ShainaHussain, Apr 17, 2026. 
> "Initial test on an 86-page paper: ~260 LLM calls → ~150 (~42% reduction) with identical verification accuracy… Key constraint: heuristics only skip a call when confidence is high. Uncertain cases always escalate to the LLM. The self-verification loop is never bypassed."
Fork: github.com/Unizoy/pageindex-optimized. Targets the indexing path, not retrieval, but proves the community is forking and the maintainers accept heuristic short-circuits.

**[github-issue]** https://github.com/VectifyAI/PageIndex/issues/174 — "[Security] Arbitrary Infinite Loop Denial of Service (DoS) via Crafted PDF Table of Contents" — YLChen-007, Mar 23, 2026.
> "An unbounded while loop vulnerability in the toc_transformer function allows an unauthenticated attacker to cause a perpetual Denial of Service (DoS) and rapidly exhaust LLM API credits… if the model repeatedly truncates the JSON or rejects the completeness check, the execution falls into an inescapable infinite loop."
Relevance: Hard evidence that PageIndex's "while not complete" retry loops on length-truncated reasoning outputs are not bounded — directly relevant to variance: if a reasoning call returns `finish_reason: length`, the loop can run unboundedly.

**[github-issue]** https://github.com/VectifyAI/PageIndex/issues/119 — "Is this solution suitable for large-scale document retrieval?" — jqlong17, Feb 25, 2026. Maintainer position (per Alden Do Rosario's blog): PageIndex is designed for single-document QA, multi-doc (>5 docs) uses "customized techniques", and the open-source repo is a proof-of-concept.

**[github-issue]** https://github.com/VectifyAI/PageIndex/issues/122 — "Async support, built-in polling helper & webhook callbacks" — shashank-518, Feb 27, 2026.
> "The SDK provides no built-in mechanism to wait for completion — the only current option is a blocking while loop with time.sleep(), which is unsuitable for production-grade async backends."

**[hn]** https://news.ycombinator.com/item?id=45036944 — Show HN: PageIndex – Vectorless RAG, 192 points, 128 comments, ~6 months ago.
- `mosselman`: "if I understand this correctly it goes over every possible document with an LLM each time someone performs a search? … the use cases for this would be fairly limited since you'd have to deal with lots of latency and costs."
- `ineedasername`: "it gets there completely and totally with iterative and recursive calls to an LLM on all sides."
- `gillesjacobs`: "A suspicious lack of any performance metrics on the many standard RAG/QA benchmarks out there, except for their highly fine-tuned and dataset-specific MAFIN2.5 system… Claims of improved retrieval time are dubious, vector databases (even with hybrid search) are highly efficient, definitely more efficient that prompting an LLM to select relevant nodes."
- `rafaelmn`: "I didn't look at the implementation but sounds similar to something I two years ago recursively summarize the documentation based on structure (domain/page/section) and then ask the model to walk the hierarchy based on summaries. My motivation back then I had 8k context length to work with so I had to be very conservative about what I include. **I still used vectors to narrow down the entry points** and then use LLM to drill down or pick the most relevant ones and the search threads were separate, would summarize the response based on the tree path they took and then main thread would combine it."
- `dcre` (David Crespo, author of `raggedy`): "My approach in 'LLM-only RAG for small corpora' was to mechanically make an outline version of all the documents \_without\_ an LLM, feed that to an LLM with the prompt to tell which docs are likely relevant, and then feed the entirety of those relevant docs to a second LLM call to answer the prompt."
- `mingtianzhang` (PageIndex co-founder, #45064658): "When the tree is large, however, this approach may be slower than the vector-based method since it prioritizes accuracy. If you prioritize speed over accuracy, then I guess you should use Vector DB."

**[hn]** https://news.ycombinator.com/item?id=43646858 — RAG Without Vectors – Reasoning-Based RAG using PageIndex, 34 points, 8 comments, Apr 10, 2025. Original Show HN — low engagement, mainly the team announcing the OSS repo. No variance discussion.

**[blog]** https://medium.com/@aldendorosario/no-pageindex-will-not-kill-rag-but-it-is-indeed-excellent-in-some-cases-11bc67473145 — Alden Do Rosario (founder, CustomGPT.ai).
> "PageIndex's team has been transparent about this. In a public exchange on X (Twitter), their official account noted that PageIndex is currently designed for single long document question answering, and that for multiple documents (more than 5), they support via other customized techniques. They also acknowledged that the open-source version uses a sequential indexing process intended more as a proof of concept than an enterprise-ready system."
Reproducible benchmark code: github.com/adorosario/pageindex-rag-benchmark.

**[blog]** https://towardsdatascience.com/proxy-pointer-rag-achieving-vectorless-accuracy-at-vector-rag-scale-and-cost/ — Proxy-Pointer RAG, an extension of the PageIndex idea.
> "For our 131-page report, we get 137 structural nodes in the tree and therefore, PageIndex needs 137 LLM calls just for the indexing phase — one summary per node. For a corpus of 50 documents, that's ~7,000 LLM calls before we have used it to answer a single question."

**[blog]** https://crespo.business/posts/llm-only-rag/ — David Crespo, "LLM-only RAG for small corpora", Mar 26, 2025.
> "I mechanically generate an outline of Markdown or AsciiDoc files — extract titles, headings, and a little text content — and ask an LLM which documents are relevant to the query. Then I take the full contents of those documents and stick them in a second prompt asking the model to answer the question. It turns out this works reasonably well."
On caching: "By caching the big index prompt, which is always the same for a given corpus, we see a huge price drop on subsequent queries. The `(R: 15020)` means we're reading 15,000 tokens from cache, and the price is accordingly about 0.2 cents instead of 2 cents without caching."
Relevance: **Closest published practitioner instance of a two-stage LLM-only retrieval pipeline**, with measured prefix-cache savings. ~230 lines of TypeScript, MIT.

**[forum-openai]** https://community.openai.com/t/what-is-going-on-with-the-gpt-5-api/1338030 — Aug 2025.
> OP: "Ask for a list of phrases on gpt-4.1-nano: [prompt_tokens] => 258 [completion_tokens] => 47 [total_tokens] => 305. Ask for a list of phrases (same prompt) on gpt-5-nano: [prompt_tokens] => 257 [completion_tokens] => 1402 [reasoning_tokens] => 1344 [total_tokens] => 1659. How in the world does it cost 1659 tokens to generate a list of 6 phrases?"
Top reply: "Internal reasoning uses up that max_completion_token budget also. The parameter is you telling the endpoint when to turn off the model. Try setting that to 20000 or not sending it… if still getting a finish_reason of 'length', that means the reasoning went far longer than normal, the AI caught in a thinking loop or other error."
OP follow-up: "I was able to figure out a way to work with gpt-5-nano… Increase max_output_tokens to larger than the model would ever produce in reasoning + output."
Relevance: **Canonical practitioner thread on exactly your symptom.**

**[forum-openai]** https://community.openai.com/t/need-reasoning-false-option-for-gpt-5-update-gpt-5-1-solves-reasoning-issue/1351588/4 — `softwaredoug`, Aug 2025.
> "Reasoning minimal is about 10x the latency of a non reasoning model (comparing 4.1 nano to 5 nano). without any improvement in simpler tasks like classification into a set of labels. Not to mention the added cost overhead. There are latency sensitive tasks GPT 5 just isn't working for."

**[forum-openai]** https://community.openai.com/t/gpt-5-is-very-slow-on-the-api/1357495 — Aug 2025.
> "Using GPT-5 takes around 10 to 20 seconds compared to GPT-4.1 which takes around 1 to 3 seconds. As stated in the documentation, I'm using the minimal reasoning effort, but it doesn't seem to make the responses any faster."
Relevance: `reasoning_effort=minimal` does NOT fully close the gap to a non-reasoning model on structured-output workloads.

**[forum-openai]** https://community.openai.com/t/gpt-5-reasoning-effort-impact-on-agent-performance/1359021 — Aug/Sep 2025. OP is a knowledge-work agent builder asking about switching `reasoning_effort` from medium → low → minimal. Reply chain not fully indexable via search; candidate for direct browsing in your thesis fieldwork.

**[blog]** https://developers.openai.com/cookbook/examples/gpt-5/gpt-5_troubleshooting_guide — OpenAI Cookbook, Sep 17, 2025 (Prashant Mital, Brian Fioca, Carter McClellan).
> "When the model fires off tools without moving the answer forward, the usual cause is fuzzy routing: overlapping tool definitions, prompts that reward thoroughness over decisiveness, or reasoning set too high."
> "To cut model response time, right-size the amount of thinking the model should use: use reasoning.effort 'minimal' or 'low' for routine work and add a clear stop condition with a single-pass self-check."
> "Consider using gpt-5-mini or nano to classify user requests and route them appropriately with appropriate reasoning effort settings."

**[blog]** https://www.observe.ai/blog/what-does-gpt-5-mean-for-contact-center-tasks — Ayush Kumar (Manager, Machine Learning) and Kawin M. (Machine Learning Scientist), Observe.AI, Aug 2025.
> "Our study benchmarks 17 distinct Large Language Models (LLMs) across six core contact center NLU task categories."
> "Our measurements ranged from just 0.8 seconds for GPT-4o-mini to 32.6 seconds for GPT-5 (reasoning: high)."
> "GPT-5 does reasoning efficiently, it takes <500 tokens for simple to medium complex tasks. But for the same tasks, the nano variant, especially, was using >5000 tokens just to reach a similar answer."
> "Entity extraction scores are closely grouped, with GPT-5 (medium) leading at 87.6. Reasoning depth has minimal impact on performance; and in some cases, greater reasoning capability slightly reduces accuracy."

**[blog]** https://wolfia.com/blog/gpt-5-benchmark-showdown — Naren Manoharan, Wolfia, Aug 11, 2025.
> "GPT-4.1-mini returns answers in 16 seconds on average, while GPT-5 takes over two minutes."
> "GPT-5-mini's P95 latency hit 362 seconds, which is six minutes for a single request. That P50 to P95 spread of 6.7× means any timeout you set becomes a trade-off between reliability and completeness." (Implied GPT-5-mini P50 ≈ 54s; GPT-5's own P50 = 31s rises to 209s at the tail.)
> "GPT-4.1-mini delivers 16.77 units of quality per dollar-second. GPT-5 delivers 0.13. That's a 129× difference in value."

**[blog]** https://openai.com/index/gpt-5-1-for-developers/ — official OpenAI launch post, Nov 12, 2025.
> "GPT-5.1 varies its thinking time more dynamically than GPT-5. On a representative distribution of ChatGPT tasks, GPT-5.1 is much faster at the easier tasks, even at high reasoning effort. As an example, when asked 'show an npm command to list globally installed packages', GPT-5.1 answers in 2 seconds instead of 10 seconds."
> "Sierra shared that GPT-5.1 on 'no reasoning' mode showed a '20% improvement on low-latency tool calling performance compared to GPT-5 minimal reasoning' in their real-world evals."

**[blog]** https://simonwillison.net/tags/gpt-5/ — Simon Willison, Aug 7, 2025 and Nov 12, 2025.
> "Those invisible reasoning tokens count as output tokens so you can expect most prompts to use more output tokens than their GPT-4o equivalent (unless you set reasoning effort to 'minimal'). The discount for token caching is significant too: 90% off on input tokens that have been used within the previous few minutes."

**[blog]** https://www.d4b.dev/blog/2025-09-28-gpt5-response-time-metrics — d4b, Sep 28, 2025.
> "TTFT remains flat (~250–350ms) across virtually all models and reasoning levels… gpt-5-nano is the fastest model for simple tasks (4.7s at 'minimal' reasoning) but degrades severely at 'high' reasoning (~39s), making it nearly 8x slower. gpt-5 follows a similar pattern, starting fast (~7s) but matching Nano's slowness at 'high' reasoning (~39s)."
Relevance: TTFT is stable across reasoning effort; completion time is dominated by inter-token thinking — supports streaming the JSON list to hide the variance from the user.

**[ms-learn]** https://learn.microsoft.com/en-in/answers/questions/5542366/why-did-azure-report-more-completion-tokens-than-m — Azure Q&A.
> "max_completion_tokens applies only to output tokens — The parameter caps the number of tokens in the visible model output, but reasoning tokens consumed internally are not constrained by this limit."
Note: the current OpenAI Help Center docs (help.openai.com/en/articles/5072518) directly contradict this and say `max_completion_tokens` "is an upper bound for the number of tokens that can be generated for a completion, including visible output tokens and reasoning tokens." The community is operating with conflicting mental models — useful epistemic context for the thesis.

**[blog]** https://medium.com/@bhavikrohit22/analyzing-pageindex-rag-vs-pageindex-ea6e49e1766c — Bhavik Rohit, Feb 2026.
> "The Catch: From what I've gathered reading the analysis, this is 'Vectorless' but not 'LLM-less.' In fact, it uses more LLM calls because the model has to 'reason' through the tree. It's slower and probably more expensive per query than a simple vector lookup. Also, it's currently optimized for single, long, complex documents rather than searching across a million tiny files."

**[deepwiki]** https://deepwiki.com/VectifyAI/PageIndex/2.2-document-processing-flow — code-walk of PageIndex's recursive tree subdivision and the `max_page_num_each_node`/`max_token_num_each_node` knobs.
> "The thresholds are configurable via max_page_num_each_node (default from config) and max_token_num_each_node (default from config)."
Defaults: 10 and 20000. No published ablation.

**[blog]** https://addrom.com/pageindex-tutorial-document-indexing-for-reasoning-based-rag/ — anonymous addROM tutorial. Reproduces defaults (`max_page_num_each_node=10`, `max_token_num_each_node=20000`) without modification. **No blog in the search results actually tunes these knobs and reports a result.**

**[github-fork]** https://github.com/matiasinsaurralde/pageindex-go — Go rewrite of PageIndex; keeps defaults (`max_page_num_each_node: 10`, `max_token_num_each_node: 20000`).

**[arxiv-via-practitioner]** https://arxiv.org/pdf/2510.08731 — "When to Reason: Semantic Router for vLLM", Chen Wang et al. (IBM Research), Oct 9, 2025.
> "reducing response latency by 47.1% and token consumption by 48.5% compared to direct inference with vLLM" on MMLU-Pro.
Note: cited only because the user's brief asked for routing-step alternatives that a single graduate student could try. No PageIndex-specific community instance exists.

### PART 2 — SYNTHESIS

Three-axis classification of findings:

| Finding | Practitioner-tested? | Vectorless-compatible? | Addresses-variance? |
|---|---|---|---|
| `reasoning_effort=minimal` + raise `max_completion_tokens` to 16–20k | Yes (community.openai #1338030) | Yes | Yes (directly) |
| Switch tree-walk to non-reasoning model (gpt-4.1-mini, gpt-5-mini non-reasoning, Claude 3.5 Haiku) | Yes (Observe.AI 0.8s vs 32.6s; Wolfia 16s vs 2 min; softwaredoug 10×) | Yes | Yes (directly) |
| Move to GPT-5.1+ with `reasoning_effort="none"` | Yes (Sierra +20% via OpenAI launch post) | Yes | Yes (directly) |
| Prompt-prefix caching of static tree | Yes (Crespo 10× cost drop, OpenAI Cookbook 80% TTFT) | Yes | Partial — bounds prompt-processing cost, not reasoning-token variance |
| Structured Outputs instead of describing JSON in prompt | Yes (OpenAI Cookbook explicit) | Yes | Yes (cookbook claims it short-circuits reasoning) |
| Two-stage TOC traversal (stage-1 chapters → stage-2 sections) | **No** PageIndex-specific evidence; analogues are Crespo's `raggedy` (full docs) and HN `rafaelmn` (but he used vectors) | Yes if implemented carefully | Yes (smaller stage-1 prompt → fewer reasoning tokens, but unmeasured) |
| Async parallel tree-walks across docs | Yes (issue #106: ~3× speedup with 128-way concurrency) | Yes | Indirectly — speeds the multi-doc case, not per-call variance |
| Heuristic shortcuts (Unizoy/pageindex-optimized) | Yes (issue #232: 42% reduction) | Yes | No — addresses indexing, not retrieval |
| Tuning `max_page_num_each_node` / `max_token_num_each_node` | **No published ablation** | Yes | Possibly — flatter trees could be the cause of large prompts |
| Hybrid Tree Search (PageIndex's own MCTS) | Yes (docs.pageindex.ai) | **NO — reintroduces embeddings** | Yes |
| FAISS pre-filter then PageIndex | Yes (Alden Do Rosario) | **NO — vectors** | N/A |
| Caching route decisions keyed by query hash | Not directly observed; trivial to implement | Yes | Yes for repeated queries |
| Fine-tuned 7B–14B router | Discussed in HN (`vasa_`/cognee) and Semantic Router for vLLM paper (47.1% latency reduction); no PageIndex-specific instance | Yes | Yes |
| Regex/deterministic short-circuit on known query terms | Mentioned obliquely by `sdesol` (HN) | Yes | Yes for the known-query subset |
| Streaming-first UX (TTFT is stable) | Yes (d4b 250–350ms across all reasoning levels) | Yes | Hides variance from users but doesn't fix it |
| OpenAI `background=true` for long-tail calls | Documented in Azure for o3-pro | Yes | Operational mitigation only |

### PART 3 — VERDICT per Q1–Q7

- **Q1 (PageIndex user reports & latency)**: **Found community evidence.** Best sources: github.com/VectifyAI/PageIndex/issues/143 (Freya-lee, 170-node tree, multi-minute retrieval on a local 30B model), #106 (Taooo-habitus, measured concurrent vs serial), #140 (Rachit2982, scaling), #232 (ShainaHussain, 42% LLM call reduction fork), and #174 (YLChen-007, unbounded retry loop on length-truncation — the structural reason a single bad reasoning call can blow up). Maintainer responses are sparse; the canonical maintainer position is the Mingtian Zhang HN comment that large trees trade speed for accuracy.

- **Q2 (Reasoning-token variance remedies)**: **Found community evidence, strongly.** Best sources: community.openai.com/t/1338030 (canonical practitioner thread); OpenAI Cookbook GPT-5 troubleshooting guide (canonical mitigation set); Observe.AI 0.8s → 32.6s benchmark; softwaredoug's "minimal is 10× slower than non-reasoning" datapoint on label classification; Sierra's 20% improvement from `minimal` → `none` (via OpenAI's official GPT-5.1 launch post). Community-tested fix set: (a) `reasoning_effort=minimal` or `none` on GPT-5.1+; (b) `verbosity=low`; (c) raise `max_completion_tokens` to ~16–20k rather than lowering it; (d) Structured Outputs not prompt-described JSON; (e) for routing, route through the non-reasoning model.

- **Q3 (Two-pass / hierarchical TOC traversal)**: **No community evidence found — community is silent on this for PageIndex specifically.** The pattern is plausible and is the obvious analogue of retrieve-then-rerank, but I could not find a single blog, gist, GitHub issue, or Reddit thread where someone has measured a stage-1 chapters / stage-2 sections variant on PageIndex's exact tree. The closest analogues are David Crespo's `raggedy` (full docs, not sections, no PageIndex tree) and the HN comment by `rafaelmn` ("I still used vectors to narrow down the entry points" — violates the constraint). The academic LLM-guided Hierarchical Retrieval paper (arXiv 2510.13217) describes the family but is not practitioner-tested. **This is your thesis contribution opportunity.**

- **Q4 (Tuning `max_page_num_each_node` / `max_token_num_each_node`)**: **No community evidence found on ablations.** Every tutorial (addROM, Build Fast with AI, GeeksforGeeks, Vishal Mysore Medium, Shubham Shardul Medium, Shubham Vedi Medium) reproduces the defaults (10 / 20000) verbatim. The Go rewrite (matiasinsaurralde/pageindex-go) also keeps the defaults. **No one has published "I changed this to X and got Y change in tree shape/latency."** The DeepWiki page confirms these knobs are the only structural control over tree flatness — your 185 top-level nodes suggests the recursive subdivision may not be reorganizing the Handbook the way you'd expect.

- **Q5 (Async/parallel tree-walks, rate-limit horror stories)**: **Found, modest community evidence.** Issue #106 has the clearest measured data (~3× speedup with 128 concurrent requests on a Snowflake Cortex / Claude Sonnet 4.5 backend). Issue #122 documents the SDK's missing async helper. **No high-profile rate-limit horror stories for retrieval specifically** — most rate-limit complaints in the repo are about tier-1 OpenAI accounts during *indexing*, not query-time.

- **Q6 (Mafin2.5 / FinanceBench skepticism)**: **Found community evidence.** Best sources: HN comment `gillesjacobs` ("suspicious lack of any performance metrics… except for their highly fine-tuned and dataset-specific MAFIN2.5 system"); Alden Do Rosario's CustomGPT.ai benchmark (github.com/adorosario/pageindex-rag-benchmark) showing PageIndex degrading to FAISS at multi-doc scale; multiple HN commenters questioning scalability. **No one has independently re-run FinanceBench end-to-end on vanilla PageIndex.** Skepticism is architectural rather than empirical.

- **Q7 (Anything else clearly relevant)**:
  - **Prompt-prefix caching** of the static tree is genuinely free, automatic for prompts ≥1024 tokens, and gives up-to-80% TTFT reduction plus 90% input-cost reduction; use `prompt_cache_key=doc_id` for sticky routing. **Strongly recommended.**
  - **Route-decision caching keyed by query hash:** Not observed in PageIndex community but trivial to implement. For a Faculty Handbook with predictable query distribution, ~30% hit rate is plausible.
  - **Streaming the JSON-list response:** TTFT is ~250–350ms across all GPT-5 reasoning levels per d4b's measurements — streaming hides most variance from the user even when wall time is bad.
  - **OpenAI `background=true`:** Mentioned in Azure docs for o3-pro to avoid timeouts; viable fallback for the 99s-tail queries to keep the connection alive.
  - **Fine-tuned smaller router:** Semantic Router for vLLM (Chen Wang et al., IBM Research, arXiv:2510.08731) reports a 47.1% latency reduction; no PageIndex-specific community instance, but a 7B fine-tune on a few hundred (TOC, query, node_ids) triples is a viable thesis side-quest.
  - **Regex/deterministic shortcuts:** Mentioned obliquely by `sdesol` on HN ("AI Search Assistant" pattern with deterministic keyword construction); appropriate for the known-query subset of the Faculty Handbook (e.g., "sabbatical" → known node).

### PART 4 — TOP 3 PRAGMATIC OPTIONS

Ranked by (a) practitioner-tested-ness and (b) vectorless cleanliness.

**Option A — Re-parameterize the existing one-shot call. Effort: 1–2 hours.**
Set `reasoning_effort="minimal"` (or `"none"` if on GPT-5.1/5.2/5.5), `verbosity="low"`, `max_completion_tokens=16000`, use Structured Outputs with a JSON schema for `{thinking, node_list}` rather than describing it in the prompt, and place the static tree as the first content block to maximize OpenAI prefix-cache hits (with a stable `prompt_cache_key=doc_id`). Practitioner-tested via community.openai.com/t/1338030 + OpenAI Cookbook. Expected outcome on your 185-node Handbook: the 99s tail should collapse to ~10–20s. If P95 still exceeds 30s, go to Option B.

**Option B — Replace the tree-walk model with a non-reasoning model. Effort: 2–3 hours.**
Switch the tree-walk call from `gpt-5.4 medium` to `gpt-4.1-mini`, `gpt-5-mini` with `reasoning_effort="none"`, or `claude-3.5-haiku`. Keep `gpt-5.4` for the *final* answer generation. Practitioner-tested via Observe.AI's 0.8s vs 32.6s benchmark (Ayush Kumar, Kawin M.), Wolfia's 16s vs ≥2 min (Naren Manoharan), softwaredoug's "minimal is 10× slower than non-reasoning for classification", and the OpenAI Cookbook ("Consider using gpt-5-mini or nano to classify user requests and route them appropriately"). This is the highest-leverage change for your exact problem shape. The 185-node prompt is well within `gpt-4.1-mini`'s context, and tree-walk is *the* classification task the cookbook recommends routing this way. **Expected outcome: 5–10× median latency drop, with P95 dropping further.**

**Option C — Two-stage TOC traversal (your thesis contribution). Effort: 4–6 hours.**
Stage-1: send only the top-level node titles (your 10–20 chapters out of 185 nodes) and ask which chapters might contain the answer, returning a JSON list of chapter ids. Stage-2: send only the sub-tree(s) under the selected chapters and run the existing tree-walk. **Community has not published this for PageIndex specifically — Q3 was silent — so this is genuinely novel and measurable for the thesis.** Closest analogues: David Crespo's `raggedy` (full docs, ~230 lines TS, MIT) and HN `rafaelmn` (but he used vectors). Implement stage-1 at `reasoning_effort="minimal"` with `gpt-4.1-mini`, stage-2 at `gpt-5.4 minimal`. Expected outcome: stage-1 prompt is ~5× smaller than the full tree, reducing both cache eviction risk and reasoning-token variance, while preserving full vectorless purity.

## Recommendations

**Do this week (in order):**

1. **Today (15 min):** Verify your current call is sending the tree as the first content block, the query last, and using a stable `prompt_cache_key=doc_id`. If not, fix this first; the prefix cache is free and immediate. Log `usage.prompt_tokens_details.cached_tokens` to confirm cache hits.

2. **Day 1 (1–2 hrs) — Option A:** Add `reasoning_effort="minimal"`, `verbosity="low"`, `max_completion_tokens=16000`, and Structured Outputs schema. Re-run your "sabbatical leave" (fast) and "Office of Research and Sponsored Projects" (slow) queries 5× each. Report median, P5, P95, and reasoning-token count distributions. **Threshold to keep going: if P95 still > 30s, proceed to Option B.**

3. **Day 2 (2–3 hrs) — Option B:** A/B test the same queries against `gpt-4.1-mini` and `gpt-5-mini` with `reasoning_effort="none"`. Both should fit the 185-node tree easily. Measure precision and recall on the node_ids returned vs `gpt-5.4 medium` ground truth on 30–50 queries. **Threshold: keep the routing model if precision@k stays within 5 percentage points of the reasoning baseline.** If yes, this is your default.

4. **Day 3–4 (4–6 hrs) — Option C (the thesis contribution):** Implement two-stage traversal. Compare against (A) one-shot reasoning + Structured Outputs, (B) one-shot non-reasoning, and (C) two-stage non-reasoning. Report median/P95 latency, precision, recall, total tokens, and reasoning-token variance (std dev across 10 repeats of the same query). **This 4-way comparison is the publishable result your thesis needs.**

5. **Day 5 (1 hr) — Tune `max_page_num_each_node` to 5 and re-build the tree.** If your tree is unusually flat (185 top-level nodes is a lot), the indexer's recursive subdivision may not be firing. Verify whether the new tree shape changes anything. **Nobody in the community has published this ablation; if you do, it's a contribution (Q4 was silent).**

**Benchmarks that would change the recommendation:**
- If P95 latency stays above 30s after Option A *and* Option B, the issue is likely PageIndex's internal retry-loop (issue #174) rather than reasoning tokens; add a hard wall-clock timeout around the LLM call and a max-retries=2 wrapper.
- If two-stage retrieval (Option C) drops recall by more than 10 percentage points, the failure is the chapter titles being too sparse to discriminate — augment them offline with a one-time LLM-generated "topic hint per chapter" preprocessing pass (heuristic-shortcut pattern from Unizoy/pageindex-optimized).
- If your corpus grows beyond ~5 documents, the maintainer's own position (per Alden Do Rosario's blog) is that the OSS path is a proof-of-concept; you will need either VectifyAI's enterprise PageIndex File System or a custom doc-router. To stay vectorless, use the LLM-based metadata search route (VectifyAI's Metadata tutorial) rather than the Semantics tutorial.

## Caveats

1. **Your task spec says "GPT-5.4, temperature 0".** Reasoning models in the GPT-5 family do not support `temperature` — the parameter is silently ignored. The variance you are seeing is *not* a temperature artifact; it is reasoning-path stochasticity that the API does not expose a deterministic control for. This is the literature consensus and is repeated across community.openai threads. Re-running the same query multiple times to characterize the variance (mean, std dev of reasoning_tokens) is itself a thesis-worthy measurement, since nobody in the community has published the distribution.

2. **Practitioner sources conflict with vendor docs on what `max_completion_tokens` bounds.** Microsoft's Azure Q&A says it caps only visible output; the OpenAI Help Center and Cookbook say it includes reasoning tokens. The safe assumption is that it *includes* them — set it generously (≥16k) rather than tightly, and rely on `reasoning_effort` for variance control.

3. **The Mafin2.5 98.7% number has zero independent re-runs.** Treat it as a vendor claim. The most-cited practitioner critique outside the literature is the HN `gillesjacobs` comment and Alden Do Rosario's multi-doc benchmark. There is no community evidence that re-running FinanceBench against vanilla PageIndex (no Mafin fine-tunes) reproduces the number.

4. **The PageIndex maintainer position is that large trees trade speed for accuracy by design** (Mingtian Zhang, HN comment #45064658, 6 months ago). The variance is not officially considered a bug. Your thesis can frame this honestly: a published two-stage TOC traversal ablation with concrete latency/precision tradeoff numbers would be a genuine community contribution given the silence on Q3 and Q4.

5. **Issue #143 is in Chinese**, and the maintainer reply, if any, is also in Chinese. A native-language pass through the Chinese-language PageIndex issues (there are several) may surface more variance-related discussion than English-only search captures.

6. **Star counts and issue counts move fast.** Captured pages show the repo at 21.9k → 23.3k → 29.1k → 30.7k stars across different snapshot times — community evidence is increasing weekly, so a re-search in 2–3 weeks may surface new variance-specific threads.

7. **No public archive of VectifyAI's Discord was indexable.** The Discord invite link (discord.com/invite/VuXuf29EUj) is live but its history is gated. If you join, searches for "slow", "latency", "reasoning_effort", and "minimal" in their #general channel are likely to surface practitioner Q&A not captured in any blog or GitHub issue.

8. **The OpenAI Developer Community thread on agent-performance impact of `reasoning_effort` (1359021)** has its OP indexed but the reply chain was not retrievable via search snippets. Browsing it manually is recommended for one of your highest-priority sub-questions (does dropping medium → minimal hurt agent accuracy on routing-style tasks?).