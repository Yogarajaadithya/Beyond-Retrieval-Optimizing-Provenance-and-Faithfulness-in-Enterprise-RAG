# Frontend Handoff — Current UI Description

> Audience: an AI agent (or a developer) who will rebuild the frontend.
> Purpose: every screen, every interaction, every data shape, and every backend call documented in one place so the new UI can be designed without reading the old code.

---

## 1. What the system does (one-paragraph context)

This is the React frontend for a master's-thesis RAG comparison system over the **University of Michigan Faculty Handbook + 11 institutional policy documents** (12 docs, ~877 chunks total). The backend exposes three retrieval paradigms — **Normal RAG** (dense vectors + BM25 + reranker), **Graph RAG** (Neo4j knowledge graph, fully vectorless, four-pillar stack), and **PageIndex** (LLM-driven tree-walk over hierarchical document TOCs). The same generator (GPT-5.4) answers using context from whichever paradigm is selected. Every answer gets **citation-faithfulness graded** (Green/Yellow/Red per cited claim by an LLM judge) and **RAGAS faithfulness + answer-relevancy scored**. The UI is meant for thesis demos: a side-by-side three-paradigm comparison, plus per-query citation provenance navigation.

---

## 2. Tech stack (current)

| Layer | Technology | Version |
|---|---|---|
| Framework | React (with hooks; no class components) | 19.2 |
| Build | Vite | 8.0 |
| Language | TypeScript | 5.9 |
| HTTP client | axios | 1.13 |
| Styling | **Inline styles only** — no CSS framework, no CSS modules, no styled-components, no Tailwind. All styling is via the `style={{ ... }}` attribute on JSX elements. | — |
| Routing | None — single-page app, tab state in component state | — |
| State mgmt | **`useState` in `App.tsx`** only — no Redux/Zustand/Context. State flows top-down via props. | — |
| Dev server | `localhost:5173` | — |
| Backend API | `http://localhost:8000` (FastAPI) | — |

**Replaceability note**: every styling decision is local. You can swap to Tailwind / shadcn / MUI / anything without touching the data flow.

---

## 3. App shell — `App.tsx`

The whole app lives at `frontend/src/App.tsx` (160 lines). Layout:

```
┌────────────────────────────────────────────────────────────────────┐
│ Top bar (56px tall)                                                │
│  ┌────────────────┐ ┌─────┐ ┌──────────────────┐ ┌──────┐  ┌──────┐│
│  │ Faculty Handbook│ Chat │ Faithfulness & ... │ Compare│  │chips │
│  │ RAG (logo)      │      │ (green dot if eval)│        │  │      ││
│  └────────────────┘ └─────┘ └──────────────────┘ └──────┘  └──────┘│
├────────────────────────────────────────────────────────────────────┤
│ Main content (one of three tabs)                                   │
│                                                                    │
│   • Chat tab     → ChatView.tsx                                    │
│   • Faithfulness → FaithfulnessView.tsx                            │
│   • Compare      → CompareView.tsx                                 │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

**State managed at App level:**
- `tab: "chat" | "faithfulness" | "compare"` — which tab is visible
- `messages: ChatMessage[]` — chat history (persists across tab switches)
- `chatMode: "normal" | "graph" | "pageindex"` — selected mode for Chat tab
- `evalEntries: EvalEntry[]` — accumulated faithfulness evaluations (newest first, never auto-cleared, "Clear all" button)
- `compareQuestion: string | undefined` — pre-fills the Compare tab when user clicks "Compare with all modes →" from a chat bubble

**Top-bar UI elements:**
- Logo + "Master's Thesis Demo" tagline (left)
- Three tab buttons (active tab has blue underline + blue text; inactive is grey)
- Green dot on "Faithfulness & Provenance" tab when there's a completed eval the user hasn't viewed yet
- "Clear chat" button (only visible on Chat tab) — resets messages + evalEntries
- "Clear all" button (only visible on Faithfulness tab when ≥1 entry exists) — clears evalEntries only
- Three colored mode pills on the right (Normal=blue, Graph=purple, PageIndex=green) — purely decorative legend, not interactive

**Color tokens used everywhere:**
- Normal RAG: `#2563eb` (blue)
- Graph RAG: `#7c3aed` (purple)
- PageIndex: `#059669` (green)
- Background: `#f3f4f6`
- Cards: `#fff` with `0 1px 3px rgba(0,0,0,0.08)` shadow
- Text primary: `#111827`; secondary: `#374151`; muted: `#6b7280`; faint: `#9ca3af`
- Grade colors: GREEN `#16a34a` on `#f0fdf4` / YELLOW `#d97706` on `#fffbeb` / RED `#dc2626` on `#fef2f2`

---

## 4. Tab 1 — Chat (the default)

File: `frontend/src/components/ChatView.tsx` (164 lines) + `ChatMessage.tsx` (442 lines, the bubble renderer).

### Layout

```
┌────────────────────────────────────────────────┐
│ Mode selector pills [Normal | Graph | PageIdx] │ ← top
│                                  Active: Graph │
├────────────────────────────────────────────────┤
│                                                │
│   ┌──────────────────────────────────────┐    │
│   │ Bot welcome bubble                   │    │
│   └──────────────────────────────────────┘    │
│                                                │
│                ┌─────────────────────────┐    │
│                │ User msg "Which committee..."│ ← right-aligned blue bubble
│                └─────────────────────────┘    │
│                                                │
│   ┌──────────────────────────────────────┐    │
│   │ Bot answer bubble                    │    │
│   │  [color top-bar]                     │    │
│   │  Graph RAG · 3.2s · 5 sources        │    │
│   │  Answer text with [Source N] badges  │    │
│   │  ▼ 5 Sources (collapsible)          │    │
│   │  See Faithfulness tab │ Compare all →│    │
│   └──────────────────────────────────────┘    │
│                                                │
├────────────────────────────────────────────────┤
│ ┌──────────────────────────────┐  [ Send ]    │ ← bottom
│ │ textarea (Enter=send, Shift= │              │
│ │  newline)                    │              │
│ └──────────────────────────────┘              │
└────────────────────────────────────────────────┘
```

### Mode selector

Three pill buttons. Click sets `chatMode`. Selected pill is colored in its mode's color, others are white with grey border. "Active: Graph RAG" indicator on the right side of the bar.

### Send flow

1. User types in textarea → presses Enter (Shift+Enter for newline)
2. User message appears as right-aligned blue bubble (timestamp in bottom-right)
3. Bot loading bubble appears (animated 3-dot bouncing typing indicator)
4. Call `POST /query` (axios). Wait for response.
5. Bot loading bubble replaced with answer bubble (see below)
6. `pollEvaluation(query_id)` starts polling `GET /evaluate/{query_id}` every 2 s until status is `done` or `error`
7. When eval lands, the Faithfulness tab gets a green dot indicator

### Answer bubble (most complex component)

Structured display of a `QueryResponse`:
- **Colored top bar** (3 px, gradient in mode color)
- **Header row**: mode-colored pill ("Graph RAG"), latency `3.2s`, source count `5 sources`
- **Answer body** — rendered with a custom inline markdown parser supporting:
  - `**bold**` → `<strong>` (slightly darker text)
  - `*italic*` → `<em>`
  - `# / ## / ###` heading lines → bold, 16/15/14 px
  - `- bullet` / `• bullet` lines → flat list with colored mode-dot bullets (consecutive bullets grouped into one `<ul>`)
  - `[Source N]` → clickable colored badge (see below)
- **`[Source N]` citation badges**: clicking one expands the sources panel below AND highlights that specific source card with a colored border + faint mode-color background, AND scrolls it into view, AND auto-fades the highlight after 2 s. Clicking the same badge again collapses the panel.
- **Sources toggle**: `▼ N Sources` button. When expanded, shows a column of source cards. Each card:
  - Has a colored "Source N" chip, the doc name, "Page X", section title
  - Collapsed by default — shows first 120 chars of source text with `…`
  - Click anywhere on the card to expand to full text (animated max-height transition)
- **Footer row**: timestamp · "See Faithfulness & Provenance tab for evaluation" hint · **"Compare with all modes →"** button (right-aligned, in mode color; switches to Compare tab pre-filled with this question)

### Bubble variants

The `ChatMessageBubble` renders one of four states based on `ChatMessage`:
- User message (role=`user`): right-aligned blue rounded-bubble, white text, timestamp bottom-right
- Bot welcome / plain (role=`bot`, no result, no loading, no error): white bubble with text
- Bot loading (loading=`true`): white bubble with bouncing dots
- Bot error (error set): light-red bubble with error message
- Bot answer (result populated): the full structured bubble above

---

## 5. Tab 2 — Faithfulness & Provenance

File: `frontend/src/components/FaithfulnessView.tsx` (273 lines).

Shows the **accumulating history** of all evaluations (newest first; older ones below an "EARLIER RESULT" divider, opacity 0.85).

If no entries yet: centered grey hint *"Ask a question in the Chat tab to see faithfulness evaluation here."*

### Per-entry layout (one card per query)

```
─────────── EARLIER RESULT ─────────── (only on older entries)

┌─ Header card ────────────────────────────────────┐
│ QUESTION                                          │
│ Which committee makes final ICOI recommendations? │
│                              [Graph RAG] [3245ms] │
└───────────────────────────────────────────────────┘

┌─ RAGAS scores card (only when status=done) ──────┐
│ RAGAS SCORES                                      │
│ Faithfulness    0.875  ████████░░ (green bar)    │
│ Answer Relevancy 0.912 █████████░                │
└───────────────────────────────────────────────────┘

┌─ Citation grades card (only when status=done) ───┐
│ CITATION GRADES                                   │
│ [3 GREEN] [1 YELLOW] [0 RED]                      │
│                                                   │
│ [GREEN] "The ICOI Committee evaluates..." [Src 1] │
│         reason: directly stated in chunk text     │
│ [YELLOW] "..." [Src 2]                            │
│         reason: scope slightly broadened          │
└───────────────────────────────────────────────────┘

┌─ Sources & Provenance card ──────────────────────┐
│ SOURCES & PROVENANCE                              │
│ ┌─[Source 1] Compliance Policy · Pg 5 · ▼ ──┐   │
│ │ first 140 chars of source text...           │   │
│ │ [expanded: full text on click]              │   │
│ └─────────────────────────────────────────────┘   │
│ ┌─[Source 2] ... [GREEN ↗ grade badge]     ─┐   │
│ │                                             │   │
│ └─────────────────────────────────────────────┘   │
└───────────────────────────────────────────────────┘
```

**Sources are grade-coloured** when a citation grade exists for them (border + background tinted Green/Yellow/Red).

### States per entry

- `isPending` → spinner + "Evaluating answer with RAGAS + citation validator…" placeholder card replaces RAGAS + grades cards
- `isError` → red error card with the error message
- `isDone` → full RAGAS + grades + sources display

Sources card shows in both pending and done states.

---

## 6. Tab 3 — Compare

File: `frontend/src/components/CompareView.tsx` (357 lines).

The "side-by-side three-paradigm" view — the thesis-demo centerpiece.

### Layout

```
┌──────────────────────────────────────────────────────────┐
│ Ask once — compare all 3 modes side by side               │
│ ┌─────────────────────────────────────┐  [ Compare ]     │
│ │ input (single-line, Enter=submit)   │                  │
│ └─────────────────────────────────────┘                  │
└──────────────────────────────────────────────────────────┘

┌─ Metrics table (after first run) ────────────────────────┐
│ METRIC          │ Normal RAG │ Graph RAG │ PageIndex     │
│ Latency         │   3.2s     │   2.8s    │    9.5s       │
│ LLM Calls       │   1        │   1       │    2          │
│ Prompt Tokens   │   1,200    │   1,150   │   2,400       │
│ Output Tokens   │   180      │   200     │   220         │
│ Total Tokens    │   1,380    │   1,350   │   2,620       │
│ Est. Cost (USD) │ $0.0084    │ $0.0083   │  $0.0153      │
│ Sources         │   5        │   5       │    5          │
│ Faithfulness    │   0.875    │   0.812   │   0.901       │
│ Answer Relevancy│   0.912    │   0.889   │   0.934       │
│ Green / Yellow /│  3 / 1 / 0 │ 2 / 1 / 1 │  4 / 0 / 0    │
│   Red           │            │           │               │
└──────────────────────────────────────────────────────────┘

┌─ 3-column results ────────────────────────────────────────┐
│ ┌─ Normal RAG ─┐ ┌─ Graph RAG ──┐ ┌─ PageIndex ─────┐    │
│ │ (3.2s)       │ │ (2.8s)       │ │ (9.5s)          │    │
│ ├──────────────┤ ├──────────────┤ ├─────────────────┤    │
│ │ Answer text  │ │ Answer text  │ │ Answer text     │    │
│ │ (plain pre-  │ │ (plain pre-  │ │ (plain pre-     │    │
│ │  wrap, no    │ │  wrap)       │ │  wrap)          │    │
│ │  markdown)   │ │              │ │                 │    │
│ │              │ │              │ │                 │    │
│ │ ┌RAGAS Scores│ │              │ │                 │    │
│ │ │ Faith 0.88 │ │              │ │                 │    │
│ │ │ Relev 0.91 │ │              │ │                 │    │
│ │ └────────────┘ │ ...          │ │ ...             │    │
│ │              │ │              │ │                 │    │
│ │ [3G][1Y]  ▼  │ │ [2G][1Y][1R]│ │ [4G]           │    │
│ │ (click to    │ │             │ │                │    │
│ │  expand cita-│ │             │ │                │    │
│ │  tion grades)│ │             │ │                │    │
│ │              │ │              │ │                │    │
│ │ ▼ 5 Sources  │ │ ▼ 5 Sources │ │ ▼ 5 Sources    │    │
│ └──────────────┘ └──────────────┘ └─────────────────┘    │
└───────────────────────────────────────────────────────────┘
```

Before first run: centered placeholder *"⚖ Enter a question above to compare all 3 retrieval modes"*

### Compare flow

1. User types question, presses Enter or clicks "Compare"
2. **Three parallel `POST /query` calls fire** (one per mode), each via `axios.post` in a separate async block
3. Each column shows "Retrieving..." while loading
4. Each column independently replaces with its result as it arrives (no wait-for-all)
5. After each `/query` returns, that mode starts polling `GET /evaluate/{query_id}` independently
6. The metrics table populates progressively (cells show "…" for pending evals, "—" for not-yet-arrived results)

### Per-column structure

Each "ModeResultCard":
- Coloured header bar (mode color) with mode name + latency
- Plain-text answer body (whitespace-preserved, NO markdown rendering — this is different from the Chat tab)
- RAGAS scores box (with bar visualizations, color-coded: green ≥0.8, yellow ≥0.5, red <0.5)
- Citation summary chips `[3G][1Y][1R]` (click expands to per-citation grade detail with claim + reason)
- Sources toggle button `▼ 5 Sources` → expands to flat list of source preview cards

---

## 7. Data types — `frontend/src/types.ts`

Copy-pasteable for the new UI:

```typescript
export type Mode = "normal" | "graph" | "pageindex";

export interface SourceItem {
  source_num: number;
  doc_name: string;
  page_number: number | string;
  section: string;
  text: string;
}

export interface CitationGrade {
  claim: string;
  source_num: number | string;
  grade: "GREEN" | "YELLOW" | "RED";
  reason: string;
}

export interface RagasScores {
  faithfulness: number;        // 0-1
  answer_relevancy: number;    // 0-1
  context_precision?: number;
}

export interface QueryMetrics {
  latency_ms: number;
  llm_calls: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number;
}

export interface QueryResponse {
  query_id: string;
  question: string;
  mode: string;
  answer: string;             // contains [Source N] markers + markdown
  sources: SourceItem[];
  latency_ms: number;
  metrics: QueryMetrics;
}

export interface EvaluationResponse {
  query_id: string;
  status: "pending" | "done" | "error";
  citation_grades: CitationGrade[];
  ragas_scores: RagasScores | null;
  error?: string;
}

export interface EvalEntry {
  queryId: string;
  question: string;
  mode: Mode;
  latencyMs: number;
  sources: SourceItem[];
  evalResult: EvaluationResponse | null;
}

export interface ChatMessage {
  id: string;
  role: "user" | "bot";
  text: string;
  mode?: Mode;
  result?: QueryResponse;
  loading?: boolean;
  error?: string;
  timestamp?: number;
}
```

> Note: `EvalEntry` is duplicated in the current `types.ts` (lines 51-58 and 60-67) — a known bug. Keep only one definition in the rewrite.

---

## 8. API surface — `frontend/src/api.ts`

Two endpoints + a polling helper. Base URL is hardcoded to `http://localhost:8000`.

### `POST /query`

```typescript
async function queryRAG(question: string, mode: Mode, top_k: number = 5): Promise<QueryResponse>
```

Request body:
```json
{
  "question": "Which committee makes final ICOI recommendations?",
  "mode": "graph",
  "top_k": 5
}
```

Response: `QueryResponse` (see types above).

**Latency**: 2–4 s for Normal RAG / Graph RAG. 6–15 s for PageIndex normally, but **up to 107 s on relational queries against the 185-node Faculty Handbook tree** (PageIndex's 51-tool cliff — documented limitation). The UI should NOT have a short HTTP timeout. Currently uses axios default (no timeout).

**Important**: the answer text contains:
- `[Source N]` citation markers (N is 1-indexed, matches `sources[N-1].source_num`)
- Markdown formatting: `**bold**`, `*italic*`, headings (`#`, `##`, `###`), bullet lines (`-` or `•`)
- The Chat tab parses and renders this markdown; the Compare tab shows it as `whiteSpace: pre-wrap` plain text

### `GET /evaluate/{query_id}`

```typescript
async function getEvaluation(query_id: string): Promise<EvaluationResponse>
```

Returns the citation-faithfulness evaluation. **Asynchronous** — the evaluation runs in a FastAPI background task after `/query` returns. The frontend polls this every 2 s until `status === "done"` or `"error"`.

`citation_grades` is per-claim (each `[Source N]` in the answer gets one or more entries). `source_num` matches a `SourceItem.source_num`.

`ragas_scores` is null until the background eval completes. RAGAS has a 120 s hard timeout (server-side); a hung eval returns `0.0` scores instead of crashing.

### `pollEvaluation(query_id, onDone, onError?, intervalMs = 2000)`

Helper that wraps the polling loop. Returns a cancel function. The Chat and Compare tabs both use it independently.

### `GET /health`

Exists (`{"status": "ok"}`) but the frontend doesn't currently call it.

---

## 9. Critical UX behaviors the new UI should preserve

These are the behaviors that *make the demo work*. Any redesign needs to keep all of them:

| # | Behavior | Why it matters |
|---|---|---|
| 1 | **Mode is sticky across queries in Chat tab** | User wants to ask several questions in a row to one paradigm |
| 2 | **Evaluations accumulate as a history**, newest-first, never auto-clear | Demo flow: user asks several questions, then opens Faithfulness tab to review all of them at once |
| 3 | **`[Source N]` badges in the answer are clickable** → expand sources panel + scroll to + highlight the specific source for 2 s | Provenance navigation — the *entire point* of this thesis |
| 4 | **Each source card expands on click** to show full text (not just preview) | Verifiability — user can read what the LLM cited |
| 5 | **Compare runs three modes in parallel**, columns populate independently | One mode being slow (PageIndex on a hard question) shouldn't block the others from displaying |
| 6 | **RAGAS + citation evaluation runs async** via background polling, doesn't block the answer | Evaluation takes 10–60 s; user shouldn't wait for it before seeing the answer |
| 7 | **Green dot on Faithfulness tab** when a new eval completes and user hasn't viewed it | Discoverability cue |
| 8 | **"Compare with all modes →" button** in each answer bubble → switches to Compare tab pre-filled | Friction-free comparison from a single-mode result |
| 9 | **Mode color is consistent everywhere** — Normal=blue, Graph=purple, PageIndex=green | Visual identity; reduces cognitive load when scanning Faithfulness history |
| 10 | **Citation grades color the source cards** in the Faithfulness tab (border + tint) | At-a-glance "is this answer well-cited?" — the thesis's core question |
| 11 | **Markdown rendering in Chat answers** (`**bold**`, `*italic*`, headings, bullets) | The LLM produces structured answers; flat plain text loses semantic structure |
| 12 | **`PageIndex` slow-query tolerance** — no aggressive HTTP timeouts | The 51-tool cliff is real; cutting off 100+ s queries breaks one of the three modes |

---

## 10. What's currently missing / improvable

The current UI works but has rough edges the new build should consider:

1. **No streaming** — answer appears all at once after the full LLM call. With Azure OpenAI streaming support, the bot bubble could fill in token-by-token (much better UX for PageIndex's slow queries especially).
2. **Compare tab answer body has no markdown rendering** — just plain `whiteSpace: pre-wrap` text. Should match the Chat tab's markdown parser.
3. **`EvalEntry` interface is duplicated** in `types.ts` (definitely a bug — keep one).
4. **No keyboard shortcuts** beyond Enter-to-send. A serious demo would benefit from ⌘K to jump tabs, J/K to navigate Faithfulness history, etc.
5. **No request cancellation** — if the user changes their mind mid-query, there's no UI for canceling. Axios calls run to completion.
6. **Sources panel doesn't paginate** — for queries with many sources this gets long. Some retrieval modes (Graph RAG four-pillar stack) often return 5 sources but each is dense; expanding all of them produces a wall of text.
7. **No way to see the raw `[Source N]` mapping** — clicking the badge highlights the card but doesn't explicitly show "Source 3 = ICOI Committee chunk on Doc 6 page 7". Power users want this.
8. **No dark mode** — fixed light theme.
9. **No persistent state** — refreshing the page clears chat history + evaluations. Could use localStorage for a stickier demo.
10. **No download/export** — user can't download the chat history or evaluation results as JSON / Markdown for their thesis writeup.
11. **No view of Pillar 9 trace data** — the Graph RAG backend writes per-query JSON traces to `logs/graph_rag/` when env var `GRAPH_RAG_TRACE=1`. The frontend currently doesn't expose this (which-pillar-surfaced-the-winning-entity, per-phase timings, citation coverage metric). This would be the single most thesis-valuable addition.

---

## 11. The 3 paradigms — answer-shape signatures the UI may want to surface

These differ enough that the UI could subtly hint at *why* each paradigm is producing what it's producing:

| Paradigm | Source-card shape | Typical answer text shape | Distinctive UI cue idea |
|---|---|---|---|
| **Normal RAG** | Each source = one chunk from `Faculty Handbook.json`, ~200-500 tokens, with `char_start:char_end` offsets. Section heading from LlamaParse JSON. | Concise paragraph(s), 2–5 `[Source N]` citations. Tends to copy phrasings from the chunks. | "char range" badge on source card |
| **Graph RAG** | Each source = an entity from the Neo4j graph + the chunk it's mentioned in. Source-card has `Entity:` field (post-fix; the old `Related:` line is dropped). Multiple sources can share an entity if PPR walks returned the same entity twice with different chunks. | Often bullet-structured. Tends to cite more sources per claim (3–6 `[Source N]`). After the 2026-05-26 over-claim fix, more conservative on relational claims. | Entity chip on source card |
| **PageIndex** | Each source = a whole section from the tree (start_page → end_page, typically 1–4 pages of contiguous content). Section title is the navigation breadcrumb. | More structured (often with explicit headings echoing the tree section). Cites whole sections rather than chunks. Slowest. | Section breadcrumb on source card; latency warning if >30s |

---

## 12. Files that constitute the current frontend (for reference, not to copy)

```
frontend/
├── package.json
├── tsconfig.json
├── tsconfig.app.json
├── tsconfig.node.json
├── vite.config.ts
├── eslint.config.js
├── index.html
└── src/
    ├── main.tsx                   # 10 lines — ReactDOM bootstrap, mounts <App />
    ├── App.tsx                    # 160 lines — top bar + tab switcher + state
    ├── api.ts                     # 53 lines — axios wrappers + pollEvaluation
    ├── types.ts                   # 78 lines — TS interfaces (EvalEntry duplicated bug)
    ├── App.css                    # minimal
    ├── index.css                  # minimal
    └── components/
        ├── ChatView.tsx           # 164 lines — chat tab top-level
        ├── ChatMessage.tsx        # 442 lines — message bubble (biggest file; has the markdown parser + source cards + interaction logic)
        ├── ModeSelector.tsx       # 44 lines — UNUSED in current code (chat has its own inline mode selector)
        ├── CompareView.tsx        # 357 lines — compare tab incl. metrics table + 3 mode columns
        ├── FaithfulnessView.tsx   # 273 lines — faithfulness history list
        ├── SourceList.tsx         # 65 lines — UNUSED
        ├── CitationBadge.tsx      # 95 lines — UNUSED
        └── RagasPanel.tsx         # 46 lines — UNUSED
```

> Four files in `components/` are vestigial (built earlier, not currently imported). The new UI can ignore them.

---

## 13. Backend running config (for local dev)

The new UI must talk to the same backend. To run it locally:

```bash
# from project root
.venv/Scripts/uvicorn api.main:app --reload --port 8000 --reload-dir api --reload-dir src
```

Health check: `GET http://localhost:8000/health` → `{"status":"ok"}`

Backend prerequisites for the three paradigms to work:
- **Normal RAG**: Qdrant Cloud (free tier) + Azure OpenAI keys in `.env`
- **Graph RAG**: Neo4j local service (`thesis-mdv2` database) + GDS plugin installed
- **PageIndex**: cached trees in `data/pageindex/*.json` (12 trees currently)

If any are down, that mode returns a 500 error which the frontend renders as a red error bubble.

---

## 14. Suggested redesign hooks (optional, ignore if you have your own vision)

If you want to take the redesign further than a re-skin, the highest-value additions:

1. **Trace viewer** for Graph RAG (visualize Pillar 9 JSON traces — BM25 top, PPR seeds + top, RRF fused, per-pillar timings, citation coverage). This is *the* thesis-grade observability story.
2. **Continuous faithfulness score side-by-side with G/Y/R** — the `_run_full_eval_pilot.py` produces both; the API doesn't expose continuous yet but it's a one-endpoint add.
3. **Per-archetype hit-rate dashboard** — pulls from `data/test_set/test_questions_pilot.json` + the pilot result JSONs, shows which paradigm wins which archetype. Thesis-defense-ready.
4. **Streaming answers** — Azure OpenAI supports SSE streaming; would dramatically improve the "PageIndex is loading for 90 s" UX.
5. **Saved query collections** — pin frequent test questions (the 7 pilot examples currently in `data/test_set/test_questions_pilot.json`) for one-click rerun.
6. **Export to Markdown** for the thesis writeup — every chat history / Compare result is rich enough to be a thesis figure as-is.

---

## 15. The 7 canonical demo questions (for testing the new UI)

These are the live pilot questions the current backend has been evaluated against — useful for testing the new UI against known-good behavior:

```
Q-1.1  Within how many hours must a lost, stolen, or compromised personally owned
       device that accesses sensitive institutional data be reported under U-M's
       Security of Personally Owned Devices policy?

Q-1.2  Which Michigan state law governs conflicts of interest when the University
       enters a contract with a supplier affiliated with a university employee?

Q-3.1  Which institutional official is responsible for oversight of research,
       sponsored projects, and technology transfer agreements at U-M?

Q-3.2  Which committee makes final recommendations on Institutional Conflicts of
       Interest (ICOIs) at U-M, and to whom does it report those recommendations?

Q-5.1  What is the difference between an Institutional Conflict of Interest (ICOI)
       and an individual Conflict of Interest in research at U-M, and which
       oversight body handles each?

Q-6.1  Under U-M's Responsible Use of Information Resources policy (SPG 601.07),
       may university email lists or listservs be used to campaign for or against a
       ballot initiative or political candidate?

Q-7.2  What is U-M's official policy on the percentage range of annual salary
       increases for tenured faculty?
```

Q-3.1 will be **slow on PageIndex** (~107 s) — that's expected behavior, not a bug. The 51-tool cliff is one of the documented findings.
Q-6.1 should produce a different answer in each paradigm — PageIndex answers "No" with cited prohibited-uses text; Normal and Graph both correctly abstain.
Q-7.2 should make all three modes abstain (no salary-percentage policy in the corpus); if any mode confidently asserts a percentage, it's a confabulation worth flagging.
