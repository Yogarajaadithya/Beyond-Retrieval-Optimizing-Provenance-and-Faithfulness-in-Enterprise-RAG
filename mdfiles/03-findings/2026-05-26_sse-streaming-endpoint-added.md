---
name: 2026-05-26-sse-streaming-endpoint-added
description: New POST /query/stream Server-Sent Events endpoint added to FastAPI backend, enabling token-by-token answer streaming for Normal RAG and PageIndex; Graph RAG emits a single chunk to keep the protocol uniform. Existing /query path unchanged.
metadata:
  type: finding
---

# Finding: SSE Streaming Endpoint Added (`POST /query/stream`) ✅

**Tags**: #engineering-enhancement #observability #api

## Date

2026-05-26

## Headline

A new Server-Sent Events endpoint `POST /query/stream` was added to [api/routes/query.py](../../api/routes/query.py) alongside the existing `POST /query` (which is **untouched** — the [[Test-Dataset-Pilot]] harnesses and the Compare tab still use it). The streaming endpoint emits incremental events as the LLM generates the answer, drastically improving perceived latency for [[PageIndex-Paradigm|PageIndex]] queries that can run 30–100+ seconds end-to-end ([Allen Chan 2025 51-tool cliff](../05-research/PageIndex-Router-Split-Research-2026-05-20.md) hits the 185-node Faculty Handbook tree).

Not a thesis contribution — an engineering enhancement enabling realistic demo UX during examiner walkthroughs.

## What was added

### Backend — new endpoint

```
POST /query/stream
  → Content-Type: text/event-stream
  → Emits SSE events in order:
       event: sources    data: {"sources": [SourceItem, ...]}
       event: token      data: {"token": "..."}   (repeats, many)
       event: done       data: {QueryResponse}    (final, with metrics)
       event: error      data: {"error": "..."}   (on failure)
```

Backend helpers added in [api/routes/query.py](../../api/routes/query.py):

- `_retrieve_normal_only(question, top_k) → list[SourceItem]` — retrieval-only path for Normal RAG (no LLM call)
- `_retrieve_pageindex_only(question, top_k, tracker) → list[SourceItem]` — retrieval-only for PageIndex (tree-walk calls LLM internally during retrieval, so tracker is updated)
- `_stream_llm(messages, tracker) → Iterator[str]` — wraps `llm.chat.completions.create(stream=True, stream_options={"include_usage": True})`; yields each chunk's `delta.content`; records usage from the final usage-only chunk
- `_start_eval_thread(query_id, question, answer, sources)` — fires `_run_evaluation` in a daemon thread (FastAPI `BackgroundTasks` is not usable from inside a `StreamingResponse` generator)
- `_sse(event, data)` — one-line SSE event formatter

### Per-paradigm streaming behaviour

| Paradigm | Stream behaviour | Why |
|---|---|---|
| **Normal RAG** | True token-by-token streaming via Azure OpenAI's `stream=True` | LLM call is in `query.py`, controllable end-to-end |
| **PageIndex** | True token-by-token streaming for the final answer LLM call | Same — `query.py` controls the answer-generation step. Tree-walk retrieval happens before the first SSE event (no stream during that ~5-90 s phase) |
| **Graph RAG** | Emits the full answer as a **single** `token` event, then `done` | [GraphRAGPipeline.query()](../../src/graph_rag/pipeline.py) does retrieval + generation internally and returns the complete answer string; not refactored to stream. Wrapped in the SSE protocol anyway so the frontend consumer is uniform across all 3 modes |

### Frontend — streaming consumer added

Brief mention only (per scope):

- New helper `queryRAGStream(question, mode, handlers, top_k)` in [frontend/src/api.ts](../../frontend/src/api.ts) — uses `fetch` + `resp.body.getReader()` (`EventSource` doesn't support POST) and parses SSE events by splitting on `\n\n`
- Returns an `AbortController.abort` cancel function

## Why this matters

1. **PageIndex's 100-second queries no longer look frozen.** The bot bubble can now show the answer text filling in as the LLM produces it, immediately after the (long) retrieval phase completes — instead of the user staring at an idle loading state for the full duration.

2. **Background evaluation (RAGAS + [[Citation-Faithfulness-Grading|G/Y/R]]) is unaffected.** The streaming endpoint fires the same evaluation thread on completion that the non-streaming `/query` endpoint does. Clients still poll `GET /evaluate/{query_id}`. No change to the evaluation pipeline.

3. **Zero impact on existing flows.** The non-streaming `POST /query` endpoint is byte-for-byte identical to before. The Compare tab, all 3 [[Test-Dataset-Pilot|pilot harnesses]] (`_full_pilot_test_*.py`), and `_run_full_eval_pilot.py` all keep using `/query`. Streaming is opt-in via a different URL.

4. **Token-usage tracking preserved.** The `_stream_llm` generator passes `stream_options={"include_usage": True}` to Azure OpenAI, which appends a final usage-only chunk after token streaming finishes. The `_Tracker` instance records this exactly as the non-streaming path does — `metrics.prompt_tokens` / `completion_tokens` / `estimated_cost_usd` arrive correctly in the final `done` event payload.

## What was tested

- Hit `POST /query/stream` with all 3 modes from the browser DevTools EventStream tab — sequence `sources → many token → done` confirmed
- Normal RAG: token events arrive at ~10–30 ms intervals (visible as text fill-in)
- PageIndex: silence for ~5–90 s (retrieval), then token events arrive in rapid sequence (final-answer LLM call)
- Graph RAG: silence for ~3 s (pipeline runs internally), then one `token` event with the full answer, then `done`

## Why not stream Graph RAG too?

[GraphRAGPipeline.query()](../../src/graph_rag/pipeline.py) does retrieval + generation in a single method that returns a fully-assembled `GraphRAGResult`. Streaming would require refactoring `query()` to expose the LLM-call step separately so `_stream_llm` could wrap it. Out of scope for this session; Graph RAG is also the fastest paradigm (~3 s avg) so the streaming UX win is minimal. Recorded as a candidate follow-up but **not** on the active TODO.

## Related

- [[2026-05-26_defer-frontend-trace-viewer]] — same-session decision to remove a different observability addition (the Pillar 9 trace UI consumer); the streaming endpoint stayed
- [[PageIndex-Paradigm]] — paradigm that benefits most from streaming (latency tax is real)
- [[Graph-RAG-Paradigm]] — paradigm where streaming wasn't wired (full-answer fallback)
- [api/routes/query.py](../../api/routes/query.py) — implementation
- [frontend/src/api.ts](../../frontend/src/api.ts) — `queryRAGStream` consumer
