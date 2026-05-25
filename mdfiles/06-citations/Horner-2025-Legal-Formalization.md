# Horner et al. 2025/26 — Legal Text Formalization with LLMs

**Tags**: #citation

## BibTeX

```bibtex
@article{horner2025legal,
  title={Toward Robust Legal Text Formalization into Defeasible Deontic Logic using LLMs},
  author={Horner, ... and Mateis, ... and Governatori, ... and Ciabattoni, ...},
  journal={arXiv preprint arXiv:2506.08899},
  year={2025},
  url={https://arxiv.org/abs/2506.08899}
}
```

(Exact title + author list to be verified against final published version.)

## Summary

Benchmarks state-of-the-art LLMs on extracting **defeasible deontic logic rules** from real regulatory text — specifically the **Australian Telecommunications Consumer Protections Code**. Compares to the 2016 Dragoni baseline (Dragoni, Villata, Rizzi, Governatori, "Combining NLP Approaches for Rule Extraction from Legal Documents," MIREL @ JURIX 2016).

**Reports** the highest credible accuracy number for full conditional-rule extraction on real regulatory text:

> **Precision = 80.6%, Recall = 69.2% (≈74 F1)**

Achieved with fine-tuned GPT-4o, heavy prompt engineering, and iterative refinement on a single curated corpus.

## Why we cite it

### As the strongest available extraction-accuracy benchmark

This is the **single most defensible number** the thesis can quote for "best published full-rule extraction accuracy on real regulatory text." Most prior numbers (LegalBench, LexGLUE) measure something else entirely — *rule application*, classification, or hand-translated benchmarks.

Horner et al. specifically:
- Real regulatory text (not synthetic)
- Full conditional rule extraction (not just entity matching)
- Comparable to 2016 baseline (Dragoni et al.) — shows ~6 years of progress
- Heavy prompt engineering — represents the practical ceiling under current techniques

### As caveat against over-optimism

Even at the state-of-the-art:
- **80.6% precision / 69.2% recall** — meaningful but far from solved
- **Single curated corpus** — does not generalize
- **Has not been replicated** by independent groups
- **Requires heavy prompt engineering + fine-tuning + iterative refinement**

If we ran an extraction prompt on our 3 docs cold (no fine-tuning, no domain corpus), the realistic expected accuracy per the deep research is **60–80% population-level** — consistent with Horner et al.'s ceiling.

## What the thesis cites it for specifically

1. **Related Work chapter**: as the strongest published accuracy on the rule-extraction task
2. **Limitations chapter**: cite the 74 F1 number as the practical ceiling — even SOTA misses ~25% of rules
3. **Methodology / Future Work**: cite when proposing the optional Rule-entity validation experiment ("we expect 60–80% per the literature")
4. **Discussion**: cite when contrasting Graph RAG's structural limitation vs Vector/PageIndex's chunk-text retrieval

## How it informs the optional validation experiment

Per [[Body-Text-Rule-Extraction-Research-2026-05-13]], a 1-day validation experiment could:
1. Add a "Rule" entity type to our extraction prompt
2. Re-extract Doc 3 (where the 2/3-vote rule lives)
3. Measure whether the rule is captured at all

Expected outcome: **60–80% probability of capturing the 2/3-vote rule on first pass** with a well-structured prompt. Population-level accuracy on all conditional rules in the doc: lower, consistent with Horner et al.

If the experiment shows our extraction is in the 60–80% range, that *empirically validates* the literature's prediction — a thesis-strengthening result framed as "we verified the literature's prediction."

## Quotable findings

The deep research summary cites Horner et al. for:
- "the highest credible accuracy number for full conditional-rule extraction on real regulatory text"
- That the 80.6/69.2 is achievable only with "fine-tuned GPT-4o, heavy prompt engineering, and iterative refinement"
- "It does not generalize and has not been replicated"

## Related concepts

- [[Body-Text-Rule-Limitation]] — the limitation this paper benchmarks
- [[Graph-RAG-Paradigm]]

## See also

- [[Chung-2026-GraphCompliance]] — complementary SOTA approach citation
- [[Niklaus-2018-OpenIE-Survey]] — foundational OpenIE survey
- Research: [[Body-Text-Rule-Extraction-Research-2026-05-13]]
