# Chung et al. 2026 — GraphCompliance

**Tags**: #citation

## BibTeX

```bibtex
@inproceedings{chung2026graphcompliance,
  title={GraphCompliance: Aligning Policy and Context Graphs for LLM-Based Regulatory Compliance},
  author={Chung, ... and Ko, ... and Yoo, ... and Onizuka, ... and Kim, ... and Kim, ... and Shin, ...},
  booktitle={Proceedings of the ACM Web Conference 2026},
  year={2026},
  eprint={2510.26309},
  archivePrefix={arXiv},
  url={https://arxiv.org/abs/2510.26309}
}
```

(Exact author list to be verified against final published version.)

## Summary

The most directly relevant 2026 paper on capturing conditional policy rules in graphs. Proposes a **Compliance Unit** schema (4-tuple: `{subject, constraint, context, condition}`) for policy graphs, aligned at runtime against a **Context Graph** by a deterministic **Compliance Gate** before invoking a judge LLM.

Evaluated on **GCS-300** (300 GDPR scenarios). Reports **+4.1 to +7.2 percentage points micro-F1** over LLM-only, vanilla RAG, and standard Graph RAG baselines.

## Why we cite it

### As the authoritative SOTA reference for [[Body-Text-Rule-Limitation]]

This is the **single most relevant paper** for the body-text rule extraction limitation. It:

1. **Explicitly frames standard Graph RAG's failure** to capture cross-references and decision-tree structure as the motivating problem
2. **Proposes a structured solution** (Compliance Unit schema)
3. **Reports honest, modest empirical gain** (+4.1 to +7.2 pp) — confirming the problem is hard

The fact that a top-tier 2026 conference paper specifically targeting this problem achieves only modest gains is **direct evidence** that this is genuinely unsolved at production quality.

### As validation that our 2/3-vote rule shape is testable

Their Compliance Unit schema would represent our 2/3-vote rule as:

| Field | Value |
|---|---|
| `subject` | university |
| `constraint` | enter contract |
| `context` | supplier affiliated with university employee |
| `condition` | 2/3 Board of Regents vote AND disclosure |

The schema is *sufficient*. The hard part — which Chung et al. demonstrate but only partially solve — is **populating it reliably from raw policy text**.

### Caveats noted in the deep research

- The `condition` slot is **text-valued**, not a structured logical expression
- The final judgment is still made by an **LLM** (not symbolic reasoning over the graph)
- Evaluated on **one statute** (GDPR) in **one jurisdiction**
- The GCS-300 benchmark is **unreleased due to ethics constraints** — can't directly compare our results

These caveats are why even Chung et al.'s sophisticated approach gains only +4.1 to +7.2 pp.

## What the thesis cites it for specifically

1. **Related Work chapter**: as the SOTA reference for "production approaches to body-text rule extraction at multi-doc scale"
2. **Limitations chapter**: as authoritative recent evidence that this is genuinely unsolved
3. **Findings chapter**: directly cited when discussing the [[2026-05-13_2-3-vote-query-failure-trace|2/3-vote failure trace]] and why it's paradigm-level not implementation-specific
4. **Future Work**: as a possible direction (Compliance Unit schema), with note that thesis scope can't reimplement it

## Quotable phrases

The deep research (sourced from this paper):

- Standard Graph RAG fails to capture: **"missed cross-references, broken decision-tree logic, and checklist conflation"**
- These are the three recurrent failure modes the paper identifies

## Related concepts

- [[Body-Text-Rule-Limitation]] — the limitation this paper addresses (partially)
- [[Graph-RAG-Paradigm]]
- [[Lexical-Graph-Schema]] (the *engineering* fix; orthogonal to the *paradigm* fix Chung et al. attempts)

## See also

- [[Horner-2025-Legal-Formalization]] — complementary citation on extraction accuracy
- [[Niklaus-2018-OpenIE-Survey]] — foundational OpenIE survey on dropping conditionals
- Research: [[Body-Text-Rule-Extraction-Research-2026-05-13]]
