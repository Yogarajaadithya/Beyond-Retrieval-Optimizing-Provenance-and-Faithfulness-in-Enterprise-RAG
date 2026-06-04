---
name: 2026-05-26-defer-frontend-trace-viewer
description: A frontend-visible trace viewer for [[Graph-RAG-Pillar-9-Observability|Pillar 9]] was built end-to-end this session (GET /trace/{query_id} endpoint + GraphRAGResult.trace field + React TraceViewer component) then immediately removed per user request. The disk-write trace logger (env-gated, predates today) is untouched and still works.
metadata:
  type: decision
---

# Decision: Defer Frontend Trace Viewer for Pillar 9

**Tags**: #decision #deferred-work #scope-control #ui-revert

## Status

📌 **Deferred (built and reverted in same session, 2026-05-26).** The capability to expose per-query Pillar 9 traces in the React UI was implemented end-to-end and immediately removed. The underlying disk-write trace logger from 2026-05-25 ([[Graph-RAG-Pillar-9-Observability]]) is **unchanged and fully functional**.

## Date

2026-05-26

## Context

Earlier in the session a frontend Trace Viewer was built to expose the per-query Graph RAG retrieval trace through the UI, sitting alongside the chat bubble. The motivation was directly thesis-relevant: examiners asking *"why did Graph RAG return Source 1 instead of Source 4?"* could see the BM25 top-K, PPR seeds, RRF fusion, and per-phase timings without leaving the demo.

After viewing the implementation, the user asked what the UI block was, received an explanation, then said: *"no need of it for now remove it"*. The end-to-end removal followed.

## What was built (and removed)

### Backend (added then reverted)

- `GET /trace/{query_id}` endpoint in [api/routes/query.py](../../api/routes/query.py) returning the in-memory trace dict for a query
- In-memory `_trace_store: dict[str, dict]` keyed by query_id
- `_run_graph()` signature changed from 2-tuple `(answer, sources)` → 3-tuple `(answer, sources, trace)` to surface the trace
- `GraphRAGResult.trace: dict = field(default_factory=dict)` field added to [src/graph_rag/pipeline.py](../../src/graph_rag/pipeline.py)
- Per-query trace assembly in `GraphRAGPipeline.query()` (retrieval trace + answer validation + tokens summary)

### Frontend (added then reverted)

- `frontend/src/components/TraceViewer.tsx` — new React component (lazy-fetched per bubble, rendered keywords / BM25 top / PPR seeds / RRF fused / per-phase timings / citation coverage)
- `getTrace(query_id)` + `TraceData` interface in `frontend/src/api.ts`
- `showTrace` boolean state in `App.tsx` plumbed through `ChatView` → `Sidebar` (with checkbox) → `ChatMessage` (conditionally rendering `<TraceViewer>`)

### Final state after removal

All of the above is gone. Reverted via the inverse of every edit. Verified: TypeScript compiles, Python syntax checks pass, `/query/stream` (the same session's other backend addition) still works end-to-end.

## What stays intact

The Pillar 9 work from 2026-05-25 is **fully preserved**:

- [src/graph_rag/trace_logger.py](../../src/graph_rag/trace_logger.py) — `write_trace()` and `validate_answer_citations()` are unchanged
- Env-var-gated disk writes: setting `GRAPH_RAG_TRACE=1` still drops a per-query JSON to `logs/graph_rag/<timestamp>_<slug>.json` exactly as before
- The retrieval-side trace dict is still built (it always was — `GraphRetrievalResult.trace` predates today)
- The pipeline's existing branch that calls `write_trace()` under `TRACE_ENABLED` is untouched

So **offline trace analysis still works**. The only thing removed is the in-flight, frontend-visible exposure of those traces.

## Why deferred (not killed)

1. **User-stated preference** — for now, not needed. The user controls scope, and the demo UX without it is cleaner (one fewer expandable panel inside each bubble).

2. **The capability is well-understood** — the implementation pattern is now known (backend in-memory store keyed by query_id; SSE-style or REST endpoint; lazy fetch from frontend per bubble). If it's wanted later for a thesis defense, restoring is ~30 minutes of work from git history.

3. **No thesis blocker** — the [[Graph-RAG-Pillar-9-Observability|Pillar 9]] story is already satisfied by the disk-write trace logger plus `validate_answer_citations()` running in-flight. Examiners can be shown trace JSON files directly from `logs/graph_rag/` if asked.

4. **The session's other backend addition stays** — [[2026-05-26_sse-streaming-endpoint-added|/query/stream]] was built in the same session and remains in place. The two additions are unrelated; this revert doesn't affect that one.

## What would trigger a revisit

The frontend trace viewer becomes worth restoring if:

- Examiner feedback during a mock defense surfaces a desire to see retrieval intermediates live (the disk JSONs aren't expressive enough during a demo flow)
- A specific Graph RAG failure case during the [[Test-Dataset-Pilot|pilot]] scale-up needs per-query debugging that's faster to do in the UI than by tailing log files
- The thesis writing process wants screenshots of the trace viewer as a figure for the Implementation chapter (the disk JSONs aren't UI-shaped)

## Related

- [[Graph-RAG-Pillar-9-Observability]] — the underlying observability mechanism (intact)
- [[2026-05-25_pillar-1-bm25-implemented-verified]] — Pillar 9 implementation note (intact)
- [[2026-05-26_sse-streaming-endpoint-added]] — the other backend addition from this session (kept)
- [src/graph_rag/trace_logger.py](../../src/graph_rag/trace_logger.py) — disk-write trace logger (unchanged)
