# Decision: Skip DeBERTa NLI as Secondary Citation Validator

**Tags**: #decision

## Status

✅ Accepted; `nli_validator.py` remains as stub but is not wired into the pipeline.

## Date

2026-04-14

## Context

The original thesis design (per CLAUDE.md Tech Stack) included a secondary citation validator using DeBERTa (`microsoft/deberta-large-mnli`) for Natural Language Inference (NLI). The idea: alongside the GPT-5.4 LLM-as-judge for G/Y/R grading ([[Citation-Faithfulness-Grading]]), run a small NLI model to provide a deterministic "second opinion" on claim-source entailment. Agreement between LLM judge and NLI would increase confidence; disagreements would flag edge cases.

After initial implementation work began, several factors led to reconsideration:

1. **G/Y/R grading already handles nuanced cases** — the three-class scheme captures partial-support cases (YELLOW) that binary NLI models struggle with
2. **RAGAS faithfulness already provides a continuous baseline** — running NLI alongside RAGAS is redundant for "is this claim supported?"
3. **Adding a deep-learning model dependency adds complexity** — DeBERTa is 400+ MB, requires PyTorch, adds inference latency, and is yet another model to manage
4. **Validation against humans (planned) is the real authoritative check** — not a smaller deep-learning model

## Decision

Skip the DeBERTa NLI validator. Rely on:
- **GPT-5.4 as primary judge** for G/Y/R grading per citation
- **RAGAS** for aggregate faithfulness + answer relevancy scores
- **Human-annotated ground truth** (50–100 G/Y/R pairs, pending) as the validator-of-the-validator

The `nli_validator.py` file may exist as a stub but is not used in the pipeline. Removed from active dependencies.

## Alternatives Considered

| Alternative | Rejected because |
|---|---|
| **DeBERTa NLI as required second opinion** | Adds dependency + latency for marginal value over G/Y/R + RAGAS |
| **NLI as fallback when GPT judge times out** | Failure mode is rare; not worth the complexity |
| **Smaller NLI model (e.g., distilbart-mnli)** | Same complexity argument |
| **Cross-judge with Claude as secondary LLM** | Better than NLI for partial-match cases; still planned as a bias-probe experiment |

## Consequences

### Positive
- Reduced project complexity
- Fewer model dependencies in `requirements.txt`
- Smaller install footprint
- Faster query latency (no NLI inference call)

### Negative / Constraints
- Single-judge risk on the G/Y/R grade (mitigated by human annotation + planned cross-judge experiments)
- Tech stack table in CLAUDE.md still lists DeBERTa — inconsistency until manually cleaned up (noted in [memory.md](../../memory.md))

### Validation strategy for the validator

Per [[Citation-Faithfulness-Grading]], the planned validation strategy is:
- 50–100 human-annotated G/Y/R pairs (`data/test_set/human_annotations.json`, pending)
- Report P/R/F1 per class against human labels
- Cross-judge with Claude as a bias-probe (separate from NLI)
- Test-retest reliability + position bias probes

These add up to a more rigorous validation than a smaller NLI model would have provided.

## Related decisions

- [[2026-04-14_three-class-faithfulness-grading]] — the parent design choice this constrains

## Related concepts

- [[Citation-Faithfulness-Grading]]
