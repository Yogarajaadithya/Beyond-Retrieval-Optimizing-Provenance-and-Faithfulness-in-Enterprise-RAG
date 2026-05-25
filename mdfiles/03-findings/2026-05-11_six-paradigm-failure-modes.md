# Finding: Six Paradigm-Level Multi-Doc Failure Modes Characterized

**Tags**: #thesis-finding #multi-doc

## Date

2026-05-11 (initial diagnostic run) + 2026-05-13 (refined framing after deep research)

## Context

After the multi-doc upgrade ingested Doc 1 (Faculty Handbook) and Doc 2 (Export Control Policy), we ran the 4-query [[Diagnostic-Suite]] against all 3 retrieval paradigms. The intent: surface paradigm-specific failures so we can either fix them (if engineering) or document them as thesis findings (if paradigm-level).

The 4 queries:

| # | Type | Query |
|---|---|---|
| Q1 | Doc-2-only fact | "What is the Bureau of Industry and Security (BIS) and what does it regulate?" |
| Q2 | Shared entity | "What role does the Office of Research and Sponsored Projects play at the University?" |
| Q3 | Cross-doc synthesis | "What compliance responsibilities do UM faculty have for both research integrity and export controls?" |
| Q4 | Conflict probe | "What are the conditions for sharing research outputs with international colleagues?" |

## What was observed (Run #1, before fixes)

| Query | Normal RAG | Graph RAG | PageIndex |
|---|---|---|---|
| Q1 | ECP:5 ✅ | **FH:3 ECP:2** ⚠️ (false positives from FH) | ECP:3 ✅ |
| Q2 | FH:4 ECP:1 ✅ | **FH:5** ❌ (provenance collapse) | FH:4 ⚠️ (LLM picked only FH) |
| Q3 | **ECP:5** ❌ (over-focused on "export") | **FH:5** ❌ (keyword on "responsibilities") | **ECP:5** (selected both, merge broken) |
| Q4 | **ECP:5** ❌ (single doc) | **FH:5** ❌ (single doc) | **ECP:5** ❌ (LLM picked only ECP) |

## The six failure modes uncovered

| # | Failure mode | Where | Severity | Status |
|---|---|---|---|---|
| 1 | **Graph RAG keyword false positives** | Q1: "industry"/"security" matched DPSS, Research Security entities in FH | Paradigm | **Documented as thesis finding** — no fix planned |
| 2 | **Graph RAG provenance collapse** | Q2: ORSP entity only cites FH despite ECP also covering it on p.15 | Half engineering, half paradigm | **Engineering side: fixing via [[2026-05-13_lexical-graph-rework-option-b]]; paradigm side documented** |
| 3 | **Normal RAG zero per-doc diversity** | Q3, Q4: reranker pulled 5/5 from one doc when query had doc-specific terms | Engineering | ✅ **Fixed** by [[Per-Doc-Diversification]] |
| 4 | **PageIndex shallow doc selection** | Q2: LLM picked only FH despite ORSP being in ECP; Q4: picked only ECP | Engineering (heuristic) | **Deferred** — needs doc catalog at 5+ docs |
| 5 | **PageIndex naive result merge** | Q3: both docs selected, but FH content clipped because ECP came first in concat | Engineering | ✅ **Fixed** by [[Multi-Tree-Routing]] per-doc allocation |
| 6 | **No cross-doc conflict detection** | Q4: no tension surfaced — Decision B not implemented | Paradigm-extension | **Pending** — see [[Cross-Doc-Conflict-Detection]] |

## What was observed (Run #2, after Fix #3 and Fix #5)

| Query | Normal RAG | Graph RAG | PageIndex |
|---|---|---|---|
| Q1 | ECP:5 ✅ | FH:3 ECP:2 (unchanged — Failure #1 persists) | ECP:3 ✅ |
| Q2 | **FH:3 ECP:2** ✅ (Fix #3 worked) | FH:5 (Failure #2 persists — pending lexical-graph rework) | FH:5 (Failure #4 persists) |
| Q3 | **ECP:4 FH:1** ✅ (Fix #3 worked) | FH:5 (unchanged — paradigm) | **ECP:3 FH:2** ✅ (Fix #5 worked) |
| Q4 | **ECP:4 FH:1** ✅ (Fix #3 worked) | FH:5 (paradigm) | ECP:5 (Failure #4: routing) |

Every fix landed exactly as predicted; the remaining failures are by-design (paradigm-level + deferred).

## Why this finding matters

This is the **central thesis finding** about retrieval-paradigm differences. Three points:

### Point 1 — Each paradigm has a **characteristic** multi-doc failure
- **Vector RAG**: reranker over-focusing on doc-specific keywords (now fixed via diversification)
- **Graph RAG**: (a) keyword brittleness, (b) provenance collapse, (c) body-text rules invisible
- **PageIndex**: doc-level LLM routing too shallow when topics appear tangentially in another doc

### Point 2 — The six failures separate cleanly into engineering vs paradigm

| | Engineering (fixable) | Paradigm (documented) |
|---|---|---|
| Vector RAG | per-doc diversity (#3) | (none — vector handles this archetype well) |
| Graph RAG | provenance collapse engineering side (#2-eng) | keyword brittleness (#1), body-text rules (parallel finding), conflict detection (#6) |
| PageIndex | doc-selection heuristic (#4), result merge (#5) | (none — PageIndex naturally avoids body-text limit) |

Engineering bugs: fixable, addressed in this thesis. Paradigm limitations: documented with citations.

### Point 3 — The taxonomy itself is publishable

No prior multi-doc RAG comparison surfaces this taxonomy with concrete evidence. The thesis can claim: *"We characterize six distinct failure modes that emerge when standard implementations of three retrieval paradigms are evaluated at multi-document scale, separated into engineering bugs (fixable, with concrete fixes provided) and paradigm-level limitations (genuine, with citations to convergent recent literature)."*

## Test query design (for replication)

| Query | Archetype | Doc(s) expected | What it tests |
|---|---|---|---|
| Q1 | Doc-2-only fact | ECP only | Per-doc retrieval finds the right doc |
| Q2 | Shared-entity | FH + ECP both | Provenance preservation across docs |
| Q3 | Cross-doc synthesis | FH + ECP both | Multi-doc reasoning |
| Q4 | Conflict probe | FH + ECP, with tension | Surfacing disagreement (not yet implemented) |

The full query design + execution is reproducible via [`run_diagnostics.py`](../../run_diagnostics.py).

## Predicted thesis evaluation outcome

After the [[2026-05-13_lexical-graph-rework-option-b|lexical-graph rework]] removes Failure #2's engineering half, the remaining paradigm-level failures are:

- Graph RAG: #1 (keyword brittleness), #2-paradigm (body-text rule unliftable), #6 (no conflict detection — pending)
- PageIndex: #4 (shallow doc routing at scale — deferred until 5+ docs needs a catalog)

These are cited in the thesis as paradigm-defining trade-offs, not implementation bugs.

## Citations

- [[Niklaus-2018-OpenIE-Survey]] — supports Failure #2-paradigm (body-text rules)
- [[Chung-2026-GraphCompliance]] — SOTA confirming Failure #2-paradigm
- [[Horner-2025-Legal-Formalization]] — best extraction accuracy on real regulatory text
- [[Edge-2024-GraphRAG]] — Microsoft's pattern (avoids provenance collapse via `text_unit_ids[]`)

## Related concepts

- [[Vector-RAG-Paradigm]], [[Graph-RAG-Paradigm]], [[PageIndex-Paradigm]]
- [[Provenance-Collapse]], [[Body-Text-Rule-Limitation]]
- [[Per-Doc-Diversification]], [[Multi-Tree-Routing]]
- [[Cross-Doc-Conflict-Detection]]
- [[Diagnostic-Suite]]

## See also

- Decision: [[2026-05-11_diagnostic-suite-fixes]] (the fixes for engineering bugs)
- Decision: [[2026-05-13_lexical-graph-rework-option-b]] (fix for the engineering side of #2)
- Finding: [[2026-05-13_2-3-vote-query-failure-trace]] (worked example of #2 paradigm + body-text limit)
