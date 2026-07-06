# Thesis Progress Presentation — Speaker Script

**For:** Prof. Dr. Iftikhar Ahmed + committee/panel
**Length:** ~15-20 minutes
**Title:** Beyond Retrieval: Optimizing Provenance and Faithfulness in Enterprise RAG
**Speaker:** Yogaraja Adithya Somasundar

> Read this out loud once before presenting — it's written to be spoken, not read off a slide. Pause at the `[PAUSE]` markers. Numbers in **bold** are the ones worth saying slowly and clearly.

---

## 1. Opening (30 seconds)

Good [morning/afternoon], everyone. Thank you for taking the time. My thesis is titled *"Beyond Retrieval: Optimizing Provenance and Faithfulness in Enterprise RAG,"* supervised by Professor Ahmed. Today I want to give you a full picture of the project — what problem it solves, what I've built, what the results say so far, and what's left before submission.

[PAUSE]

## 2. The Problem (2 minutes)

Let's start with the motivation. Retrieval-Augmented Generation, or RAG, is now the standard way to make a large language model answer questions using a company's own documents instead of just what it memorized during training. You retrieve relevant text, hand it to the model, and it generates an answer.

The problem is: when that system gives you an answer, can you actually trust it? Specifically, three things are usually missing in real RAG deployments:

First, **provenance**. Most systems will say "this came from document X," but not which page, which section, or which exact sentence. That's not good enough in a regulated or enterprise setting — if a policy answer is wrong, you need to know exactly where it went wrong.

Second, **faithfulness verification**. Even when a system cites a source, is the citation actually accurate? Did the model paraphrase correctly, or did it subtly change the meaning — say, turning "1 in 23 children in the US" into "1 in 23 children in the world"? That's a real failure mode, and most systems have no way to catch it.

Third, and this is the part that I think is genuinely under-explored: **which retrieval method should you even use?** There are fundamentally different ways to do retrieval — similarity search, knowledge graphs, reasoning over document structure — and almost no published work directly compares them head-to-head, on the same documents, the same questions, the same LLM, to see which one is actually more trustworthy for which kind of question.

[PAUSE]

So my thesis asks: **can we prove where an answer came from, verify whether it's faithful to the source, and determine which retrieval approach produces the most trustworthy results — and does that answer change depending on what kind of question you're asking?**

## 3. What I Built — System Overview (3 minutes)

To answer that, I built one RAG system with **three independent retrieval engines** running over the same set of documents, so the comparison is apples-to-apples.

**Mode one is Normal RAG**, the standard approach — embed your document chunks, find the most similar ones to the question using vector search in Qdrant, combine that with old-fashioned keyword search using BM25, fuse the two rankings together, and run everything through a reranker before generating the answer.

**Mode two is Graph RAG.** Instead of embeddings, I extract entities and relationships from the documents and store them in a Neo4j knowledge graph. Retrieval here works by walking the graph — who relates to whom, what policy governs what — rather than by similarity. Every node and edge in that graph carries its source page and section, so provenance is built in from the start.

**Mode three is PageIndex** — this is the most unusual one. It's a vectorless, reasoning-based approach. Instead of chunking and embedding, it builds a hierarchical tree index of the document — think of it like a smart, AI-readable table of contents — and the LLM *reasons* its way down the tree to find the right section, the same way a human would flip to a chapter and then a subsection. No embeddings, no vector database involved in retrieval at all.

All three modes share the same generation model, the same provenance-mapping logic, and the same citation-faithfulness checker, so when I compare them, the *only* variable that changes is the retrieval method itself.

[PAUSE]

The corpus I'm testing on is **12 real institutional documents** — a university Faculty Handbook plus eleven policy documents: procurement, data privacy, information security, conflict of interest, export control, and so on. It's a bounded, realistic enterprise document set, not a toy example.

## 4. The Four Contributions (2 minutes)

The thesis makes four contributions.

**Contribution one** is exact provenance tracking — every claim the system makes is traceable not just to a document, but to the page number, the section heading, and the specific span of text that supports it.

**Contribution two** is a citation faithfulness classifier. Every citation gets graded **Green, Yellow, or Red** — Green means fully supported, Yellow means partially supported with some drift or overgeneralization, Red means unsupported or outright hallucinated. This is graded by an LLM judge, and I'm now in the process of validating that judge against real human graders — more on that shortly.

**Contribution three** is the ablation study — systematically comparing all three retrieval paradigms, and the individual components inside each one, across different categories of questions: factual, relational, multi-hop reasoning, and unanswerable questions designed to test whether the system knows when to say "I don't know."

**Contribution four**, which is a bonus if time allows, is an **agentic routing layer** — instead of picking one retrieval mode and using it for everything, can an agent look at a question and automatically pick the best mode for it? I have strong early evidence this works, which I'll show you.

## 5. Current Status — What's Actually Working (2-3 minutes)

So where does the project actually stand today?

All three retrieval modes are fully built and working end-to-end, with a working API and a demo interface where you can ask the same question across all three modes and compare the answers side by side, complete with color-coded citations and click-to-source provenance.

I've built **two separate, fully verified 100-question benchmarks** against this corpus. Every answerable question's expected answer was checked against an exact quote in the source document — not approximated, an exact, verifiable substring. Every unanswerable question was confirmed to have no answer anywhere in the corpus. That's 200 hand-verified question-answer pairs total, covering categories like local facts, relational questions, multi-hop reasoning across documents, negation and scope traps, numeric and enumeration questions, and deliberately unanswerable questions to test honest refusal.

[PAUSE]

## 6. Key Results (3-4 minutes)

Now, the results — and this is where it gets interesting.

In the very first full evaluation, the gap between the three modes was large: **PageIndex scored 86 out of 100, Normal RAG scored 74, and Graph RAG scored only 48.** Graph RAG was clearly the weak point.

So I ran an improvement program specifically on Graph RAG — without touching the underlying database, purely on the retrieval logic — adding multiple lexical and structural retrieval channels working together. That brought Graph RAG from **48 up to 68 out of 100**, and on a separate, noise-free retrieval-only metric, its hit rate went from **71 percent up to 92 percent**. Citation faithfulness improved too — fully-supported citations went from 74 percent up to 87 percent, and hallucinated citations dropped from 7 percent down to just 1 percent.

After that improvement, I built a **second, completely fresh 100-question benchmark** — zero overlap with the first one, with question categories specifically designed around what a routing agent would need to distinguish. On this fresh benchmark, the three modes are now much closer: **PageIndex 91, Graph RAG 78, Normal RAG 77.**

[PAUSE]

But the most interesting finding isn't the overall score — it's *why* the gap exists. When I broke results down by question type, I found that on cross-document questions — where the answer requires combining information from two different policies — all three systems actually **retrieve** the right pages almost every time. But Normal RAG's language model only manages to **correctly synthesize an answer** from that retrieved information **1 time out of 10**. PageIndex gets it right **10 out of 10**.

So the real story isn't "PageIndex retrieves better." It's that **retrieval is not the bottleneck — synthesis is.** Finding the evidence and reasoning across it are two different skills, and the three paradigms are not equally good at the second one. I think that's a genuinely interesting empirical finding for the RAG literature, not just a system-building result.

On the other side, Graph RAG and Normal RAG **win** on relational and numeric questions, and they do it at roughly a quarter of the cost and a fifth of the latency of PageIndex. So no single mode wins everything — which is exactly the case for building an agent that picks the right tool for the right question. A simple type-based router, just picking the best mode per category, projects to **about 95 out of 100** — better than always using the best single mode — at roughly **30 percent lower cost.**

## 7. What I Just Finished — Ablation Study + Statistical Rigor (2 minutes)

Most recently, I completed a full **ablation study with statistical significance testing** — this directly responds to feedback from Professor Ahmed after I shared an earlier summary.

I ran **15 separate configurations**, breaking each retrieval mode down into its individual components, each tested on the full 100-question set, and then ran paired statistical tests — McNemar's test for correctness, the Wilcoxon signed-rank test for latency and citation quality, and bootstrap confidence intervals on every comparison — so I'm not just reporting which number is bigger, I'm reporting whether the difference is statistically meaningful.

A few honest, somewhat surprising findings came out of this. For Normal RAG, only the jump from keyword-only to dense vector search is statistically significant — adding BM25 fusion, reranking, or a different chunking strategy on top of dense retrieval did **not** produce a statistically significant accuracy gain on this benchmark. For Graph RAG, one component — the direct chunk-text search channel — accounts for almost the entire improvement; the graph-traversal and ranking refinements on top of it don't move accuracy significantly on their own. And feeding the entire corpus directly into the model's context window — the "just use a bigger context window" alternative people often suggest — is significantly **worse** than all three retrieval methods, and **costs about $48 per hundred questions**, compared to under three dollars for the most expensive real method.

## 8. Responding to Feedback — Where Things Stand (1-2 minutes)

Professor Ahmed gave me seven specific recommendations after reviewing an earlier summary. Here's where each one stands:

Question-type breakdown tables — **done.** Cost and latency tradeoff analysis — **done.** The ablation study I just described — **done.** Statistical significance testing — **done.** Naming and benchmark clarity in the write-up — **fixed.**

Two remain. **Human validation** — right now, all my correctness and faithfulness grading is done by an LLM judge, and I need real human annotators to independently grade a sample of answers, so I can report how well that judge agrees with actual people. I'm setting that up now. And **a second document corpus** — right now everything is one university's documents, and to avoid this reading as a single case study, I need a second, independent enterprise-style document collection to show the findings generalize. I'm actively sourcing that.

## 9. What's Left (1-2 minutes)

So, concretely, what's left before this is submission-ready: the human annotation pass to validate the judge, the second corpus to prove generalization, building out the agentic routing layer as the bonus contribution — the evidence already strongly supports it — and then writing up the actual thesis chapters: related work, methodology, implementation, and the evaluation chapter, which is largely going to be the results I've just shown you, formalized with the statistical tests already in hand.

## 10. Closing (30 seconds)

To summarize in one sentence: the system works end-to-end across three genuinely different retrieval paradigms, the head-to-head comparison shows that **no single approach wins everywhere — the real differentiator is synthesis, not retrieval — and a simple routing strategy already beats any single mode at lower cost.** That's the core finding the rest of the thesis builds on.

Thank you — happy to take questions, or go deeper into any of the results.

---

## Anticipated Questions (prep notes, not part of the script)

- **"Why three modes, not just the best one?"** → The ablation study itself is a contribution — nobody else has done a controlled, same-corpus, same-LLM comparison of vector vs. graph vs. reasoning-based retrieval. The differences by question type are the finding.
- **"Isn't using an LLM to judge its own answers circular?"** → That's exactly why the human-annotation task (Rec 2) exists — to measure agreement and report Precision/Recall/F1 of the LLM judge against real humans.
- **"PageIndex is much slower — is the accuracy worth it?"** → Per-type cost analysis already answers this: PageIndex is worth it only for cross-document and multi-hop questions; for everything else, Graph/Normal RAG win on cost *and* accuracy. That's the router's whole justification.
- **"How do you know your test questions are actually answerable/unanswerable correctly?"** → Every answerable quote was verified as an exact substring in the source document; every unanswerable one was confirmed absent from the entire 12-document corpus — done twice, across two independently-built 100-question sets.
- **"Will the second corpus need everything re-built?"** → No — the architecture is already corpus-agnostic; it just needs the new documents ingested into the same three pipelines.
