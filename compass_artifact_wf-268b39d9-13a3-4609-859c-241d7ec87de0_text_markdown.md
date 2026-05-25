# Round 2 Community Research — Cross-Provider Reasoning-Variance and the Small-Router / Big-Answerer Split for PageIndex Tree Walks

## TL;DR
- Cross-provider community evidence corroborates the round-one GPT-5 finding: every major reasoning model (Claude Extended Thinking, Gemini 2.5/3 thinking, DeepSeek-R1, QwQ-32B) exhibits the same "thinking-token rumination" failure mode on hard prompts. Anthropic, Google, and the vLLM/Ollama open-source stack now ship explicit knobs (`effort` / `budget_tokens`, `thinking_budget` / `thinking_level`, hard `max_tokens` caps, vLLM `thinking_token_budget`) whose stated purpose is exactly bounding the variance the thesis observed.
- **Q8 (NEW)** is the strongest finding of the round. Practitioners on the original PageIndex Hacker News thread (Crespo, rafaelmn, visarga, sdesol) plus engineering bloggers (Hannecke, Weinmeister, Tianpan, Sakar) independently describe small-router → big-answerer pipelines on hierarchical / TOC retrieval. David Crespo's measured finding — "I didn't find that Sonnet was that much better at retrieval and it is about 3.5x the price. Sonnet is definitely better at answering, but Haiku is good enough." — is the single most directly applicable datapoint for the thesis. The pattern is unambiguously vectorless: it is still an LLM reasoning over titles, just a cheaper one.
- The thesis should this week (a) split the pipeline (Haiku/Flash-Lite/Qwen-7B as the JSON tree-walker, GPT-5/Sonnet/Pro only for synthesis), (b) cap the selector with provider-native low-effort knobs plus a hard `max_tokens` ceiling, and (c) put the immutable tree in the system prompt so prompt-prefix caching survives per-query effort changes.

## Key Findings

### What's NEW since Round 1
- **Q2 generalizes cleanly across providers.** Claude (Anthropic Adaptive Thinking docs, Cobus Greyling, René Zander, Ramesh Nori), Gemini (Google DevBlog, Vertex docs, dev.to "Brainy Models Blew My Budget"), DeepSeek-R1 (Mindgard, Together AI quickstart), and QwQ-32B (HF Discussion #43) all show a recursive-rumination footprint, and the community consensus on remedies converges on three knobs: (1) provider-native thinking-budget / effort parameter, (2) hard `max_tokens` cap, (3) structured-output enforcement. Two specific community-measured variance ratios are now on the record: QwQ-32B q8_0 at ~9.5× on a single logic prompt (7 min vs Phi-4's 44 sec, HF Discussion #43); DeepSeek-R1 generating 12,000+ tokens over multiple minutes on a base64-decoded prompt that GPT-4o-mini finished in seconds with a few hundred tokens (Mindgard).
- **Q8 has decisive community signal.** Multiple Hacker News commenters on PageIndex (item 45036944) volunteered that they had *already* built the small-selector / big-answerer pattern. Crespo's blog gives the strongest single-source quantitative argument; Google's documented Flash-Lite-as-router recommendation and the MMU-RAGent NeurIPS 2025 winning closed-source system (HiFi-RAG: Gemini 2.5 Flash hierarchical filtering, Gemini 2.5 Pro synthesis) externally validate the pattern at hierarchical-retrieval scale.
- **Q1, Q3, Q4, Q5 yielded essentially nothing new.** Round-one coverage holds. The marginal new datapoint is PageIndex issue #122 reinforcing round-one's async-gap finding.

---

## PART 1 — SOURCES

### A. Cross-provider reasoning-token variance (Q2)

**1.** https://huggingface.co/Qwen/QwQ-32B/discussions/43 — [github-discussion]
> "Same here : QwQ is often stuck in recursive reasoning loops, it took QwQ32B q8_0 7min to answer a logic that was handled correctly in just 44 sec by Phi4."
Date: March 2025. Relevance: Community-measured cross-model variance ratio of ~9.5× on the same prompt; supports the thesis claim that variance is not GPT-5-specific.

**2.** https://mindgard.ai/blog/deepseek-r1s-susceptibility-to-exhaustion-attacks — [blog]
> "A straightforward base64-encoded string caused DeepSeek-R1 to spiral into a multi-minute decoding loop, generating over 12,000 tokens—while non-reasoning models like DeepSeek-V3 and GPT-4o-mini completed the task in seconds using only a few hundred tokens."
Date: 2025. Relevance: External practitioner evidence of R1's unbounded-consumption failure mode on a single prompt — same shape as the 2s vs 99s PageIndex variance.

**3.** https://docs.together.ai/docs/deepseek-r1 — [other / vendor]
> "To maintain control over resource usage, you can implement limits on the total token generation using the max_tokens parameter. While limiting tokens can reduce costs/latency, it may also impact the model's ability to fully reason through complex problems."
Date: 2025. Relevance: Documents the standard practitioner remedy for R1-class variance — hard token cap.

**4.** https://platform.claude.com/docs/en/build-with-claude/adaptive-thinking — [other / Anthropic]
> "Use max_tokens as a hard limit on total output (thinking + response text). The effort parameter provides additional soft guidance on how much thinking Claude allocates."
Date: 2026. Relevance: Anthropic's own published guidance for bounding extended-thinking variance on Opus 4.5+ / Sonnet 4.6+ — directly applicable as a round-1 GPT-5 `reasoning_effort` analog.

**5.** https://renezander.com/blog/claude-extended-thinking/ — [blog]
> "If it finishes reasoning in 2,400 tokens, you pay for 2,400, not 10,000. The budget is a cap, not a target. In practice Opus uses between 40 and 90 percent of the budget on tasks that actually need it, and almost none on tasks that do not."
Date: 2026. Relevance: Practitioner-measured Opus behavior — actual consumption swings 0–90% of the cap — exactly the variance pattern the thesis observed.

**6.** https://medium.com/cloudbuckle/optimizing-claude-3-7-sonnet-response-time-with-langchain-and-aws-bedrock-80b09c71fee0 — [blog]
> "The lesson? Claude 3.7 Sonnet's reasoning capability is a powerful tool, but you don't need to use the highest settings for every query. Matching the reasoning budget to the query complexity provides dramatic performance improvements with minimal quality tradeoffs."
Date: 2025, Ramesh Nori. Relevance: Production practitioner reporting that per-query budget matching beats fixed-high budgets.

**7.** https://medium.com/google-cloud/think-fast-think-smart-optimizing-gemini-2-5-pro-with-thinking-budgets-d1347bb49b5c — [blog]
> "Manual 10,000 [thinking budget]: 30 seconds, used 1800+ tokens just to think… Same policy. Different brains, different budgets, different response times."
Date: 2025, Angga Agia Wardhana (Google Cloud Community). Relevance: Practitioner-measured latency variance across thinking-budget tiers on the same prompt.

**8.** https://dev.to/gdg/gemini-thinking-how-new-brainy-models-unexpectedly-blew-my-budget-1c85 — [blog]
> "all Gemini 2.5 models are 'thinking' models. By default, they use as many tokens as possible to 'reason' before answering. My project worked great without this extra thinking. The slight quality boost was not worth the massive increase in latency and cost… I finally switched to gemini-2.5-flash with a strict limit of 50 thinking tokens."
Date: 2025. Relevance: Concrete production remedy — a 50-token thinking cap for a routing-style workload. Direct fit for the PageIndex selector.

**9.** https://github.com/vllm-project/vllm/discussions/15644 — [github-discussion]
> "I'm using a reasoning model (e.g., QwQ-32B) and also use structured output (specifically, I'm interested in JSON). I have tried the examples in the documentation, and I'm very surprised by the output."
Date: 2025. Relevance: Practitioners explicitly trying JSON-constrained output on QwQ to short-circuit unbounded reasoning — same workaround applies to the PageIndex JSON-of-node_ids selector call.

**10.** https://docs.vllm.ai/en/latest/features/reasoning_outputs/ — [other / vendor]
> "Once the reasoning token count reaches the configured thinking_token_budget, vLLM forces the model to produce reasoning_end_str, effectively terminating the reasoning block."
Date: 2026. Relevance: vLLM ships a per-request thinking-budget primitive — the open-source analog of `budget_tokens` / `thinking_budget` for any self-hosted reasoning model the thesis tests.

**11.** https://github.com/ollama/ollama/issues/10538 — [github-issue]
> "As far as I know, structured outputs and reasoning models / thinking mode are currently incompatible… using format suppresses next-token probability in the model output for any tokens not complying with the desired output structure, thereby 'forcing' structured generation."
Date: 2025. Relevance: Important boundary condition — JSON-schema enforcement on Ollama can *suppress thinking entirely*, which is desirable for the PageIndex node-selection call.

### B. Q8 — Small router, big answerer (NEW deep-research focus)

**12.** https://news.ycombinator.com/item?id=45062532 — [hn] (rafaelmn)
> "I didn't look at the implementation but sounds similar to something I two years ago recursively summarize the documentation based on structure (domain/page/section) and then ask the model to walk the hierarchy based on summaries… I still used vectors to narrow down the entry points and then use LLM to drill down or pick the most relevant ones and the search threads were separate, would summarize the response based on the tree path they took and then main thread would combine it."
Date: ~Sept 2025. Relevance: Practitioner already shipping selector/answerer split on a tree. (The vector-entry-point step is excluded by the thesis's vectorless constraint; the LLM-drill-down + main-thread-combine split is exactly the Q8 pattern.)

**13.** https://news.ycombinator.com/item?id=45066753 — [hn] (visarga)
> "Take a large PDF, summarize each page… Then you take all page summaries in a list, and do another call to generate the table of contents. When you want to use it you add the TOC in the prompt and use a tool to retrieve sections on demand. This works better than embeddings which are blind to relations and larger context. It was for a complex scenario of QA on long documents, like 200 page earning reports."
Date: ~Sept 2025. Relevance: 200-page docs (same scale as the thesis) with explicit TOC-in-prompt + tool-call retrieval — selector and synthesis are distinct LLM calls.

**14.** https://crespo.business/posts/llm-only-rag/ + comment https://news.ycombinator.com/item?id=45063358 — [blog] + [hn] (David Crespo / dcre)
> Blog: "The above examples use Claude 3.5 Haiku for both retrieval and answering. In my limited experimentation, I didn't find that Sonnet was that much better at retrieval and it is about 3.5x the price. Sonnet is definitely better at answering, but Haiku is good enough."
> Blog (Huge context windows section): "passing the full jj docs to 3.5 Haiku using my other LLM CLI took 100k tokens, 8 cents, and 17 seconds vs. 2 cents and 5 or 6 seconds in the above examples."
> HN: "My approach in 'LLM-only RAG for small corpora' was to mechanically make an outline version of all the documents without an LLM, feed that to an LLM with the prompt to tell which docs are likely relevant, and then feed the entirety of those relevant docs to a second LLM call to answer the prompt."
Date: Mar 2025 / Sep 2025. Relevance: **Most directly applicable single source.** Quantitative claim that Haiku ≈ Sonnet on outline selection while Sonnet is materially better only at synthesis. The 17s → 5–6s comparison is between full-corpus brute-force and outline-based two-stage retrieval (both with Haiku), and is the cleanest published latency datapoint for two-stage vectorless RAG.

**15.** https://news.ycombinator.com/item?id=45066300 — [hn] (sdesol)
> "Once I have the list of files, the LLM is asked again to review the summaries of all matches and suggest which documents should be loaded in full for further review… For a thousand files, you can easily fit three-sentence summaries for each of them without overwhelming the LLM."
Date: ~Sept 2025. Relevance: Selector-over-summaries pattern at 1,000-node scale — answers the "does this preserve quality at 200+ nodes?" sub-question. (Note: sdesol's first stage uses BM25, which the thesis excludes; the *second* stage — LLM-over-summaries selection — is the in-scope evidence.)

**16.** https://medium.com/@michael.hannecke/the-model-router-running-a-team-of-local-llms-instead-of-one-big-one-fd75eeec9d39 — [blog]
> "A 7B router classifies requests in under 300 milliseconds and dispatches to the right model (code, reasoning, or general)."
Date: 2026. Relevance: Concrete latency floor for a small-model classifier on local hardware.

**17.** https://www.ayushkm.com/blog/cascade-llm-router — [blog]
> "Fine-tuned distilbert-base-uncased (66M parameters)… ONNX Conversion: Converting to ONNX gave us 3-4x speedup: 45ms (PyTorch) → 12ms (ONNX) on e2-medium GCP VM."
Date: 2025. Relevance: Lower bound on router latency (12 ms). Flagged as a boundary case for the thesis's vectorless constraint: this is a discriminative classifier, not LLM-over-titles. Only adopt if the thesis treats fine-tuned discriminative routers as vectorless.

**18.** https://medium.com/@onur.sakar1997/using-the-strengths-of-small-models-with-langgraph-efbbe94aba0a — [blog]
> "By combining the success of the llama3.1-8b-instant model in coding tasks and the competence of the mixtral-8x7b-32768 model in general messaging, I developed a more efficient system. It is possible to achieve great success with small models using LangGraph!"
Date: 2025. Relevance: Practitioner-grade LangGraph router template using 8B as classifier.

**19.** https://docs.langchain.com/oss/python/langchain/multi-agent/router-knowledge-base — [other / LangChain]
> "router_llm = init_chat_model('openai:gpt-5.4-mini')… Define structured output schema for the classifier."
Date: 2026. Relevance: LangChain's canonical pattern uses a cheap mini model as the classifier with structured-output enforcement — the same shape Option 1 below adopts.

**20.** https://arxiv.org/pdf/2512.22442 — [other / competition system]
> "We leverage the speed and cost-efficiency of Gemini 2.5 Flash (4-6× cheaper than Pro) for query formulation, hierarchical content filtering, and citation attribution, while reserving the reasoning capabilities of Gemini 2.5 Pro for final answer generation."
Date: Dec 2025. Relevance: **MMU-RAGent NeurIPS 2025 Competition winning closed-source Text-to-Text static-evaluation entry** (HiFi-RAG; the open-source dynamic-evaluation track was won separately by RMIT's R2RAG). Cited because the architectural pattern is verbatim Option 1.

**21.** https://achan2013.medium.com/how-tool-complexity-impacts-ai-agents-selection-accuracy-a3b6280ddce5 — [blog] (Allen Chan)
> "Models perform better on OTX than on VirusTotal, even though both have simple APIs. The increased number of tools in VirusTotal likely contributes to the performance drop."
Date: Feb 20, 2025. Relevance: Practitioner-cited benchmark evidence using LangChain's ReAct evaluation: gpt-4o accuracy drops from 43% (4 tools, 1 domain) to 2% (51 tools, 7 domains) in Calendar Scheduling. This is the *one cautionary voice* for the thesis on flat 185-way selection — the empirically measured degradation cliff is at 51 tools, not "~100." Suggests hierarchical / layered selection rather than flat 185-way classification.

### C. Q7 — Other vectorless levers

**22.** https://platform.claude.com/docs/en/build-with-claude/prompt-caching — [other / Anthropic]
> "Changes to the thinking budget invalidate cached prompt prefixes that include messages. However, cached system prompts and tool definitions will continue to work when thinking parameters change."
Date: 2026. Relevance: Critical caveat for Q7 — architect the tree into the *system* prompt to maximize cache hits across varied `effort` settings.

**23.** https://platform.claude.com/docs/en/build-with-claude/extended-thinking — [other / Anthropic]
> "Omitting thinking for latency: If your application doesn't display thinking content, set display: 'omitted' on the thinking configuration to reduce time-to-first-text-token."
Date: 2026. Relevance: Direct knob for shaving TTFT on the selector call.

**24.** https://github.com/VectifyAI/PageIndex/issues/122 — [github-issue]
> "The SDK provides no built-in mechanism to wait for completion — the only current option is a blocking while loop with time.sleep(), which is unsuitable for production-grade async backends."
Date: 2025. Relevance: Reinforces round-one #106/#143 finding that async/parallel sits outside the SDK and must be done by the user.

---

## PART 2 — SYNTHESIS (three-axis classification)

| # | Finding | Practitioner-tested vs unverified opinion | Vectorless-compatible | Addresses variance vs general RAG |
|---|---|---|---|---|
| 1 (QwQ stuck loops, 9.5× ratio) | tested | yes | addresses |
| 2 (R1 12k-token spiral) | tested | yes | addresses |
| 3 (Together max_tokens) | vendor opinion | yes | addresses |
| 4 (Anthropic effort+max_tokens) | vendor opinion | yes | addresses |
| 5 (Opus 40–90% budget use) | tested | yes | addresses |
| 6 (Nori cloudbuckle 3.7 Sonnet) | tested in production | yes | addresses |
| 7 (Gemini 10k budget → 30s) | tested | yes | addresses |
| 8 (dev.to 50-token cap) | tested in production | yes | addresses |
| 9 (vLLM JSON+QwQ workaround) | tested | yes | addresses |
| 10 (vLLM thinking_token_budget) | vendor docs | yes | addresses |
| 11 (Ollama JSON suppresses thinking) | tested | yes | addresses |
| 12 (rafaelmn search-threads) | tested | partial — vectors at entry stage excluded; LLM drill-down vectorless | addresses |
| 13 (visarga 200-page TOC) | tested | yes | addresses |
| 14 (Crespo Haiku≈Sonnet selection; 17s→5–6s on Haiku two-stage) | tested w/ numbers | yes | addresses |
| 15 (sdesol 1000-file summaries) | tested | yes (stage-2 only) | addresses |
| 16 (Hannecke 300 ms router) | tested | yes | addresses |
| 17 (DistilBERT 12 ms ONNX) | tested | breaks-paradigm (discriminative) | addresses |
| 18 (LangGraph 8B + mixtral) | tested | yes | addresses |
| 19 (LangChain router template) | template | yes | general |
| 20 (HiFi-RAG Flash→Pro) | tested (competition-winning) | yes | addresses |
| 21 (Allen Chan 43%→2% at 51 tools) | tested | yes | addresses (caveat) |
| 22 (Anthropic cache+effort) | vendor docs | yes | addresses |
| 23 (display:omitted) | vendor docs | yes | addresses |
| 24 (PageIndex #122) | issue | yes | general |

Headline: every Q8 source above except #17 is vectorless-compatible. Every Q2 source is variance-addressing. Source #21 is the one practitioner-tested counter-signal: selection accuracy can collapse if the candidate set is too large and flat — argues for hierarchical layered selection on a 185-node tree.

---

## PART 3 — VERDICT per question

**Q1 — PageIndex issues, threads, walkthroughs.** No new GitHub issues beyond round-one's #106, #119, #122, #140, #143, #174, #232. Issue #122 was already in round one; no new posts since. **No new community evidence; round one coverage holds.**

**Q2 — Reasoning-token variance, ALL providers.** **Found NEW community evidence across all four target provider families.** Best single sources: QwQ-32B HF Discussion #43 (verbatim "QwQ is often stuck in recursive reasoning loops, it took QwQ32B q8_0 7min to answer a logic that was handled correctly in just 44 sec by Phi4"), Mindgard "12,000+ tokens multi-minute decoding loop" on DeepSeek-R1, René Zander's measured "Opus uses between 40 and 90 percent of the budget" finding for Claude, and the dev.to "50 thinking tokens" production case for Gemini 2.5 Flash. Concrete bounding techniques the community converges on: Anthropic `effort` + hard `max_tokens` cap; Gemini `thinking_budget=0` / `thinking_level=MINIMAL` or as low as 50 tokens; DeepSeek-R1 hard `max_tokens`; QwQ structured JSON output via vLLM `--guided-decoding-backend auto`; self-hosted vLLM `thinking_token_budget` as a direct kill-switch.

**Q3 — Two-stage TOC traversal.** **No new community evidence found — community is silent on PageIndex-specific two-stage TOC.** Closest analogs are visarga (#13) and Crespo (#14), neither of whom uses the PageIndex SDK itself. Round one's `raggedy` reference remains the only directly named tool.

**Q4 — Tuning `max_page_num_each_node` / `max_token_num_each_node`.** **No new community evidence — community is silent.** Every walkthrough (buildfastwithai, Shubham Vedi, Bhavik Rohit, Ishan Nag) reproduces defaults verbatim. Round one finding holds.

**Q5 — Async/parallel tree-walks across documents.** **No new evidence beyond round-one's issue #106.** Issue #122 reinforces the SDK async gap but adds no new measurement. Round one's ~3× speedup figure (Taooo-habitus) is still the only quantitative datapoint.

**Q6 — Mafin2.5 / 98.7% skepticism.** **Modest new editorial signal, no new independent benchmark.** Tao An's Medium piece adds the verbatim "after examining their GitHub, documentation, and every public source available, there's zero data on latency, throughput, or cost per query." Towards AI piece by Pratham Kumar (pub.towardsai.net) adds "FinanceBench tests financial QA on well-structured SEC filings. Performance on messy, multi-domain, highly ambiguous queries across wildly different document types hasn't been independently validated to the same degree." Both align with round-one gillesjacobs / Do Rosario but add no new independent benchmark.

**Q7 — Other vectorless levers.** **Found NEW evidence on prompt-caching specifics.** Anthropic's prompt-caching doc explicitly states the thinking-budget-invalidates-cache caveat: "Changes to the thinking budget invalidate cached prompt prefixes that include messages. However, cached system prompts and tool definitions will continue to work when thinking parameters change." For the thesis: put the full tree in the *system* prompt to keep cache hits even when `effort` varies per query. `display: "omitted"` is the Claude-specific TTFT reducer. Speculative decoding for JSON: community silent for the specific tree-walk case.

**Q8 — Pipeline split (small router, big answerer).** **Found NEW community evidence — this is the strongest finding of the round.** Best single source: David Crespo, crespo.business/posts/llm-only-rag/ (verbatim "I didn't find that Sonnet was that much better at retrieval and it is about 3.5x the price. Sonnet is definitely better at answering, but Haiku is good enough."). Strongest corroboration: PageIndex HN thread comments (rafaelmn, visarga, sdesol), Hannecke's 300 ms classifier, HiFi-RAG NeurIPS 2025 competition system, Google's Flash-Lite-as-router recommendation. The pattern is unambiguously vectorless when both stages remain LLM-over-titles; it only breaks paradigm if the router is replaced with a fine-tuned discriminative classifier (the DistilBERT case is the explicit boundary). On scaling to 200+ nodes: sdesol reports 1,000-file summary tables working with this pattern; Allen Chan's empirical 43%→2% collapse at 51 tools is the cautionary signal — strongly suggests hierarchical / layered selection rather than flat 185-way classification.

---

## PART 4 — TOP 3 PRAGMATIC OPTIONS (Do This Week)

Ranked by (a) practitioner-tested-ness, (b) cleanly vectorless. Each option is *hours* of work.

### Option 1 (RECOMMENDED, ~6 hours) — Split the pipeline: small router, big answerer
- **What:** Run the tree-walk JSON node-selection call against Claude Haiku 3.5/4, Gemini 2.5 Flash-Lite, or Qwen2.5-7B (Ollama / vLLM). Pass the resulting node_ids to the strong reasoning model only for synthesis on the retrieved pages.
- **Why it's #1:** Crespo's quantitative finding (Haiku ≈ Sonnet on selection) is the most directly applicable practitioner datapoint. Same task shape (LLM-over-outline) as PageIndex. Hannecke's 300 ms and Crespo's 5–6s end-to-end numbers (both on Haiku-only two-stage) bound the realistic ceiling.
- **Stays vectorless:** Yes — still LLM-over-titles, just a cheaper LLM.
- **Setup:** One-line model swap in `pageindex/page_index.py` for the retrieval call (`claude-haiku-4` with `effort="low"`, `temperature=0`, `response_format={"type":"json_schema"}`); strong reasoning model only for synthesis on selected pages.
- **Benchmark this week:** Re-run all queries on the 185-node tree with cheap selector + strong answerer; report mean, p95, and the specific Office-of-Research-and-Sponsored-Projects outlier.
- **Threshold to abandon:** If selector node-recall drops > 8 pp vs the round-1 strong-model baseline on your eval set, or if accuracy collapses on the Allen-Chan-style large-flat-list pattern — in which case switch to **hierarchical** selection (root-only first, then drill into the selected branch) as your fallback.

### Option 2 (~3 hours) — Hard-cap the selector with provider-native low-effort + JSON schema
- **What:** Even without splitting models, enforce on every selector call: (a) provider-native low-effort or budget=0/MINIMAL setting, (b) hard `max_tokens` cap of ~512, (c) JSON-schema structured output.
- **Why it's #2:** Anthropic Adaptive Thinking docs and the dev.to "50 thinking-token" production case directly support this. The Ollama issue #10538 quirk — JSON suppresses thinking entirely on Ollama — is *desirable* for the PageIndex selector; exploit it.
- **Stays vectorless:** Yes.
- **Threshold:** If JSON-schema enforcement collapses recall on long-tail multi-hop queries (Sponsored-Projects-class), back off to free-form JSON with `max_tokens=512` + a one-shot retry.

### Option 3 (~4 hours) — Move the tree into the system prompt and cache it
- **What:** Restructure the prompt so the compact 185-node tree is in the *system* segment with explicit `cache_control` (Anthropic) / implicit prefix-cache (OpenAI / Gemini). Vary only the question and `effort` knob per call.
- **Why it's #3:** Anthropic's docs verbatim: "cached system prompts and tool definitions will continue to work when thinking parameters change" — this is the only way to keep the cache hot while varying effort per query (Option 2). Reduces tail latency on cold-prompt cases and the cached input cost drops to ~10% of the standard input rate.
- **Stays vectorless:** Yes.
- **Threshold:** If your traffic pattern is bursty with > 5-minute gaps, opt into Anthropic's explicit `"ttl": "1h"` cache_control (the default TTL was changed from 1 h to 5 min on 6 March 2026; 1 h is now opt-in at 2× the base write price).

### What to NOT do (rejected community suggestions)
- Hybrid Tree Search / vector-prefilter (sdesol's BM25 stage 1, rafaelmn's "vectors to narrow down entry points") — explicitly excluded by the thesis's hard constraints.
- RAPTOR collapsed tree — same.
- Fine-tuned DistilBERT router (Malik's `cascade-llm-router`) — boundary case; only adopt if the thesis treats discriminative classifiers as vectorless. The clean stance: still vectorless if and only if it's LLM-over-titles; not if it's an embedding classifier.

---

## Caveats
- The Claude `budget_tokens` parameter is **deprecated** on Opus 4.5+ and Sonnet 4.6+ in favor of `effort`. Any round-one cross-reference to `budget_tokens` should be updated to `effort` for current Claude SKUs.
- Anthropic's prompt-cache default TTL changed from 1 h to 5 min on 6 March 2026; 1-hour caching is now an explicit opt-in (`"cache_control": {"type":"ephemeral","ttl":"1h"}`) at 2× the base write price. Factor this into Option 3.
- Crespo's Haiku-equals-Sonnet finding is on a small jj-docs corpus, not a 185-node faculty handbook. Treat as a strong *prior*, not a proof — confirm on your own eval set first.
- The Crespo 17s → 5–6s comparison is between full-corpus brute-force (100k tokens, 8¢, 17s, Haiku) and the outline-based two-stage approach (2¢, 5–6s, Haiku). Both stages use Haiku in his experiment, so this is empirical evidence for the *two-stage architecture itself*, not specifically for the cross-model split — but the cross-model split (small selector / big answerer) is the natural further saving.
- The QwQ-32B 7-min stuck-loop quote is on logic puzzles, not tree-walk; the *shape* of variance is the same; the absolute magnitude on a 185-node tree may differ.
- HiFi-RAG is the winning closed-source system in the Text-to-Text static evaluation of the MMU-RAGent NeurIPS 2025 Competition, not the sole overall winner of the competition; the open-source dynamic-evaluation track was won separately by RMIT's R2RAG. It is cited because the architectural pattern (Gemini Flash → Pro) maps verbatim onto Option 1.
- Allen Chan's "43% at 4 tools, 2% at 51 tools" measurement is from LangChain's ReAct Calendar Scheduling benchmark, not a 185-node hierarchical-retrieval benchmark; absolute numbers will differ. The trend signal is the actionable part: budget for hierarchical (layered) selection if Option 1's flat 185-way selection underperforms.
- The thesis brief explicitly says round-one already covered GPT-5 family variance; this report deliberately does not re-cover it.
- Per the brief, arxiv papers were rejected unless a community member explicitly references them as production-tested. HiFi-RAG is borderline and is flagged accordingly.