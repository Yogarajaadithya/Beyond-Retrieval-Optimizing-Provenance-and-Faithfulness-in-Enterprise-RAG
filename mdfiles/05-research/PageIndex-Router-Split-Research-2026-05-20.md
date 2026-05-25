# Research Summary: PageIndex Latency — Round 2 (Practitioner Sources, Q8 Focus)

**Tags**: #research #multi-doc

## Source

Full transcript: [`docs/research_2026_05_20_pageindex_router_split_round2.md`](../../docs/research_2026_05_20_pageindex_router_split_round2.md) (29 KB, Claude Deep Research with web search, 2026-05-20). Second practitioner-grounded round after [[PageIndex-Practitioner-Latency-Research-2026-05-19|Round 1]] — explicitly scoped to **cross-provider reasoning-variance** + the **small-router / big-answerer split** (Q8) that Round 1 only sketched.

## Research question

After Round 1 confirmed our 99s Q2 latency is GPT-5-family reasoning-token variance with no PageIndex-side fix from the maintainers: does the community pattern of *splitting the pipeline* (cheap fast model selects nodes, strong reasoning model only writes the answer) hold up at our scale, with measured evidence, while staying vectorless?

## Headline finding

> "Q8 has decisive community signal — multiple practitioners independently described and measured the small-selector / big-answerer pattern on hierarchical / TOC retrieval. David Crespo's quantitative finding is the single most directly applicable datapoint for the thesis."

Round 2 also generalised the variance finding across **every** reasoning model family (Claude Extended Thinking, Gemini 2.5/3 thinking, DeepSeek-R1, QwQ-32B) — so the right fix is *not* "switch reasoning models" but *not using a reasoning model* for the selector step.

## The empirical case for Option 1 (small router + big answerer)

| Source | Verbatim quote / measured number |
|---|---|
| **David Crespo, [crespo.business/posts/llm-only-rag](https://crespo.business/posts/llm-only-rag/)** | "I didn't find that Sonnet was that much better at retrieval and it is about 3.5x the price. Sonnet is definitely better at answering, but **Haiku is good enough**." Two-stage Haiku-only retrieval: 5–6 s vs 17 s brute-force. |
| **HiFi-RAG, MMU-RAGent NeurIPS 2025 winning system** (arXiv 2512.22442) | "We leverage the speed and cost-efficiency of **Gemini 2.5 Flash** (4–6× cheaper than Pro) for query formulation, hierarchical content filtering, and citation attribution, while reserving the reasoning capabilities of **Gemini 2.5 Pro** for final answer generation." |
| **PageIndex HN thread `visarga`** (item 45066753) | "200 page earning reports" — TOC-in-prompt + tool-call retrieval — selector and synthesis distinct LLM calls. Our scale. |
| **PageIndex HN thread `rafaelmn`** (item 45062532) | Two-years-old recursive TOC-walk; main thread combines per-section answers (the vector entry-point step is excluded by our vectorless constraint). |
| **Google Cloud / dev.to "Gemini Thinking blew my budget"** | Production fix: switched routing to `gemini-2.5-flash` with a **50-token** thinking cap. |
| **LangChain canonical router template** | `router_llm = init_chat_model('openai:gpt-5.4-mini')` with structured output for the classifier — official pattern. |

## The empirical caveat — the 51-tool cliff

Allen Chan (`achan2013.medium.com/how-tool-complexity-impacts-ai-agents-selection-accuracy`) benchmarked LangChain ReAct on a calendar-scheduling task: GPT-4o accuracy went **43 % → 2 %** as the candidate set grew from 4 tools to 51. Our Faculty Handbook tree is **185 top-level nodes** — well past that cliff. This is the strongest published reason to use **hierarchical (2-stage chapter → section) selection** rather than flat 185-way classification.

So the joint takeaway from Round 2:

1. Use a non-reasoning small model for the selector.
2. Do it in **2 stages** (chapter → section) to stay safely under the Allen-Chan 51-candidate cliff.
3. Cache the static TOC in the **system** prompt so prefix-cache hits survive per-query `effort` changes (Anthropic's docs are explicit about this: thinking-budget changes invalidate cached *user* messages but not cached *system* prompts).
4. Reserve the strong reasoning model only for final synthesis on the retrieved pages.

## Cross-provider variance — generalised

| Model | Variance footprint | Source |
|---|---|---|
| QwQ-32B q8_0 | "Stuck in recursive reasoning loops" — 7 min vs Phi-4's 44 s on the same logic puzzle | HF Discussion #43 |
| DeepSeek-R1 | "12,000+ tokens over multiple minutes" on a base64-decoded prompt that GPT-4o-mini finished in seconds with a few hundred tokens | Mindgard 2025 |
| Claude Opus (extended thinking) | "Opus uses between 40 and 90 percent of the budget on tasks that actually need it, and almost none on tasks that do not" | René Zander blog |
| Gemini 2.5 (thinking) | "Manual 10,000 thinking budget: 30 seconds, used 1800+ tokens just to think" | Angga Agia Wardhana, Google Cloud Community |

Three knobs the community converges on for bounding it, all vectorless:
1. Provider-native thinking-budget / effort parameter (Anthropic `effort`, Gemini `thinking_budget`/`thinking_level`, OpenAI `reasoning_effort`, vLLM `thinking_token_budget`)
2. Hard `max_tokens` cap (~512 for a JSON-list selector)
3. Structured-Outputs / JSON-schema enforcement — on Ollama with reasoning models, **JSON suppresses thinking entirely**, which is the desired behaviour for the selector

## Three pragmatic options the research ranks

| Option | Effort | What it does | Why ranked here |
|---|---|---|---|
| **1 — Pipeline split (small router + big answerer)** | ~6 hrs | Selector goes to Haiku 3.5 / Gemini Flash-Lite / `gpt-5-mini` non-reasoning / Qwen2.5-7B. Synthesis stays on the strong reasoning model. | Strongest practitioner evidence (Crespo + HiFi-RAG + Google docs + LangChain canonical template) |
| **2 — Hard-cap the selector** | ~3 hrs | Even on the same model: `reasoning_effort=minimal`, `max_tokens≈512`, JSON-schema output. | Cheapest mitigation if a model swap is blocked |
| **3 — Tree to system prompt + prefix cache** | ~4 hrs | Move the immutable tree into the system message so prefix-cache hits survive `effort` changes per query. | Compounds with 1 and 2 |

## Hard constraints reaffirmed

Stays fully vectorless in every option. Explicitly rejected by the research as paradigm-breaking: PageIndex Hybrid Tree Search (uses embeddings via the value function), Doc Search by Semantics (DocScore — embeddings), RAPTOR collapsed-tree, BM25 pre-filter, fine-tuned DistilBERT router (discriminative classifier — boundary case).

## Status: deferred to project wrap-up

User decision (2026-05-20): record the research, but **defer implementation to the wrap-up / polish phase at the end of the thesis project**. Rationale: the system answers all six smoke-test queries *correctly* today — only the 99s Q2-style outlier is bothersome, and the current critical path is corpus expansion + test dataset, not PageIndex polish. The decision is recorded in [to-do.md](../../to-do.md) and the finding note's deferral section is amended to reference Round 2.

## Citations introduced (for `06-citations/` later, when used in a chapter)

- David Crespo, *LLM-only RAG for small corpora* (blog, 2025) — strongest single datapoint for Haiku ≈ Sonnet on selection
- *MMU-RAGent NeurIPS 2025 Competition Static-Evaluation Winning System (HiFi-RAG)*, arXiv 2512.22442 (Dec 2025) — competition-validated small-router + big-answerer
- Allen Chan, *How Tool Complexity Impacts AI Agents Selection Accuracy* (Medium, Feb 2025) — the 43 % → 2 % cliff at 51 tools
- HuggingFace Discussion `Qwen/QwQ-32B#43` (Mar 2025) — community-measured 9.5× variance
- Mindgard blog (2025) — DeepSeek-R1 12,000-token spiral
- René Zander blog (2026) — Opus effort=40–90% measurement
- Anthropic Adaptive-Thinking and Prompt-Caching docs (2026) — system-prompt-survives-effort-change caveat

## Related concepts

- [[PageIndex-Paradigm]] — the paradigm
- [[Multi-Tree-Routing]] — the implementation
- [[2026-05-18_pageindex-four-problems-classified]] — the original 4-problem classification (P2 is what this addresses)
- [[2026-05-18_pageindex-doc-description-routing]] — the P1 ADR (now established pattern in our code)

## See also

- Round 1: [[PageIndex-At-Scale-Research-2026-05-18]] (academic + early practitioner) — Round 2 is the practitioner-deep follow-up
- Finding: [[2026-05-18_pageindex-four-problems-classified]] (Deferral section amended with Round 2)
- Full transcript: [`docs/research_2026_05_20_pageindex_router_split_round2.md`](../../docs/research_2026_05_20_pageindex_router_split_round2.md)
- To-do item: [to-do.md](../../to-do.md) → "PageIndex P2/P3/P4 — DEFERRED" (updated)
