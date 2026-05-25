# Niklaus et al. 2018 — OpenIE Survey

**Tags**: #citation

## BibTeX

```bibtex
@inproceedings{niklaus2018survey,
  title={A Survey on Open Information Extraction},
  author={Niklaus, Christina and Cetto, Matthias and Freitas, Andr{\'e} and Handschuh, Siegfried},
  booktitle={Proceedings of the 27th International Conference on Computational Linguistics (COLING)},
  year={2018},
  url={https://aclanthology.org/C18-1326},
  eprint={1806.05599},
  archivePrefix={arXiv}
}
```

## Summary

Foundational 2018 survey of Open Information Extraction (OpenIE) — the task of extracting (subject, predicate, object) triples from unrestricted natural-language text. Reviews the lineage from TextRunner (2007) through ReVerb, OLLIE, ClausIE, Open IE-4/5, and beyond.

The key critique that establishes the **paradigm-level body-text-rule limitation** for our thesis:

> "Open IE systems lack the expressiveness needed for a proper interpretation of complex assertions, since they ignore the context under which a proposition is complete and correct. Thus, they do not distinguish between information asserted in a sentence and information that is only hypothetical or conditionally true."

## Why we cite it

### As the foundational evidence for [[Body-Text-Rule-Limitation]]

This is the **academic precedent** for the body-text-rule problem we identify in [[2026-05-13_2-3-vote-query-failure-trace]]. The 2/3-vote rule — "IF supplier-affiliated-with-employee THEN requires 2/3 vote" — is exactly the kind of *conditional* assertion that OpenIE systems are documented to drop.

Niklaus et al. note (paraphrased from the deep research summary):
- OpenIE drops **conditionals** ("if X then Y")
- OpenIE drops **modality** ("must", "may", "shall")
- OpenIE drops **context** (when an assertion is hypothetical or quoted)

Modern neural OpenIE systems (OpenIE6, DetIE, OK-IE through 2024) **inherit these limitations**: all hover at ~52–53 F1 on CaRB benchmark, all emit flat (s,p,o) triples, all drop antecedent clauses.

### As the 8-year-old precedent showing this is well-known

The fact that this was identified in 2018 — and modern (2024–2026) neural successors still don't solve it — is direct evidence that the limitation is fundamental, not an artifact of older technology.

The thesis can claim: *"This limitation has been documented in the OpenIE literature since at least 2018 (Niklaus et al.) and confirmed in modern LLM-based entity-extraction approaches by 2024–2026 research (Chung et al., Horner et al.)."*

## What the thesis cites it for specifically

1. **Limitations chapter**: foundational citation for [[Body-Text-Rule-Limitation]] — establishes the problem has been recognized since 2018
2. **Related Work chapter**: positions our work in the 7-year arc from OpenIE survey to current SOTA (Chung 2026)
3. **Discussion**: cite when explaining why our [[Entity-Extractor]] cannot lift conditional rules — it's the same paradigm-level limitation as OpenIE, just with LLMs instead of rule-based extractors

## Quotable phrase

The single most quotable line for the thesis Limitations chapter:

> "Open IE systems … do not distinguish between information asserted in a sentence and information that is only hypothetical or conditionally true."

## Related concepts

- [[Body-Text-Rule-Limitation]] — directly grounded in this citation
- [[Graph-RAG-Paradigm]] — the paradigm where this limitation manifests
- [[Entity-Extractor]] — our implementation that inherits the limitation

## See also

- [[Chung-2026-GraphCompliance]] — modern SOTA confirming the limitation persists
- [[Horner-2025-Legal-Formalization]] — best modern accuracy number (~74 F1)
- [[BijldeVroe-2021-MONTEE]] — follow-up work on modality loss
- Research: [[Body-Text-Rule-Extraction-Research-2026-05-13]]
