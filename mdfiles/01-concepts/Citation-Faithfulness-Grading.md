# Citation Faithfulness Grading (G/Y/R)

**Tags**: #thesis-finding #provenance #decision

## Definition

**Citation faithfulness grading** is the thesis's three-class classifier for how well an LLM-generated claim is supported by its cited source. Each `[Source N]` citation in a generated answer is independently graded:

- **GREEN** — claim is **fully supported** by the cited source (direct and complete backing)
- **YELLOW** — claim is **partially supported** (scope shifts, minor inaccuracies, modifications — e.g., "1 in 23 children in the world" when source says "1 in 23 in the US")
- **RED** — claim is **unsupported** or **contradicted** by the cited source (hallucinated)

The validator is itself an LLM (GPT-5.4 as judge). To address the obvious circularity, the thesis includes a **human-annotated ground-truth subset** (50–100 labeled pairs) to validate the validator and report Precision/Recall/F1 per class.

## Why three classes (not binary, not continuous)

Most prior work uses binary (supported/unsupported) or continuous (0–1 score). Three classes were chosen because:

1. **The Yellow class captures a real-world failure mode** that binary misses: claims that are *based on* the source but subtly wrong (scope shift, generalization, partial omission). RAGAS-style binary faithfulness lumps these with hallucinations.
2. **Continuous scores are hard to interpret** and lose the failure-mode taxonomy. A 0.6 score gives no actionable insight; a YELLOW grade does.
3. **Three classes map naturally to action**: GREEN → trust; YELLOW → review; RED → retry/reject. The forthcoming self-correction layer ([[Cross-Doc-Conflict-Detection]] and future agentic routing) uses these as triggers.

Examiner-anticipated objection ("Why not continuous?") is addressed in the thesis by computing a **continuous 0–1 score alongside G/Y/R** and reporting their correlation. See [[Continuous-Faithfulness-Score]] (planned).

## How we use it

Implementation: [`src/validation/citation_validator.py`](../../src/validation/citation_validator.py). See [[Citation-Validator-G-Y-R]] for code-anchored details.

End-to-end flow:
1. Answer LLM produces text with `[Source N]` markers
2. Citation validator extracts each `[Source N]` reference + its associated claim text
3. One GPT-5.4 call ("judge") receives:
   - The answer text (with citations)
   - All retrieved source blocks with full content
4. Judge returns JSON: `[{claim, source_num, grade: GREEN|YELLOW|RED, reason}, ...]`
5. Results stored async (background task) and returned to the frontend via the `/evaluate/{query_id}` endpoint

Frontend displays each citation color-coded by its grade. See [[Frontend-Comparison-UI]].

## Why this matters for the thesis

The G/Y/R classifier is **Contribution #2** of the thesis (per CLAUDE.md). It addresses the examiner-anticipated question:

> "How is this different from RAGAS?"

RAGAS reports binary faithfulness and an aggregate score. The thesis adds:
- Three-class grading capturing partial-support failures
- Per-citation grades (not just per-answer aggregate)
- Validation against human-annotated ground truth (50–100 pairs)
- Continuous score reported alongside for the "why not continuous?" rebuttal

The thesis can claim: "We extend faithfulness evaluation with a three-class scheme that captures partial-support failures invisible to RAGAS, and we validate the LLM judge against human annotators with reported P/R/F1 per class."

## Validating the validator (the harder problem)

GPT-as-judge is itself fallible. To make the G/Y/R claim defensible, the thesis plans:

1. **50–100 human-annotated G/Y/R pairs** (stored in `data/test_set/human_annotations.json` — pending)
2. **Report per-class Precision/Recall/F1** against human labels
3. **Probe known LLM-judge biases**:
   - Position bias — does Source 1 get harsher grades than Source 5?
   - Self-preference bias — does GPT-5.4 grade its own outputs more leniently?
   - Test-retest reliability — same input twice, same grade?
   - Inter-judge agreement — cross-judge with Claude as second judge
4. **Inter-annotator agreement** (Cohen's kappa) on the human-labeled subset

The deep research from earlier sessions strongly recommends this level of validation rigor — see Q-judge-validation in the broader research thread.

## Validation status

- ⏳ Human annotations: pending (planned ~50-100 pairs)
- ⏳ P/R/F1 per class: pending
- ⏳ Position/self-preference/reliability probes: pending
- ✅ The validator works end-to-end on individual queries (visible in frontend)

## Examiner-proofing this contribution

| Question | Answer |
|---|---|
| "Why three classes, not continuous?" | Yellow captures partial-support failures invisible to binary or continuous; continuous score reported alongside, correlation shown |
| "How do you validate the validator?" | Human-annotated ground truth (50–100 pairs); P/R/F1 per class; bias probes (position, self-preference, test-retest) |
| "How is this different from RAGAS?" | RAGAS is binary + aggregate; this is three-class + per-citation + human-validated |
| "Why GPT-5.4 as judge?" | LLM judge handles nuanced partial-match cases; rigorously evaluated against humans for thesis defensibility |

## Citations

- [[RAGAS-Documentation]] — the binary-faithfulness baseline being extended
- LLM-as-judge methodology references (to be added when surveyed for thesis)

## Related concepts

- [[Continuous-Faithfulness-Score]] (planned) — continuous variant computed alongside
- [[Cross-Doc-Conflict-Detection]] — uses G/Y/R grades as triggers
- [[Vector-RAG-Paradigm]], [[Graph-RAG-Paradigm]], [[PageIndex-Paradigm]] — all three are evaluated by this validator

## See also

- Implementation: [[Citation-Validator-G-Y-R]]
- Decision: [[2026-04-14_skip-deberta-nli-validator]] (decided GPT-5.4 alone was sufficient)
- Frontend: [[Frontend-Comparison-UI]]
