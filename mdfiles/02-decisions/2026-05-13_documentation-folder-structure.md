# Decision: `mdfiles/` Folder Structure for Thesis Knowledge Base

**Tags**: #decision

## Status

✅ Accepted; folder created and backfill in progress.

## Date

2026-05-13 / 2026-05-14

## Context

The thesis has accumulated significant unstructured knowledge across multiple project files:

- `CLAUDE.md` — stable project context for AI assistants
- `upgrade.md` — granular execution log (rolling chronological)
- `memory.md` — quick-reference infrastructure notes
- `to-do.md` — pending tasks
- `docs/research_*.md` — deep research transcripts
- `docs/data_flow.md` — architecture diagrams

This is good for *process* documentation but bad for *thesis writing*. Writing a thesis chapter requires synthesizing topic-organized notes, not parsing chronological logs.

The user specifically requested a `mdfiles/` folder for:
1. Documenting every step in detail
2. Thesis-writing source material
3. Citation context
4. Eventually pushing to Obsidian as a knowledge graph

## Decision

Create `mdfiles/` with **8 topic-organized subfolders**, designed for both thesis writing and Obsidian-style wikilink navigation.

### Structure

```
mdfiles/
├── _MOC.md                  ← Map of Content / starting point
├── 01-concepts/             ← Atomic, reusable knowledge units (most-linked)
├── 02-decisions/            ← Dated architectural decision records (ADR-style)
├── 03-findings/             ← Empirical results (citable in thesis)
├── 04-implementation/       ← Code-anchored: what was built
├── 05-research/             ← External research summaries + transcript links
├── 06-citations/            ← One paper per file, bibliography-ready
├── 07-log/                  ← Session-by-session chronological diary
└── 08-thesis-drafts/        ← Eventual chapter WIP
```

### Naming conventions

| Folder | Pattern |
|---|---|
| `01-concepts/`, `04-implementation/` | `TitleCase-Hyphenated.md` (atomic, time-independent) |
| `02-decisions/`, `03-findings/`, `07-log/` | `YYYY-MM-DD_kebab-case.md` (dated) |
| `06-citations/` | `FirstAuthor-Year-ShortTitle.md` |
| `08-thesis-drafts/` | `01-Introduction.md`, `02-Related-Work.md`, ... (numbered for chapter order) |
| `_MOC.md` | Starts with `_` to sort first |

### Cross-linking conventions

- Concepts get linked liberally from elsewhere via `[[wikilinks]]`
- Decisions reference concepts; findings reference both
- Citations are referenced as `[[FirstAuthor-Year-ShortTitle]]` everywhere

## Why this structure (and not alternatives)

| Alternative | Rejected because |
|---|---|
| **Chronological-only** (one file per day) | Easy to write but hard to mine for thesis content; can't find topics |
| **Topic-based flat** (no subfolders) | Loses the "which type of note" structure; harder for Obsidian to organize |
| **Thesis-chapter-aligned only** (Methodology/, Implementation/, ...) | Too rigid; many notes don't map cleanly to one chapter |
| **Single big knowledge.md** | Doesn't scale; not Obsidian-friendly |
| **Mixed flat + folders** | More complex than needed |

The 8-folder structure was chosen because each folder maps to a **distinct purpose** in thesis writing:

| Folder | Thesis writing use |
|---|---|
| `01-concepts/` | Methodology chapter — defines what concepts are used |
| `02-decisions/` | Methodology chapter — explains the rationale for choices |
| `03-findings/` | Evaluation / Findings chapter — empirical claims |
| `04-implementation/` | Implementation chapter — what was built |
| `05-research/` | Related Work chapter — prior art summary |
| `06-citations/` | Bibliography assembly |
| `07-log/` | Process timeline for the thesis Methodology section |
| `08-thesis-drafts/` | The actual thesis text being assembled |

### Source-of-truth relationship

`mdfiles/` is the **curated synthesis** for thesis writing. The existing files remain unchanged and serve different purposes:

| File | Purpose | Relationship to mdfiles |
|---|---|---|
| `CLAUDE.md` | Stable project picture for AI assistants | Source for concept/implementation notes |
| `upgrade.md` | Granular execution log | Source for log/findings/decisions |
| `memory.md` | Quick-reference notes | Source for concrete details |
| `to-do.md` | Open pending tasks | Source for `#future-work` items |
| `docs/research_*.md` | Raw deep research transcripts | Summarized in `05-research/`, citations split into `06-citations/` |

**Explicit user instruction**: "dont delete these by any chance, let them be there i will do it manually". The source files are not modified by the mdfiles/ backfill.

## Consequences

### Positive
- Thesis writing becomes a synthesis exercise (pulling from organized notes), not a from-scratch write
- Obsidian-ready: every note is atomic, wikilinked, taggable
- Citation assembly is mechanical: one file per cited paper
- Debugging is easier: chronological log + topic-organized context both available

### Negative / Cost
- Backfill effort: 2–3 hours to populate from existing logs
- Two places to maintain knowledge (source files + mdfiles/) — risk of drift; mitigated by treating mdfiles/ as derived and updating during natural workflow

### Forward workflow

Going forward, the workflow is:

1. **During work**: continue updating `upgrade.md` as the rolling log
2. **At the end of significant work**: add corresponding entries to `mdfiles/`:
   - New decisions → `02-decisions/`
   - New empirical results → `03-findings/`
   - New concepts encountered → `01-concepts/`
   - Implementation changes → update `04-implementation/`
3. **When citing a new paper**: add to `06-citations/`
4. **At end of each session**: add a brief log entry to `07-log/`
5. **When writing the thesis**: pull from `08-thesis-drafts/` (which references all other folders)

## Tags

These tags are used consistently across mdfiles/:

| Tag | Use |
|---|---|
| `#paradigm-limitation` | Concepts/findings documenting a fundamental paradigm limit |
| `#engineering-bug` | Concepts/findings about implementation-specific bugs |
| `#thesis-finding` | Findings that should appear in the thesis Evaluation chapter |
| `#decision` | Decision-related notes |
| `#provenance` | Notes related to provenance tracking (core thesis theme) |
| `#multi-doc` | Notes specific to the multi-doc upgrade |
| `#future-work` | Items deferred to thesis Future Work section |
| `#superseded` | Decisions that were later reversed |

## Related decisions

- None (foundational decision)

## Related concepts

- None (meta-decision about documentation, not content)

## See also

- Folder index: [[_MOC]]
