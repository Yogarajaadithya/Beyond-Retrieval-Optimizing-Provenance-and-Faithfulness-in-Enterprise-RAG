import axios from "axios";
import type { Mode, QueryResponse, EvaluationResponse, SourceItem } from "./types";

const BASE_URL = "http://localhost:8000";

// ── SSE streaming (POST /query/stream) ────────────────────────────────────────

export interface StreamHandlers {
  onSources?: (sources: SourceItem[]) => void;
  onToken?:   (token: string) => void;
  onDone?:    (response: QueryResponse) => void;
  onError?:   (error: string) => void;
}

/**
 * Streams an answer from POST /query/stream as SSE.
 * Events emitted by the server:
 *   • sources → SourceItem[]
 *   • token   → incremental answer text (string)
 *   • done    → full QueryResponse
 *   • error   → error string
 *
 * Returns a cancel function. Calling it aborts the underlying fetch.
 */
export function queryRAGStream(
  question: string,
  mode: Mode,
  handlers: StreamHandlers,
  top_k: number = 5,
  corpus: string = "corpus1",
): () => void {
  const controller = new AbortController();

  (async () => {
    try {
      const resp = await fetch(`${BASE_URL}/query/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, mode, top_k, corpus }),
        signal: controller.signal,
      });
      if (!resp.ok || !resp.body) {
        handlers.onError?.(`HTTP ${resp.status}`);
        return;
      }

      const reader  = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        // SSE events are separated by a blank line ("\n\n")
        let sep: number;
        while ((sep = buffer.indexOf("\n\n")) !== -1) {
          const rawEvent = buffer.slice(0, sep);
          buffer = buffer.slice(sep + 2);
          dispatchSSE(rawEvent, handlers);
        }
      }
    } catch (e) {
      if ((e as Error)?.name === "AbortError") return;
      handlers.onError?.(e instanceof Error ? e.message : "Stream failed");
    }
  })();

  return () => controller.abort();
}

function dispatchSSE(raw: string, handlers: StreamHandlers): void {
  let eventName = "message";
  const dataLines: string[] = [];
  for (const line of raw.split("\n")) {
    if (line.startsWith("event:"))     eventName = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
  }
  if (dataLines.length === 0) return;

  let data: any;
  try { data = JSON.parse(dataLines.join("\n")); }
  catch { return; }

  switch (eventName) {
    case "sources": handlers.onSources?.(data.sources as SourceItem[]); break;
    case "token":   handlers.onToken?.(data.token as string);           break;
    case "done":    handlers.onDone?.(data as QueryResponse);           break;
    case "error":   handlers.onError?.(data.error as string);           break;
  }
}

export async function queryRAG(
  question: string,
  mode: Mode,
  top_k: number = 5,
  corpus: string = "corpus1"
): Promise<QueryResponse> {
  const response = await axios.post<QueryResponse>(`${BASE_URL}/query`, {
    question,
    mode,
    top_k,
    corpus,
  });
  return response.data;
}

export async function getEvaluation(query_id: string): Promise<EvaluationResponse> {
  const response = await axios.get<EvaluationResponse>(`${BASE_URL}/evaluate/${query_id}`);
  return response.data;
}

/**
 * Polls /evaluate/{query_id} every `intervalMs` until status is "done" or "error".
 * Calls `onDone` with the final result.
 * Returns a cancel function — call it to stop polling.
 */
export function pollEvaluation(
  query_id: string,
  onDone: (result: EvaluationResponse) => void,
  onError?: (err: unknown) => void,
  intervalMs = 2000
): () => void {
  let cancelled = false;

  const poll = async () => {
    if (cancelled) return;
    try {
      const result = await getEvaluation(query_id);
      if (result.status === "pending") {
        setTimeout(poll, intervalMs);
      } else {
        onDone(result);
      }
    } catch (err) {
      if (!cancelled) onError?.(err);
    }
  };

  poll();
  return () => { cancelled = true; };
}
