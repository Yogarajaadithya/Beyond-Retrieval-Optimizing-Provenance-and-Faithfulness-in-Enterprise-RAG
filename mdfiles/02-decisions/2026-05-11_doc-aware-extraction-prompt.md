# Decision: Doc-Aware Entity Extraction Prompt (Level-2)

**Tags**: #decision #multi-doc

## Status

✅ Accepted; in production since 2026-05-11.

## Date

2026-05-11

## Context

The original entity extraction prompt (in [`src/graph_rag/entity_extractor.py`](../../src/graph_rag/entity_extractor.py)) was hardcoded for Faculty Handbooks:

```python
SYSTEM_PROMPT = """You are a knowledge graph builder specializing in 
university faculty handbooks. ..."""

USER_PROMPT_TEMPLATE = """Extract all meaningful entities and relationships 
from this Faculty Handbook text. ..."""
```

It also imposed a rigid 9-type entity taxonomy (Role, Department, Policy, Benefit, Process, Requirement, Committee, Duration, Organization) — perfectly suited to Faculty Handbook content, but **wrong for other domains**:

- **Export Control Policy** (Doc 2) has entities like "EAR", "ITAR", "BIS", "ECCN classifications", sanctioned countries, export licenses — none of which fit the 9 types cleanly. GPT-5.4 would either force-fit these into wrong categories or skip them entirely.
- **Procurement Policy** (Doc 3) has entities like "purchase order", "Procure-to-Pay process", "supplier contracts", "Board of Regents 2/3 vote" (which it failed to extract as an entity at all — see [[Body-Text-Rule-Limitation]]).

Without a fix, multi-doc Graph RAG would have systematically biased extraction quality toward Faculty Handbook concepts.

## Decision

Three coordinated prompt-level changes (collectively called "Level-2 prompt"):

### 1. Generalize the SYSTEM_PROMPT

Before:
> "You are a knowledge graph builder specializing in **university faculty handbooks**."

After:
> "You are a knowledge graph builder for **enterprise policy and compliance documents**."

### 2. Loosen the entity-type taxonomy

Keep the original 9 types as examples, add 3 new ones (Regulation, License, Country), and add an explicit escape clause:

> "ENTITY TYPES (use one of these, or **another short type if clearly appropriate** for this document):
> - Role, Department, Policy, Benefit, Process, Requirement, Committee, Duration, Organization, Regulation, License, Country
> - (other concise type if the entity clearly does not fit the above)"

This lets GPT-5.4 **coin new types** when a doc calls for them, while still defaulting to the 9 baseline types when applicable.

### 3. Add a `doc_context` parameter

Pass a per-document description string into the extraction prompt:

```python
def extract_from_document(json_path, doc_name, doc_context: str = ""):
    ...
    # Prepended to the user prompt when non-empty:
    user_content = f"Document context: {doc_context}\n\n" + USER_PROMPT_TEMPLATE + text
```

Example doc_context for Export Control Policy:

> "University Export Control Program Manual covering compliance with EAR, ITAR, sanctions, foreign person rules, fundamental research exclusion, and licensing requirements for research and exports."

This **steers** GPT-5.4 toward extracting domain-appropriate entities (EAR, ITAR, etc.) without hardcoding the taxonomy per doc.

Also added `--doc-context` CLI flag to [`ingest_graph.py`](../../ingest_graph.py).

## Alternatives Considered

| Alternative | Rejected because |
|---|---|
| **Per-doc prompt files** | Would scale to ~15 prompt files for 15 docs; high maintenance + makes cross-doc comparison harder |
| **Fully unconstrained taxonomy** (no examples) | Loses cross-doc type consistency — same entity types for cross-doc reasoning |
| **Keep FH-specific prompt + skip non-FH docs** | Defeats the multi-doc upgrade |
| **External per-doc ontology file** | Overkill for thesis scope; defer to production deployment |

## Consequences

### Positive
- Cross-domain extraction works (verified for Procurement + Export Control)
- Type diversity emerges naturally: graph now has 27+ distinct entity types (up from rigid 9)
- Doc-aware steering improves precision (EAR is correctly tagged as `Regulation`, not force-fit into `Policy`)
- No per-doc prompt maintenance — one prompt, parameterized

### Negative
- Slightly longer prompt (a few hundred tokens of doc_context) → minor latency / cost impact
- Type taxonomy is now soft — risk of inconsistent type naming across similar entities ("Policy" vs "Regulation")

### Combined with token-cap fix

This decision was deployed alongside [[2026-05-11_bump-token-caps-for-quality]] (token caps 2000 → 8000, page text 3500 → 12000). The two combined produced the **~3× richer extraction** observed in [[2026-05-11_graph-rag-doc-1-reingested]].

## Verification

After re-ingestion of Doc 1 with the Level-2 prompt:
- **Entity types in graph**: 27 distinct types (vs rigid 9 before)
- **Domain-specific types observed**:
  - Regulation: 88 (FH only) → 145 (after ECP) → still growing with Procurement
  - License: 8 (FH) → 35 (after ECP)
  - Country: 4 (FH) → 23 (after ECP — sanctioned countries)
- **GPT coined 14+ types beyond suggested list**: Service, Location, Record, Program, Event Type, Document, Identifier, etc.

## Related decisions

- [[2026-05-11_thesis-multidoc-database]] — necessitated by this prompt change (incompatible with old DB)
- [[2026-05-11_bump-token-caps-for-quality]] — deployed in tandem
- [[2026-05-11_professor-corrections-corpus-and-archetypes]] — the upstream multi-doc decision

## Related concepts

- [[Graph-RAG-Paradigm]]
- [[Entity-Extractor]]
