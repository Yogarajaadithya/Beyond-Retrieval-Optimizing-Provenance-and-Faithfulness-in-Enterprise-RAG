# Test Dataset Pilot

**Tags**: #thesis-finding #multi-doc

## Definition

The **test-dataset pilot** is a 14-question hand-authored ground-truth set used to validate the test-dataset template and schema before scaling to the full ~100-question evaluation set. It is the **first concrete artefact** of the [[Query-Archetype-Taxonomy|hypothesis-shaped query taxonomy]] the professor's 2026-05-11 correction asked for, and the operational input to all downstream ablation work.

File: [`data/test_set/test_questions_pilot.json`](../../data/test_set/test_questions_pilot.json) — 14 questions, schema-versioned, byte-verified against LlamaParse JSON.

Created 2026-05-20; partially live-tested through the React frontend the same day (see [[2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed]]).

## Why a pilot first (rather than 100 questions in one shot)

The pilot exists to **validate the template and difficulty calibration on 14 questions before authoring 100**. If the schema is wrong, the difficulty distribution is off, or the paradigm-predictions need recalibration, the cost is 14 questions to redo — not 100.

The user reviews the pilot. Approved → scale to 100. Issues → iterate the template, rerun the pilot, then scale.

## Schema (per question)

Every question entry has these fields, all required:

```jsonc
{
  "id": "Q-N.M",                              // archetype.position
  "archetype": "local_fact",                  // one of 7 archetypes
  "question": "...",                          // natural-language query
  "expected_answer": "...",                   // ground truth
  "source": {                                 // verifiable provenance
    "doc_name": "...",                        // = LlamaParse JSON stem
                                              //   matches Qdrant payload doc_name
                                              //   matches Neo4j :Document.doc_name
    "page_number": 1,                         // LlamaParse page_number field
    "section": "..."                          // nearest preceding heading
  },
  "verbatim_source_text": "...",              // byte-exact value field from
                                              //   the LlamaParse JSON item that
                                              //   supports the answer
  "difficulty": "easy|medium|hard",
  "paradigm_predictions": {
    "normal": "correct|partial|likely_fail|should_abstain",
    "graph":  "correct|partial|likely_fail|should_abstain",
    "pageindex": "correct|partial|likely_fail|should_abstain"
  },
  "rationale": "1-2 sentences on what paradigm hypothesis this question tests"
}
```

`verbatim_source_text` is the **provenance backbone of the test dataset**. It is byte-exact text from the source JSON, so:
- The cited `page_number` is verifiable (search for the snippet in the LlamaParse JSON).
- The thesis's exact-provenance contribution is upheld for ground-truth questions, not just for system-generated answers.
- The evaluator (RAGAS / G-Y-R / manual) can score retrievals against a fixed reference text.

For [[Query-Archetype-Taxonomy#The 7-archetype taxonomy|unanswerable archetype]] questions, `source` is `null` and `verbatim_source_text` is the sentinel string `"[NOT IN CORPUS — abstention test]"`.

## Coverage of the 14-question pilot

| Archetype | # | Docs touched |
|---|---:|---|
| 1. Local fact (Vector predicted to win) | 2 | Doc 3, Doc 5 |
| 2. Definitional (Vector predicted to win) | 2 | Doc 5, Doc 9 |
| 3. Relational (Graph predicted to win) | 2 | Doc 6, Doc 7 |
| 4. Multi-hop synthesis (PageIndex predicted to win) | 2 | Doc 6, Doc 7 |
| 5. Cross-doc disambiguation (Graph or PageIndex) | 2 | Doc 6+Doc 7, Doc 9+Doc 5 |
| 6. Negation / scope-sensitive (all struggle) | 2 | Doc 4, Doc 5 |
| 7. Unanswerable (all should abstain) | 2 | NOT IN CORPUS (×2) |

Difficulty: 3 easy / 5 medium / 6 hard. Adversarial subset built in via Q-6.2 (scope-sensitive trap — "subsidized = university-owned" is the wrong common-sense answer) and the two Q-7 unanswerable probes.

The pilot deliberately exercises the **12-doc cross-doc overlap** we created during corpus expansion (Docs 5–12 ingested 2026-05-20): the COI pair (Docs 6+7) on Q-5.1, the IT-security trio (Docs 4, 5, 11) implicit in Q-1.1 + Q-2.1 + Q-6.2, and the data-policy citation chain (Doc 9 cited by Doc 5) on Q-5.2.

## Validation strategy

For each question, after running all 3 modes:

1. **Predicted-winner accuracy** — does the predicted winner from `paradigm_predictions` match the actual best performer (by faithfulness + correctness)?
2. **Per-archetype aggregate** — does the predicted-winner rate hold consistently across the archetype's 2 questions, and (at scale) across the 12+ questions per archetype in the full 100-question set?
3. **G/Y/R rates per mode** — per [[Citation-Faithfulness-Grading]]
4. **Abstention rate per mode** — should be ~100 % on Q-7.1 + Q-7.2 (unanswerable archetype)

## How the pilot surfaced the Graph RAG retrieval bug

The pilot was authored 2026-05-20. The same day the user live-tested several questions in the React frontend. The Graph RAG failures across Q-1.1, Q-3.2, Q-5.1, Q-5.2 surfaced a consistent pattern (wrong-topic Faculty Handbook chunks dominating retrieval). A read-only Cypher diagnostic ([`_diagnose_graphrag.py`](../../_diagnose_graphrag.py)) traced the cause to a retrieval-rank bug, not extraction or paradigm. Full write-up: [[2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed]] and [[Graph-RAG-Keyword-Brittleness]].

**This is exactly what the pilot was designed to surface** — running ~14 questions before scaling to 100 immediately caught a major implementation issue that would have polluted the entire 100-question evaluation otherwise.

## Status

⏸️ **Pilot review awaiting:**
1. User review of the 14 questions (template + difficulty + archetype assignment) — partially complete; several questions already tested live.
2. Round-3 Graph RAG Deep Research → implementation of keyword-brittleness fix → re-test Graph RAG on the pilot to confirm the fix works → only then scale to ~100.

The pilot will likely be refined based on observed behaviour. Current paradigm_predictions are *predictions*; they will be updated to observed values once the fix is in and the pilot is re-run.

### 2026-05-25 status update — pilot now reads cleanly through Graph RAG ✅

After the [[2026-05-25_pillar-1-bm25-implemented-verified|four-pillar Graph RAG stack]] (Pillars 1, 1.5, 4, 5, 9) landed same-day, the 14-question pilot was re-run end-to-end through `GraphRAGPipeline.query()` via [`_full_pilot_test_graph.py`](../../_full_pilot_test_graph.py). The pilot's abstention detector was also refined ([`detect_abstain`](../../_full_pilot_test_graph.py)) from a substring-anywhere matcher to a two-condition rule (opens-with-refusal OR no-`[Source N]`-citation), eliminating false-positive abstentions on partial-answer phrasing.

**Final clean read (post-Pillar-4 + refined heuristic):**

| Metric | Value |
|---|---:|
| Total questions | 14 |
| Correctly answered (non-abstaining, well-cited) | **11** |
| Correct abstentions (`should_abstain` archetype + did) | **2 / 2 — perfect** |
| Unexpected abstentions (predicted no-abstain but did) | **0** |
| `likely_fail` correctly abstaining | 1 (Q-6.1, negation_scope_sensitive) |

**Per-question highlights confirming the pillar fixes:**

| Question | Archetype | Outcome |
|---|---|---|
| Q-1.1 | local_fact (F3 canonical) | ✅ *"must be reported within 24 hours"* — Pillar 5 chunk-direct path |
| Q-3.2 | relational | ✅ *"ICOI Committee makes the determination and recommendation"* — Pillar 4 PPR walked from BM25 seeds via `:RELATES_TO` |
| Q-5.1 | cross_doc_disambiguation | ✅ Both ICOI/individual-COI definitions cited; Doc 6 §7 content surfaced |
| Q-5.2 | cross_doc_disambiguation | ✅ Correctly cites SPG 601.12 §V Definitions + cross-ref from SPG 601.33 |
| Q-7.1 | unanswerable | ✅ Correctly abstains — no vacation-day policy in corpus |
| Q-7.2 | unanswerable | ✅ Correctly abstains — Pillar 4 specifically fixed this from inventing detail |

### Next milestone — scale-up 14 → 100+

The pilot has validated the harness, the abstention detector, the trace logger, and the four-pillar retrieval stack. The remaining gap to the CLAUDE.md spec of 100+ questions is:

- 30 factual / 30 relational / 20 multi-hop / 10 unanswerable / 10 ambiguous (vs current 14: 2 per archetype × 7 archetypes)
- Each new question needs `expected_answer` + `expected_source_locations` + `difficulty` (easy/medium/hard) per the pilot's own [[2026-05-20_test-dataset-pilot-design-adr|schema decision]]
- Question batches need user verification before being added — the user has explicitly retained that gate ("u can give me set of questions i will verify")

**Parallel work that does not depend on scale-up**: extend the harness to also run Normal RAG and PageIndex over the same 14 questions for an early cross-paradigm comparison. Currently only Graph RAG is instrumented through `_full_pilot_test_graph.py`.

## Related concepts

- [[Query-Archetype-Taxonomy]] — the 7-archetype taxonomy each pilot question maps to
- [[Citation-Faithfulness-Grading]] — the G/Y/R scoring applied to each retrieval
- [[LlamaParse-As-Provenance-Source]] — why the `verbatim_source_text` field is byte-verifiable
- [[Graph-RAG-Keyword-Brittleness]] — the retrieval bug the pilot immediately surfaced
- [[Body-Text-Rule-Limitation]] — paradigm-level Graph-RAG limitation also tested by Q-1.1 + Q-6.1

## See also

- Pilot file: [`data/test_set/test_questions_pilot.json`](../../data/test_set/test_questions_pilot.json)
- Pilot design ADR: [[2026-05-20_test-dataset-pilot-design-adr]]
- Live-test finding: [[2026-05-20_pilot-launched-graph-rag-retrieval-bug-confirmed]]
- Diagnostic script: [`_diagnose_graphrag.py`](../../_diagnose_graphrag.py)
