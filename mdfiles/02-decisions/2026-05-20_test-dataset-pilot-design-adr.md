# Decision: Test-Dataset Pilot Design (14-Question, Author-Verified, Schema-Locked)

**Tags**: #decision #multi-doc

## Status

✅ Accepted; pilot file written to [`data/test_set/test_questions_pilot.json`](../../data/test_set/test_questions_pilot.json). Live-testing in progress; full review pending. Will be revised before scaling to ~100 questions.

## Date

2026-05-20

## Context

The thesis's [[Query-Archetype-Taxonomy|hypothesis-shaped query taxonomy]] (7 archetypes, each predicting a paradigm winner) is in place since the professor's 2026-05-11 correction. The next critical-path step toward the Evaluation chapter is the test dataset itself — without it, no ablation runs, no comparison-table results, no thesis findings.

A 100+-question set is a substantial authoring task. Several design questions had to be settled before authoring:

1. **Who authors the questions?** (Claude Code with file access vs. external Claude with PDFs uploaded)
2. **How are source citations verified?** (LlamaParse JSON page-number vs. PDF page-number)
3. **What schema does each question follow?**
4. **Pilot-first or full-set-first?**
5. **How many questions in the pilot?**
6. **Which docs does the pilot draw from?**

This ADR records the answers and the rationale.

## Decisions

### 1. Authoring — by Claude Code, in-conversation, byte-grounded against LlamaParse JSON

**Decision**: I author all questions myself by reading the LlamaParse JSON in [`data/documents/Doc_*/`](../../data/documents/) directly. Every cited `page_number` is the LlamaParse `page_number` field (verified by reading the JSON), not a number inferred from PDF visible page numbers.

**Why not external Claude (the deep-research workflow we've used for [[Graph-RAG-At-Scale-Research-2026-05-13|Round 1 Graph RAG]] / [[PageIndex-At-Scale-Research-2026-05-18|PageIndex]] research)?**
- External Claude reading PDFs uploaded to Claude.ai extracts page numbers from PDF visible numbering, which can drift from LlamaParse's `page_number` field (cover pages, frontmatter, image-only pages).
- The thesis's exact-provenance contribution requires `source.page_number` to match the LlamaParse JSON — if a test question cites "page 14" and Qdrant has it as "page 16", the entire evaluation chain breaks.
- External Claude doesn't know our [[Query-Archetype-Taxonomy|7-archetype taxonomy]] verbatim or our exact JSON schema — output would need cleaning.
- The 46 MB Doc 10 PDF might hit Claude.ai's upload limit.

**Why not a Subagent (Explore)?** I tried this first (the survey-12-JSONs Agent invocation 2026-05-20). The agent's safety classifier was unavailable and the resulting fact list contained fabricated verbatim quotes (verified by spot-check against the actual JSON). Threw it away and read JSONs directly.

**Net effect**: ~1.5–2 hr of in-conversation authoring, but every page number is verified against the JSON before any question is written.

### 2. Schema — every question carries `verbatim_source_text`, byte-exact

**Decision**: Add `verbatim_source_text` as a required schema field — the exact `value` text from the LlamaParse JSON item that supports the answer. Not a paraphrase; not a summary; the literal bytes.

**Why**:
- The page_number alone is verifiable but not falsifiable — a wrong page number can't be caught without reading the source.
- A `verbatim_source_text` field that doesn't grep-match against the LlamaParse JSON is **immediately falsifiable**, so an auditor can spot-check the dataset in seconds.
- It serves as a canonical reference text for downstream evaluation (RAGAS / G-Y-R / manual scoring): the question's answer should match this text; the system's retrieval should overlap with this text.

For unanswerable questions (`archetype = "unanswerable"`), `source` is `null` and `verbatim_source_text = "[NOT IN CORPUS — abstention test]"`.

### 3. Pilot first — 14 questions, then scale to ~100

**Decision**: Author 14 pilot questions (2 per archetype × 7 archetypes), user reviews + spots issues + approves template, then scale to ~100. **Do not author 100 in one shot.**

**Why**:
- If the schema is wrong, difficulty calibration is off, or archetype assignment is fuzzy, the cost is 14 questions to redo — not 100.
- The pilot exercises every archetype, so template-level issues surface early.
- Live-testing 14 questions through the React frontend is feasible in one sitting; live-testing 100 is not.

Empirically validated 2026-05-20: the pilot **immediately surfaced the Graph RAG keyword-retrieval bug** on Q-3.2, Q-5.1, Q-5.2 (see [[2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed]] and [[Graph-RAG-Keyword-Brittleness]]). Building a fix and re-testing the pilot is cheap; would not be cheap on 100 questions.

### 4. Difficulty distribution — 3 easy / 5 medium / 6 hard

Skewed toward harder questions deliberately, because:
- Easy questions are largely redundant across modes (all 3 paradigms typically get them).
- Medium-hard questions are where paradigm differences emerge (the actual thesis findings).
- Hard questions include the **adversarial subset** (Q-6.2 scope-sensitive trap, Q-7.1 + Q-7.2 unanswerable probes) which is where abstention behaviour gets tested.

### 5. Corpus coverage — 6 of 12 docs in the pilot

The pilot draws from Docs 3, 4, 5, 6, 7, 9 (the docs I read fully). The big Faculty Handbook (Doc 1) and the Climate Action Report (Doc 10) are not directly tested in the pilot but will be in the scale-up — they're where corpus-domain diversity comes from.

**Why not all 12 docs in the pilot**: 6 docs × 2–3 questions per doc is sufficient for template validation. Adding more docs at the pilot stage adds authoring time without improving template-validity confidence. The scale-up to 100 will exercise all 12 docs.

The pilot **does** deliberately exercise cross-doc dependencies in the corpus we built:
- The COI pair (Docs 6+7) on Q-5.1 — same domain, different policy level
- The data-policy citation chain (Doc 9 cited verbatim by Doc 5) on Q-5.2
- The IT-security cluster (Docs 4, 5) on Q-1.1, Q-2.1, Q-6.2

### 6. Paradigm predictions — *predictions*, not measurements

**Decision**: The `paradigm_predictions` field captures hypotheses, not observed values. They will be updated to **observed** values once the pilot is re-tested after the Graph RAG retrieval fix lands.

The 2026-05-20 live test already revealed several misses against my predictions:
- Q-1.1 Graph RAG predicted `partial` → observed `abstain` (worse)
- Q-3.2 Graph RAG predicted `correct` → observed `abstain` (the headline miss, since Q-3.2 is supposed to be Graph RAG's strongest archetype)
- Q-6.1 Normal RAG predicted `correct` → observed `abstain` (chunking-boundary issue suspected)

The predictions exist to make hypotheses **testable** — every miss is a data point about either the paradigm or the implementation. We then update the predictions to observed values for downstream analysis.

## Alternatives considered

| Alternative | Verdict |
|---|---|
| External Claude authors questions, I verify | Rejected — provenance integrity risk; page-number drift between PDF visible and LlamaParse `page_number` would poison the dataset |
| Subagent (Explore) extracts candidate facts, I curate | Tried; rejected — agent's safety classifier was unavailable and output contained fabricated verbatim quotes (caught by spot-check) |
| Author all 100 questions in one shot, no pilot | Rejected — template validity wasn't proven; cost of 100-question rework too high |
| Skip the `verbatim_source_text` field, rely on `page_number` alone | Rejected — page number isn't falsifiable without an external reader; verbatim text is grep-falsifiable |
| ~30-question pilot (not 14) | Rejected — diminishing template-validity returns past 2 per archetype; doubles authoring time |

## Consequences

### Positive
- Template + schema validated empirically before 100-question authoring
- Caught the Graph RAG keyword-brittleness bug at the cheapest possible moment
- Every page citation is verifiable against the LlamaParse JSON (provenance integrity preserved)
- Pilot serves as the test set for validating the fix once Round-3 Graph RAG research returns

### Negative
- 14 questions = small sample; statistical claims (precision-of-prediction, etc.) need the full 100
- The 6-of-12 corpus coverage means some doc-specific behaviours (e.g., the Climate Action Report's 66 chunks, the Sexual Misconduct policy's Title-IX-specific entities) aren't probed in the pilot; the scale-up must explicitly cover those

## Related decisions

- [[2026-05-11_professor-corrections-corpus-and-archetypes]] — origin of the 7-archetype taxonomy
- [[2026-05-11_diagnostic-suite-fixes]] — the 4-query diagnostic suite was a precursor; the 14-question pilot is its successor (richer schema, hypothesis-shaped categorisation)

## Related concepts

- [[Test-Dataset-Pilot]] — the concept note for the pilot itself
- [[Query-Archetype-Taxonomy]] — the 7-archetype taxonomy
- [[LlamaParse-As-Provenance-Source]] — why JSON page numbers are the canonical reference
- [[Graph-RAG-Keyword-Brittleness]] — the bug the pilot surfaced on its first test run

## See also

- Pilot file: [`data/test_set/test_questions_pilot.json`](../../data/test_set/test_questions_pilot.json)
- Live-test finding: [[2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed]]
- Execution log entry: [upgrade.md](../../upgrade.md) §13 (2026-05-20)
