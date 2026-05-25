# Decision: Three-Class (G/Y/R) Faithfulness Grading

**Tags**: #decision #thesis-finding

## Status

✅ Accepted; implemented in [`src/validation/citation_validator.py`](../../src/validation/citation_validator.py).

## Date

2026-04-14 (foundational thesis design choice)

## Context

Faithfulness evaluation is a known challenge in RAG systems. Standard approaches:
- **Binary** (supported / not supported) — e.g., basic claim-checking
- **Continuous** (0–1 score) — e.g., RAGAS faithfulness

The professor specifically requested **three-class grading** (Green / Yellow / Red) as Contribution #2 of the thesis. The rationale:

- **Binary loses partial-support cases.** A claim like "1 in 23 children in the world have X" derived from a source that says "1 in 23 children in the US have X" is *not* unsupported — it's based on the source but with a scope shift. Binary forces this into "supported" or "unsupported," neither of which captures the failure mode.
- **Continuous 0–1 scores are hard to interpret.** A 0.6 faithfulness score gives no actionable insight; a YELLOW grade does (review needed).
- **Three classes map to actionable behavior.** GREEN → trust; YELLOW → review; RED → reject/retry. Useful for future agentic self-correction.

## Decision

Implement a three-class citation faithfulness classifier:

| Class | Definition |
|---|---|
| 🟢 **GREEN** | Claim is **directly and completely** supported by the cited source |
| 🟡 **YELLOW** | Claim is **partially** supported — scope shifts, generalizations, minor inaccuracies, modifications |
| 🔴 **RED** | Claim has **no basis** in the cited source or **contradicts** it |

Each `[Source N]` citation in a generated answer is independently graded. The validator is GPT-5.4 as an LLM-as-judge ([[2026-04-14_skip-deberta-nli-validator]]).

To address the "why not continuous?" examiner challenge, **also compute a continuous 0–1 score alongside** and report the correlation in the thesis (planned, see [[Continuous-Faithfulness-Score]] in 01-concepts — pending).

## Alternatives Considered

| Alternative | Rejected because |
|---|---|
| **Binary (supported/unsupported)** | Loses Yellow class — fails to capture scope-shift / partial-support failures |
| **Continuous 0–1 only** | Hard to interpret per-citation; loses failure-mode taxonomy |
| **Four-class (Green / Yellow-major / Yellow-minor / Red)** | More precise but harder for human annotators to apply consistently |
| **Both 3-class AND continuous** | This is what we chose — three-class as primary, continuous reported alongside |

## Consequences

### Positive
- Captures partial-support failures invisible to binary or RAGAS
- Per-citation grades (not just per-answer aggregate)
- Maps cleanly to actionable agent behavior in future work
- Differentiates thesis from existing RAG evaluation literature (RAGAS, ARES, etc.)

### Negative / Constraints
- Requires validation against human annotations to be defensible — pending
- Adds one LLM call per query (citation validation)
- Three-class label boundary (Y vs G vs R) requires careful prompt engineering and human inter-annotator agreement studies

## Validation strategy

The validator is itself an LLM. To make G/Y/R defensible:

1. **50–100 human-annotated G/Y/R pairs** (pending: `data/test_set/human_annotations.json`)
2. **Per-class P/R/F1 against human labels**
3. **Bias probes** (planned):
   - Position bias (does Source 1 get harsher grades?)
   - Self-preference bias (does GPT-5.4 prefer its own outputs?)
   - Test-retest reliability (same input, same grade?)
   - Cross-judge with Claude
4. **Inter-annotator agreement** (Cohen's kappa) on human labels

These were strongly recommended by the earlier deep research thread on validator validation.

## Examiner-proofing this contribution

| Question | Answer |
|---|---|
| "Why three classes, not continuous?" | Yellow captures partial-support; continuous score reported alongside, correlation shown |
| "How do you validate the validator?" | Human-annotated ground truth + P/R/F1 + bias probes |
| "How is this different from RAGAS?" | Binary + aggregate → three-class + per-citation + human-validated |
| "Why GPT-5.4 as judge?" | Handles nuanced partial-match cases; rigorously evaluated against humans |

## Related decisions

- [[2026-04-14_skip-deberta-nli-validator]] — closes off the NLI second-opinion path; commits to LLM judge

## Related concepts

- [[Citation-Faithfulness-Grading]]
