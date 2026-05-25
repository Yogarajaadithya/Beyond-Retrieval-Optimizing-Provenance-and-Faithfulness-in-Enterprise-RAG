# Research Summary: Body-Text Rule Extraction Into Knowledge Graphs (Round 2)

**Tags**: #research

## Source

Full transcript: [`docs/research_2026_05_13_body_text_rule_extraction.md`](../../docs/research_2026_05_13_body_text_rule_extraction.md) (24 KB, Claude Deep Research with web search + extended thinking, 2026-05-13).

## Research question

After [[Graph-RAG-At-Scale-Research-2026-05-13|Round 1]] established that our system has both an engineering bug AND a paradigm limitation, we asked Round 2: is the **paradigm limitation** ([[Body-Text-Rule-Limitation]]) genuinely unsolved, or is there a 2024–2026 technique that meaningfully addresses it?

## Verdict (one sentence)

> "As of May 2026, **no published technique reliably extracts clause-form conditional rules from policy/regulatory body text into a knowledge graph at retrieval-grade quality**."

The research is firm and convergent — this is a real, citable, open problem.

## Best published number

> **Horner, Mateis, Governatori, Ciabattoni** ([[Horner-2025-Legal-Formalization]], arXiv:2506.08899, 2025/26): Precision = 80.6%, Recall = 69.2% (≈74 F1) on full conditional-rule extraction from the **Australian Telecommunications Consumer Protections Code**.

Caveats: single curated corpus, fine-tuned GPT-4o, heavy prompt engineering, iterative refinement. Has not been replicated; does not generalize.

## State of the art on legal/regulatory rule extraction

The literature is "a graveyard of partial solutions":

- **LegalBench** ([[Guha-2023-LegalBench]]): 162 IRAC-style tasks; **no task asks for paragraph-to-rule extraction** — tests rule *application*, not rule *extraction*
- **LexGLUE**: pure classification — zero rule-extraction tasks
- **SARA** (statutory reasoning, arXiv:2102.06762): rules hand-translated into Prolog; extraction side is **entirely manual**
- **Catala** (arXiv:2103.03198): production deployment in French government (DGFIP/CNAF) — **only manual lawyer+engineer co-encoding** is audit-grade

Two newer pipelines (April–December 2025):
- **De Jure** (Guliani et al., Vanguard, arXiv:2604.02276) — HIPAA + EU AI Act; ≥90% per-criterion *after iterative LLM-as-judge repair*; pairwise RAG preference scores only
- **Datla P2T** (arXiv:2512.04408) — explicitly states "there are no established benchmarks for policy-to-rule translation"

OpenIE lineage **explicitly fails on conditionals** — [[Niklaus-2018-OpenIE-Survey]] foundational, modern neural OpenIE (OpenIE6, DetIE, OK-IE) all hovering at ~52–53 F1 on CaRB, emitting flat triples and dropping conditionals.

## How production Graph RAG systems "handle" rule capture

Spoiler: **they don't**. Every production system surveyed uses one of two impoverished schemas:

| System | Approach to rules |
|---|---|
| **Microsoft GraphRAG** | `extract_claims` workflow — `(subject, object, claim_type, claim_status, dates, description, source)`. **No antecedent/consequent slot**. **Off by default**. |
| **AWS GraphRAG Toolkit** | "Lexical graph — repository of statements. … extraction will always be messy." Antecedent-consequent link lost. |
| **LightRAG, HippoRAG, KGGen, LinkedIn customer-service** | Flat-triple-plus-descriptions; no rule capture |
| **RAGulating Compliance** (Agarwal et al. 2025) | Explicitly opts for "who-did-what-to-whom" flat triples + source-text co-storage |

Microsoft's documentation says it plainly:

> "claim extraction is optional and turned off by default … because claim extraction generally requires prompt tuning to be useful"

## Two 2025 research prototypes that schematize conditions

### GraphCompliance ([[Chung-2026-GraphCompliance]], ACM WWW 2026)

Strongest match to our problem:
- Builds a **Policy Graph** of *Compliance Units* — `{subject, constraint, context, condition}` four-tuples
- Cross-reference edges + decision-tree branching
- Aligned against a runtime Context Graph by a deterministic Compliance Gate before invoking judge LLM
- **On GCS-300 (300 GDPR scenarios): +4.1 to +7.2 pp micro-F1** over LLM-only, vanilla RAG, and GraphRAG baselines

Caveats: `condition` slot is text-valued, final judgment by LLM, benchmark unreleased due to ethics constraints, one statute in one jurisdiction.

### Compliance-to-Code (Li et al., arXiv:2505.19804, May 2025)

Same four-element Compliance Unit decomposition on Chinese financial regulations, compiling to executable Python. **Gold-standard CUs human-curated** — not evidence LLM extraction alone produces them reliably.

## Prompt engineering reality

The hypothesis "the failure is in the prompt, not the paradigm" is **partially correct but incomplete**.

Empirical anchors for accuracy with specialized prompts:
- **Sadowski & Chudziak** (arXiv:2506.16335): o1 = 0.929 F1 on LegalBench hearsay (rule *application*)
- **De Jure**: ≥90% per-criterion *after iterative judge-repair*
- **Chain of Logic** (Servantez et al., ACL Findings 2024): 70–90% on Diversity Jurisdiction subtasks — same conjunctive consequent structure as 2/3-vote
- **Text2MDT** medical decision tree extraction: **40–60% full-tree accuracy** — closest analog to extracting a branching rule
- **SaulLM-7B/54B/141B**: legal-pretrained gives ~6% gain, **doesn't beat well-prompted GPT-4-class**

**Realistic estimate for the 2/3-vote rule with tuned GPT-5.4 prompt**: ~80–90% first-pass for *that specific rule*; **60–80% at population-level** across all conditional rules in the corpus.

## Strongest evidence the problem is unsolved

Four independent lines of work converge:

1. **Horner et al. 2025/26** ([[Horner-2025-Legal-Formalization]]): names 80.6/69.2 as the new SOTA on real regulatory text — modest absolute performance even with heavy engineering
2. **De Jure** + **Datla P2T**: both state **no established benchmark exists** for policy-to-rule translation
3. **GraphCompliance**: top-tier 2026 paper specifically targeting this; gains only +4.1 to +7.2 pp — if it were nearly solved, gains would be larger
4. **Microsoft GraphRAG documentation**: claim extraction "off by default … requires prompt tuning to be useful"

## Recommendation for the thesis

**Option (a) — accept and cite as paradigm-level limitation**, optionally with a small validation experiment (lightweight version of option b).

Reasoning:
- Option (c) "adopt a published technique" fails — GraphCompliance/Compliance-to-Code are unreleased prototypes targeting different domains; reimplementation cost not justified for a master's thesis
- Option (d) "hybrid retrieval routing around the graph" is what every production system already does — would collapse Graph RAG arm into Vector RAG
- Option (b) "better extraction prompt" would frame thesis as "we tried to fix it and achieved X% accuracy" — weaker than "we observed a paradigm-level limitation consistent with the literature"

The strongest thesis position: cite the literature, present the 2/3-vote failure as a worked example, note PageIndex's hierarchical-reasoning approach naturally **avoids** this limitation by structural navigation.

## Citation stack for the thesis

| # | Citation | What it establishes |
|---|---|---|
| 1 | [[Chung-2026-GraphCompliance]] | Authoritative recent SOTA |
| 2 | [[Horner-2025-Legal-Formalization]] | Best extraction-accuracy number |
| 3 | Microsoft GraphRAG documentation | Production-system admission |
| 4 | [[Guha-2023-LegalBench]] | Benchmark gap: field hasn't converged on how to evaluate |

## A positive thesis finding emerges

> "PageIndex's hierarchical-reasoning approach is implicitly positioned as a paradigm that **avoids the failure mode entirely** by navigating to the right section rather than requiring rules to be pre-lifted into structure."

This is a **publishable thesis finding** — the three paradigms have fundamentally different mechanisms for handling clause-form rules, and Graph RAG's limitation is structural, not implementation.

Vector RAG retrieves the chunk → LLM reads the rule directly. PageIndex navigates to the section → reads the rule from raw text. Graph RAG cannot represent the rule as graph structure → fails systematically.

## Related concepts

- [[Body-Text-Rule-Limitation]]
- [[Graph-RAG-Paradigm]]
- [[PageIndex-Paradigm]]
- [[Hybrid-Graph-Vector-Retrieval]]

## See also

- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]] (Round 1 — entity disambiguation)
- Decision: [[2026-05-13_lexical-graph-rework-option-b]] (only the engineering half being fixed)
- Finding: [[2026-05-13_2-3-vote-query-failure-trace]] (worked example)
- Full transcript: [`docs/research_2026_05_13_body_text_rule_extraction.md`](../../docs/research_2026_05_13_body_text_rule_extraction.md)
