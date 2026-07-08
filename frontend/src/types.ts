export type Mode = "normal" | "graph" | "pageindex";
export type Corpus = "corpus1" | "corpus2";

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
  faithfulness: number;
  answer_relevancy: number;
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
  answer: string;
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
  loading?: boolean;   // pre-first-event (no sources yet)
  streaming?: boolean; // sources received, tokens still arriving
  error?: string;
  timestamp?: number;
}
