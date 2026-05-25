# Finding: Doc 1 Re-Ingest with Level-2 Prompt — 3× Richer Extraction

**Tags**: #thesis-finding #multi-doc

## Date

2026-05-11

## Summary

Re-extracting Faculty Handbook (Doc 1, 145 pages) with the [[2026-05-11_doc-aware-extraction-prompt|Level-2 prompt]] and [[2026-05-11_bump-token-caps-for-quality|token-cap fix]] produced **3× richer entity extraction** than the original baseline. This is an unanticipated finding of the multi-doc upgrade — the prompt + cap improvements compound, and the gain is large enough to be a thesis observation in its own right.

## Comparison: original vs Level-2

| Metric | Original (`thesis123` DB) | Level-2 (`thesis-multidoc` DB) | Ratio |
|---|---|---|---|
| **Raw entities extracted** | 1,933 | **5,762** | 2.98× |
| **Raw relationships** | 1,260 | **4,372** | 3.47× |
| **Unique entities after MERGE** | 1,933 | 4,174 | 2.16× |
| **Unique relationships** | 1,260 | 4,337 | 3.44× |
| **JSON parse errors** | unknown (silent failures) | **0** | — |
| **Entity types** | rigid 9 | **27 distinct** | 3× |

The source pages are identical. The 3× richer extraction comes purely from prompt + cap changes.

## What changed between the two ingests

Three coordinated changes between original and Level-2:

### 1. Generalized SYSTEM_PROMPT
Removed "specializing in university faculty handbooks" → "for enterprise policy and compliance documents". Frees the model to extract domain-appropriate types.

### 2. Loosened entity-type taxonomy
Added 3 new types (Regulation, License, Country) + "other appropriate type" escape clause. Model now coins types beyond the suggested 9.

### 3. Bumped token caps
- `max_completion_tokens`: 2000 → **8000** (4× headroom; eliminates mid-JSON truncation)
- Page text input cap: 3500 → **12000 chars** (dense pages now fully read)

## Why this is a finding worth highlighting

### Sub-finding A — The original extraction was silently truncated

The first re-ingest attempt with the loosened prompt + old `max_completion_tokens=2000` revealed **~50% of pages returning 0 entities** due to JSON parse errors mid-string. The pattern: `Expecting ',' delimiter: line 1 column ~9XXX-10XXX`.

This means the **original `thesis123` Doc 1 ingestion was likely also silently failing on dense pages** — just at a lower rate. The 1,933 entities reported in the original may have undercounted by ~30–40% due to silent truncation.

The bump from 2000 → 8000 tokens resolved this completely (zero parse errors in re-ingest).

### Sub-finding B — Doc-context steering produces domain-aligned types

After Level-2 ingest of Doc 1 (Faculty Handbook), the type distribution shows **27 distinct types**. The original 9 baseline types still dominate (Policy 727, Role 723, Process 654, Organization 583, Department 459, Benefit 289, Requirement 269, Duration 178, Committee 88), but GPT-5.4 coined 18 additional types:

- Regulation: 88 (e.g., FERPA, Title IX cited in FH)
- Other: 27 (generic fallback when no clean type fits)
- Service: 16
- Location: 15
- Record: 10
- Program: 8
- License: 8
- Event Type: 7
- Document: 5
- Country: 4
- Identifier: 4
- (+ 7 more types with low counts)

The 88 `Regulation` entities are particularly meaningful — they capture rule-related concepts the original taxonomy lumped into `Policy`.

### Sub-finding C — The 3× gain is achievable cheaply

Cost analysis:
- Re-extraction: 145 GPT calls × ~3500 tokens average × $0.005/1k ≈ **$2.50**
- Total cost of the gain: < $3 in OpenAI API charges

A 3× improvement in graph richness for <$3 is an excellent return. For the thesis, this is also a small but real **prompt-engineering ablation**: the same source produces dramatically different extraction with the right prompt.

## Implications for the thesis

### Finding for Methodology / Discussion chapter

> "Entity extraction quality is highly sensitive to prompt engineering and output token caps. With a domain-aware prompt and adequate token budget, GPT-5.4 produces ~3× richer extraction than a domain-specific prompt with constrained output. The 27 distinct entity types that emerged from the loosened taxonomy include 18 types beyond the 9 suggested — the LLM successfully coins domain-appropriate types when given permission to do so."

### Limitations / Future Work

- The 1,933 → 5,762 jump may itself be an **upper bound underestimate**: the loosened prompt could capture even more if given more examples + iteratively refined
- The exact accuracy of the new extraction (precision/recall vs human annotation) is **not yet measured** — see [[Citation-Faithfulness-Grading]] validation work
- Whether the increased extraction translates to **better retrieval** is the open empirical question for the thesis

## Caveats

- Raw entity count is a quantity measure, not a quality measure. More entities doesn't automatically mean better retrieval.
- The original `thesis123` DB is preserved for direct comparison ablation (planned, not yet run).

## Citations

- No direct prior work on this specific prompt-engineering ablation
- Related work on LLM-based KG extraction quality: [[Edge-2024-GraphRAG]] (Microsoft's "self-reflection gleaning" prompt) — confirms LLMs miss entities at large chunk sizes; we hit a similar issue with truncation

## Related concepts

- [[Entity-Extractor]]
- [[Graph-RAG-Paradigm]]

## See also

- Decision: [[2026-05-11_doc-aware-extraction-prompt]] (the prompt change)
- Decision: [[2026-05-11_bump-token-caps-for-quality]] (the cap change)
- Decision: [[2026-05-11_thesis-multidoc-database]] (new DB for clean state)
