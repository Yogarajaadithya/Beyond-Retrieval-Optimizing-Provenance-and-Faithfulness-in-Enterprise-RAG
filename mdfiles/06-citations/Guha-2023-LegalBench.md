# Guha et al. 2023 — LegalBench

**Tags**: #citation

## BibTeX

```bibtex
@inproceedings{guha2023legalbench,
  title={LegalBench: A Collaboratively Built Benchmark for Measuring Legal Reasoning in Large Language Models},
  author={Guha, Neel and Nyarko, Julian and Ho, Daniel E. and R{\'e}, Christopher and Chilton, Adam and Narayana, Aditya and Chohlas-Wood, Alex and Peters, Austin and Waldon, Brandon and Rockmore, Daniel N. and others},
  booktitle={Advances in Neural Information Processing Systems (NeurIPS) Datasets and Benchmarks Track},
  year={2023},
  url={https://arxiv.org/abs/2308.11462}
}
```

## Summary

LegalBench is the most influential 2023 benchmark for legal reasoning in LLMs — a collaboratively-built collection of **162 IRAC-style tasks** (Issue, Rule, Application, Conclusion) covering classification, entailment, summarization, and rule-application.

## Why we cite it

### As evidence that rule-extraction is an unaddressed evaluation gap

The most important thing about LegalBench for our thesis is **what it does NOT include**:

> "LegalBench's 162 tasks test *application* of rules supplied as input — there is **no task that asks a model to convert paragraphs of policy into structured IF-THEN rules**."

This is direct evidence that even in 2023, **the field had not converged on how to evaluate body-text rule extraction**. By 2026, this is still true — the most recent papers in this space (De Jure, Datla P2T, GraphCompliance) all explicitly state that no established benchmark exists for the task.

The thesis can claim: *"As of 2023, the most influential legal-LLM benchmark (LegalBench) explicitly tests rule application but not rule extraction. As of 2026, no widely-adopted benchmark for body-text rule extraction has emerged — direct evidence that the field has not converged on how to evaluate the task."*

### As context for what IS evaluated in legal NLP

LegalBench's task structure tells us what the field considers tractable:
- Classification ("is this clause a confidentiality clause?")
- Entailment ("does fact X satisfy rule Y?")
- Summarization ("what does this contract say?")
- Application ("given rule R and fact F, what's the conclusion?")

**Rule extraction is conspicuously absent.** This omission, combined with the deep research findings on production systems falling back to vector retrieval for body text, supports our [[Body-Text-Rule-Limitation]] claim.

## What the thesis cites it for specifically

1. **Related Work chapter**: position LegalBench as the most-cited legal-LLM benchmark of 2023, then note the rule-extraction gap
2. **Limitations chapter**: cite when arguing that the body-text-rule extraction limitation is paradigm-level and field-recognized (via the absence of established benchmarks)
3. **Future Work**: cite when proposing a "policy-to-rule" benchmark would itself be a contribution

## Quotable framing

For the thesis (paraphrased from our analysis):

> "Even LegalBench (Guha et al. 2023), the most-collaboratively-built benchmark for legal reasoning in LLMs, evaluates rule *application* rather than rule *extraction* — confirming that the rule-extraction task has not converged on a community-standard evaluation."

## Related concepts

- [[Body-Text-Rule-Limitation]]
- [[Query-Archetype-Taxonomy]] — analogous taxonomy for our domain

## See also

- [[Chung-2026-GraphCompliance]] — proposes a new benchmark (GCS-300, unreleased) for the rule-extraction gap LegalBench leaves
- [[Horner-2025-Legal-Formalization]] — uses a different curated corpus (Australian TCP Code) instead of LegalBench
- Research: [[Body-Text-Rule-Extraction-Research-2026-05-13]]
