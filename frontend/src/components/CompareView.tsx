import { useState } from "react";
import { queryRAG, pollEvaluation } from "../api";
import type { Mode, QueryResponse, EvaluationResponse } from "../types";

// ── Metrics table ─────────────────────────────────────────────────────────────

function MetricsTable({
  results,
  evals,
}: {
  results: Record<Mode, QueryResponse | null>;
  evals:   Record<Mode, EvaluationResponse | null>;
}) {
  const modes: { id: Mode; label: string; color: string }[] = [
    { id: "normal",    label: "Normal RAG",  color: "#2563eb" },
    { id: "graph",     label: "Graph RAG",   color: "#7c3aed" },
    { id: "pageindex", label: "PageIndex",   color: "#059669" },
  ];

  const rows: { label: string; getValue: (m: Mode) => string }[] = [
    { label: "Latency",        getValue: (m) => results[m] ? `${(results[m]!.metrics.latency_ms / 1000).toFixed(1)}s` : "—" },
    { label: "LLM Calls",      getValue: (m) => results[m] ? String(results[m]!.metrics.llm_calls) : "—" },
    { label: "Prompt Tokens",  getValue: (m) => results[m] ? results[m]!.metrics.prompt_tokens.toLocaleString() : "—" },
    { label: "Output Tokens",  getValue: (m) => results[m] ? results[m]!.metrics.completion_tokens.toLocaleString() : "—" },
    { label: "Total Tokens",   getValue: (m) => results[m] ? results[m]!.metrics.total_tokens.toLocaleString() : "—" },
    { label: "Est. Cost (USD)",getValue: (m) => results[m] ? `$${results[m]!.metrics.estimated_cost_usd.toFixed(4)}` : "—" },
    { label: "Sources",        getValue: (m) => results[m] ? String(results[m]!.sources.length) : "—" },
    { label: "Faithfulness",   getValue: (m) => evals[m]?.ragas_scores ? evals[m]!.ragas_scores!.faithfulness.toFixed(3) : evals[m]?.status === "pending" ? "…" : "—" },
    { label: "Answer Relevancy", getValue: (m) => evals[m]?.ragas_scores ? evals[m]!.ragas_scores!.answer_relevancy.toFixed(3) : evals[m]?.status === "pending" ? "…" : "—" },
    { label: "Green / Yellow / Red", getValue: (m) => {
      if (!evals[m] || evals[m]!.status === "pending") return evals[m] ? "…" : "—";
      const g = evals[m]!.citation_grades ?? [];
      const green  = g.filter((x) => x.grade === "GREEN").length;
      const yellow = g.filter((x) => x.grade === "YELLOW").length;
      const red    = g.filter((x) => x.grade === "RED").length;
      return `${green} / ${yellow} / ${red}`;
    }},
  ];

  const anyResult = modes.some((m) => results[m.id]);
  if (!anyResult) return null;

  return (
    <div style={{
      background: "#fff", borderRadius: "12px",
      boxShadow: "0 1px 3px rgba(0,0,0,0.08)", overflow: "hidden", flexShrink: 0,
    }}>
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "13px" }}>
        <thead>
          <tr style={{ background: "#f9fafb" }}>
            <th style={{ padding: "10px 16px", textAlign: "left", fontWeight: 700, color: "#6b7280", fontSize: "11px", letterSpacing: "0.05em", borderBottom: "1px solid #e5e7eb", width: "160px" }}>
              METRIC
            </th>
            {modes.map((m) => (
              <th key={m.id} style={{
                padding: "10px 16px", textAlign: "center", fontWeight: 700,
                color: m.color, fontSize: "12px", borderBottom: "1px solid #e5e7eb",
              }}>
                {m.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={row.label} style={{ background: i % 2 === 0 ? "#fff" : "#f9fafb" }}>
              <td style={{ padding: "8px 16px", color: "#374151", fontWeight: 500, borderBottom: "1px solid #f3f4f6", fontSize: "12px" }}>
                {row.label}
              </td>
              {modes.map((m) => (
                <td key={m.id} style={{
                  padding: "8px 16px", textAlign: "center",
                  color: results[m.id] ? "#111827" : "#9ca3af",
                  borderBottom: "1px solid #f3f4f6", fontVariantNumeric: "tabular-nums",
                }}>
                  {row.getValue(m.id)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const MODES: { id: Mode; label: string; color: string }[] = [
  { id: "normal",    label: "Normal RAG",  color: "#2563eb" },
  { id: "graph",     label: "Graph RAG",   color: "#7c3aed" },
  { id: "pageindex", label: "PageIndex",   color: "#059669" },
];

const GRADE_STYLE: Record<string, { bg: string; color: string; border: string }> = {
  GREEN:  { bg: "#f0fdf4", color: "#166534", border: "#bbf7d0" },
  YELLOW: { bg: "#fefce8", color: "#854d0e", border: "#fde68a" },
  RED:    { bg: "#fef2f2", color: "#991b1b", border: "#fecaca" },
};

function ScoreBar({ label, value }: { label: string; value: number }) {
  const pct = Math.round(value * 100);
  const color = pct >= 80 ? "#16a34a" : pct >= 50 ? "#d97706" : "#dc2626";
  return (
    <div style={{ marginBottom: "6px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: "12px", marginBottom: "3px" }}>
        <span style={{ color: "#6b7280" }}>{label}</span>
        <span style={{ fontWeight: 700, color }}>{value.toFixed(3)}</span>
      </div>
      <div style={{ height: "5px", background: "#e5e7eb", borderRadius: "999px" }}>
        <div style={{ height: "100%", width: `${pct}%`, background: color, borderRadius: "999px" }} />
      </div>
    </div>
  );
}

function ModeResultCard({
  mode,
  result,
  evalResult,
  loading,
  error,
}: {
  mode: { id: Mode; label: string; color: string };
  result: QueryResponse | null;
  evalResult: EvaluationResponse | null;
  loading: boolean;
  error: string | null;
}) {
  const [showSources, setShowSources] = useState(false);
  const [showCitations, setShowCitations] = useState(false);

  const grades      = evalResult?.citation_grades ?? [];
  const ragas       = evalResult?.ragas_scores;
  const green       = grades.filter((g) => g.grade === "GREEN").length;
  const yellow      = grades.filter((g) => g.grade === "YELLOW").length;
  const red         = grades.filter((g) => g.grade === "RED").length;
  const evalPending = result && (!evalResult || evalResult.status === "pending");

  return (
    <div style={{
      flex: 1, background: "#fff", borderRadius: "12px",
      border: `2px solid ${mode.color}33`, overflow: "hidden",
      display: "flex", flexDirection: "column", minWidth: 0,
    }}>
      {/* Header */}
      <div style={{
        background: mode.color, color: "#fff", padding: "12px 16px",
        fontWeight: 700, fontSize: "14px",
        display: "flex", alignItems: "center", justifyContent: "space-between",
      }}>
        {mode.label}
        {result && (
          <span style={{ fontSize: "11px", fontWeight: 400, opacity: 0.85 }}>
            {(result.latency_ms / 1000).toFixed(1)}s
          </span>
        )}
      </div>

      <div style={{ padding: "16px", flex: 1, overflowY: "auto" }}>
        {loading && (
          <div style={{ color: "#6b7280", fontStyle: "italic", fontSize: "14px" }}>Retrieving...</div>
        )}

        {error && (
          <div style={{ color: "#dc2626", fontSize: "13px" }}>{error}</div>
        )}

        {result && (
          <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
            {/* Answer */}
            <div style={{ fontSize: "13px", lineHeight: "1.75", color: "#111827", whiteSpace: "pre-wrap" }}>
              {result.answer}
            </div>

            {/* RAGAS */}
            <div style={{ background: "#f9fafb", borderRadius: "8px", padding: "10px 12px", border: "1px solid #e5e7eb" }}>
              <div style={{ fontSize: "10px", fontWeight: 700, color: "#6b7280", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: "8px" }}>
                RAGAS Scores
              </div>
              {evalPending && (
                <div style={{ fontSize: "12px", color: "#9ca3af", fontStyle: "italic" }}>Evaluating...</div>
              )}
              {ragas && (
                <>
                  <ScoreBar label="Faithfulness" value={ragas.faithfulness} />
                  <ScoreBar label="Relevancy" value={ragas.answer_relevancy} />
                </>
              )}
            </div>

            {/* Citation summary */}
            {(grades.length > 0 || evalPending) && (
              <div>
                {evalPending ? (
                  <div style={{ fontSize: "12px", color: "#9ca3af", fontStyle: "italic" }}>Loading citation grades...</div>
                ) : (
                  <button
                    onClick={() => setShowCitations(!showCitations)}
                    style={{ background: "none", border: "none", cursor: "pointer", padding: 0, display: "flex", gap: "5px", flexWrap: "wrap" }}
                  >
                    {green  > 0 && <span style={{ fontSize: "11px", fontWeight: 700, padding: "2px 7px", borderRadius: "999px", background: "#f0fdf4", color: "#166534", border: "1px solid #bbf7d0" }}>{green}G</span>}
                    {yellow > 0 && <span style={{ fontSize: "11px", fontWeight: 700, padding: "2px 7px", borderRadius: "999px", background: "#fefce8", color: "#854d0e", border: "1px solid #fde68a" }}>{yellow}Y</span>}
                    {red    > 0 && <span style={{ fontSize: "11px", fontWeight: 700, padding: "2px 7px", borderRadius: "999px", background: "#fef2f2", color: "#991b1b", border: "1px solid #fecaca" }}>{red}R</span>}
                    <span style={{ fontSize: "11px", color: "#6b7280" }}>{showCitations ? "▲" : "▼"}</span>
                  </button>
                )}

                {showCitations && (
                  <div style={{ marginTop: "8px", display: "flex", flexDirection: "column", gap: "6px" }}>
                    {grades.map((g, i) => {
                      const s = GRADE_STYLE[g.grade] || GRADE_STYLE.RED;
                      return (
                        <div key={i} style={{ padding: "8px 10px", borderRadius: "6px", background: s.bg, border: `1px solid ${s.border}` }}>
                          <span style={{ fontSize: "10px", fontWeight: 700, color: s.color }}>{g.grade} [Src {g.source_num}]</span>
                          <div style={{ fontSize: "12px", color: "#111827", marginTop: "2px" }}>"{g.claim.slice(0, 80)}{g.claim.length > 80 ? "..." : ""}"</div>
                          <div style={{ fontSize: "11px", color: s.color, fontStyle: "italic", marginTop: "2px" }}>{g.reason}</div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            )}

            {/* Sources toggle */}
            <button
              onClick={() => setShowSources(!showSources)}
              style={{
                background: "none", border: "1px solid #e5e7eb", cursor: "pointer",
                padding: "5px 10px", borderRadius: "6px", fontSize: "11px",
                color: "#6b7280", width: "fit-content",
              }}
            >
              {showSources ? "▲" : "▼"} {result.sources.length} Sources
            </button>

            {showSources && (
              <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                {result.sources.map((src) => (
                  <div key={src.source_num} style={{ padding: "8px 10px", borderRadius: "6px", background: "#f9fafb", border: "1px solid #e5e7eb" }}>
                    <div style={{ display: "flex", gap: "6px", alignItems: "center", marginBottom: "4px", flexWrap: "wrap" }}>
                      <span style={{ fontSize: "10px", fontWeight: 700, background: "#eff6ff", color: "#1d4ed8", padding: "1px 6px", borderRadius: "3px" }}>
                        Src {src.source_num}
                      </span>
                      <span style={{ fontSize: "11px", color: "#6b7280" }}>Pg {src.page_number}</span>
                      {src.section && <span style={{ fontSize: "11px", color: "#6b7280" }}>| {src.section.slice(0, 30)}</span>}
                    </div>
                    <div style={{ fontSize: "11px", color: "#4b5563", lineHeight: "1.5" }}>
                      {src.text.slice(0, 150)}{src.text.length > 150 ? "..." : ""}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export default function CompareView({ prefillQuestion }: { prefillQuestion?: string } = {}) {
  const [question, setQuestion] = useState(prefillQuestion || "");
  const [results,   setResults]   = useState<Record<Mode, QueryResponse | null>>({ normal: null, graph: null, pageindex: null });
  const [evals,     setEvals]     = useState<Record<Mode, EvaluationResponse | null>>({ normal: null, graph: null, pageindex: null });
  const [loading,   setLoading]   = useState<Record<Mode, boolean>>({ normal: false, graph: false, pageindex: false });
  const [errors,    setErrors]    = useState<Record<Mode, string | null>>({ normal: null, graph: null, pageindex: null });
  const [hasRun,    setHasRun]    = useState(false);

  async function handleCompare() {
    if (!question.trim()) return;
    setHasRun(true);
    setResults({ normal: null, graph: null, pageindex: null });
    setEvals({ normal: null, graph: null, pageindex: null });
    setErrors({ normal: null, graph: null, pageindex: null });
    setLoading({ normal: true, graph: true, pageindex: true });

    MODES.forEach(async (mode) => {
      try {
        const data = await queryRAG(question.trim(), mode.id);
        setResults((prev) => ({ ...prev, [mode.id]: data }));
        // Start polling evaluation for this mode
        pollEvaluation(data.query_id, (evalData) => {
          setEvals((prev) => ({ ...prev, [mode.id]: evalData }));
        });
      } catch (e) {
        setErrors((prev) => ({ ...prev, [mode.id]: e instanceof Error ? e.message : "Failed" }));
      } finally {
        setLoading((prev) => ({ ...prev, [mode.id]: false }));
      }
    });
  }

  return (
    <div style={{ height: "100%", display: "flex", flexDirection: "column", gap: "16px" }}>
      {/* Input */}
      <div style={{ background: "#fff", borderRadius: "12px", padding: "16px", boxShadow: "0 1px 3px rgba(0,0,0,0.08)" }}>
        <div style={{ fontSize: "13px", fontWeight: 600, color: "#374151", marginBottom: "10px" }}>
          Ask once — compare all 3 modes side by side
        </div>
        <div style={{ display: "flex", gap: "10px" }}>
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleCompare()}
            placeholder="Enter your question..."
            style={{
              flex: 1, padding: "10px 14px", borderRadius: "8px",
              border: "1px solid #d1d5db", fontSize: "14px", outline: "none",
              fontFamily: "inherit", color: "#111827",
            }}
          />
          <button
            onClick={handleCompare}
            disabled={!question.trim() || Object.values(loading).some(Boolean)}
            style={{
              padding: "10px 20px", borderRadius: "8px",
              background: Object.values(loading).some(Boolean) ? "#93c5fd" : "#2563eb",
              color: "#fff", border: "none", fontWeight: 700, fontSize: "14px",
              cursor: !question.trim() || Object.values(loading).some(Boolean) ? "not-allowed" : "pointer",
            }}
          >
            {Object.values(loading).some(Boolean) ? "Running..." : "Compare"}
          </button>
        </div>
      </div>

      {/* Metrics table */}
      {hasRun && <MetricsTable results={results} evals={evals} />}

      {/* 3-column results */}
      {hasRun && (
        <div style={{ display: "flex", gap: "14px", flex: 1, minHeight: 0 }}>
          {MODES.map((mode) => (
            <ModeResultCard
              key={mode.id}
              mode={mode}
              result={results[mode.id]}
              evalResult={evals[mode.id]}
              loading={loading[mode.id]}
              error={errors[mode.id]}
            />
          ))}
        </div>
      )}

      {!hasRun && (
        <div style={{
          flex: 1, display: "flex", alignItems: "center", justifyContent: "center",
          color: "#9ca3af", fontSize: "14px", flexDirection: "column", gap: "8px",
        }}>
          <div style={{ fontSize: "32px" }}>⚖</div>
          <div>Enter a question above to compare all 3 retrieval modes</div>
        </div>
      )}
    </div>
  );
}
