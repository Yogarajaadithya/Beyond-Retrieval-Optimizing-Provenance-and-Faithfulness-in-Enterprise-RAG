import axios from "axios";
import type { Mode, QueryResponse, EvaluationResponse } from "./types";

const BASE_URL = "http://localhost:8000";

export async function queryRAG(
  question: string,
  mode: Mode,
  top_k: number = 5
): Promise<QueryResponse> {
  const response = await axios.post<QueryResponse>(`${BASE_URL}/query`, {
    question,
    mode,
    top_k,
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
