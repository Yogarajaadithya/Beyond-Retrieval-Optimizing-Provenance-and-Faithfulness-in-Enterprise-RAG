import { useState, useEffect } from "react";
import { queryRAG, pollEvaluation } from "../api";
import type { Mode, QueryResponse, EvaluationResponse } from "../types";
import { useTheme } from "../ThemeContext";
import type { ThemeColors } from "../theme";
import AnswerText from "./MarkdownAnswer";
import MetricsRadar from "./MetricsRadar";

const MODES: { id: Mode; label: string }[] = [
  { id: "normal",    label: "Normal RAG" },
  { id: "graph",     label: "Graph RAG"  },
  { id: "pageindex", label: "PageIndex"  },
];

function modeColorFor(m: Mode, c: ThemeColors): string {
  if (m === "graph")     return c.modeGraph;
  if (m === "pageindex") return c.modePageindex;
  return c.modeNormal;
}

function gradeStyles(c: ThemeColors) {
  return {
    GREEN:  { bg: c.greenBg,  color: c.green  },
    YELLOW: { bg: c.yellowBg, color: c.yellow },
    RED:    { bg: c.redBg,    color: c.red    },
  } as const;
}

// ── Metrics table ─────────────────────────────────────────────────────────────

type BarKind = "max-bad" | "max-good" | "fixed-0-1";

interface MetricRow {
  label: string;
  getValue: (m: Mode) => number | null;     // null if not yet available
  format:   (v: number) => string;
  bar?:     BarKind;
  loadingHint?: (m: Mode) => string | null; // "…" while evaluating etc.
}

function MetricsTable({
  results, evals, colors,
}: {
  results: Record<Mode, QueryResponse | null>;
  evals:   Record<Mode, EvaluationResponse | null>;
  colors:  ThemeColors;
}) {
  const rows: MetricRow[] = [
    {
      label: "Latency",
      getValue: (m) => results[m]?.metrics.latency_ms ?? null,
      format:   (v) => `${(v / 1000).toFixed(1)}s`,
      bar: "max-bad",
    },
    {
      label: "LLM Calls",
      getValue: (m) => results[m]?.metrics.llm_calls ?? null,
      format:   (v) => String(v),
    },
    {
      label: "Prompt Tokens",
      getValue: (m) => results[m]?.metrics.prompt_tokens ?? null,
      format:   (v) => v.toLocaleString(),
    },
    {
      label: "Output Tokens",
      getValue: (m) => results[m]?.metrics.completion_tokens ?? null,
      format:   (v) => v.toLocaleString(),
    },
    {
      label: "Total Tokens",
      getValue: (m) => results[m]?.metrics.total_tokens ?? null,
      format:   (v) => v.toLocaleString(),
      bar: "max-bad",
    },
    {
      label: "Est. Cost (USD)",
      getValue: (m) => results[m]?.metrics.estimated_cost_usd ?? null,
      format:   (v) => `$${v.toFixed(4)}`,
      bar: "max-bad",
    },
    {
      label: "Sources",
      getValue: (m) => results[m]?.sources.length ?? null,
      format:   (v) => String(v),
    },
    {
      label: "Faithfulness",
      getValue: (m) => evals[m]?.ragas_scores?.faithfulness ?? null,
      format:   (v) => v.toFixed(3),
      bar: "fixed-0-1",
      loadingHint: (m) => evals[m]?.status === "pending" ? "…" : null,
    },
    {
      label: "Answer Relevancy",
      getValue: (m) => evals[m]?.ragas_scores?.answer_relevancy ?? null,
      format:   (v) => v.toFixed(3),
      bar: "fixed-0-1",
      loadingHint: (m) => evals[m]?.status === "pending" ? "…" : null,
    },
  ];

  const anyResult = MODES.some((m) => results[m.id]);
  if (!anyResult) return null;

  return (
    <div style={{
      background: colors.surface, borderRadius: 12,
      border: `1px solid ${colors.border}`,
      boxShadow: colors.shadow, overflow: "hidden", flexShrink: 0,
    }}>
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
        <thead>
          <tr style={{ background: colors.surfaceMuted }}>
            <th style={{
              padding: "10px 16px", textAlign: "left", fontWeight: 700,
              color: colors.textMuted, fontSize: 11, letterSpacing: "0.05em",
              borderBottom: `1px solid ${colors.border}`, width: 160,
            }}>METRIC</th>
            {MODES.map((m) => {
              const c = modeColorFor(m.id, colors);
              return (
                <th key={m.id} style={{
                  padding: "10px 16px", textAlign: "center", fontWeight: 700,
                  color: c, fontSize: 12,
                  borderBottom: `1px solid ${colors.border}`,
                }}>
                  {m.label}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => {
            const vals = MODES.map((m) => row.getValue(m.id));
            const numericVals = vals.filter((v): v is number => v !== null);
            const max = numericVals.length ? Math.max(...numericVals) : 0;
            const min = numericVals.length ? Math.min(...numericVals) : 0;

            return (
              <tr key={row.label} style={{ background: i % 2 === 0 ? colors.surface : colors.surfaceMuted }}>
                <td style={{
                  padding: "10px 16px", color: colors.textSecondary,
                  fontWeight: 500, borderBottom: `1px solid ${colors.border}`, fontSize: 12,
                }}>
                  {row.label}
                </td>
                {MODES.map((m, mi) => {
                  const v = vals[mi];
                  const hint = row.loadingHint?.(m.id);
                  let cellText: string;
                  if (v === null) cellText = hint ?? "—";
                  else cellText = row.format(v);

                  // bar
                  let barPct = 0;
                  let isBest = false;
                  if (v !== null && row.bar) {
                    if (row.bar === "fixed-0-1") barPct = Math.min(100, Math.max(0, v * 100));
                    else if (max > 0)            barPct = (v / max) * 100;
                    isBest = (row.bar === "max-bad" && v === min) || (row.bar === "max-good" && v === max) || (row.bar === "fixed-0-1" && v === max);
                  }
                  const barColor = row.bar === "fixed-0-1"
                    ? (v !== null && v >= 0.8 ? colors.green : v !== null && v >= 0.5 ? colors.yellow : colors.red)
                    : (isBest ? colors.green : colors.borderStrong);

                  return (
                    <td key={m.id} style={{
                      padding: "10px 16px", textAlign: "center",
                      color: v !== null ? colors.textPrimary : colors.textFaint,
                      borderBottom: `1px solid ${colors.border}`, fontVariantNumeric: "tabular-nums",
                      verticalAlign: "middle",
                    }}>
                      <div style={{
                        fontWeight: isBest && row.bar ? 700 : 500,
                        color: isBest && row.bar ? (row.bar === "fixed-0-1" ? barColor : colors.green) : undefined,
                      }}>
                        {cellText}
                      </div>
                      {row.bar && v !== null && (
                        <div style={{
                          height: 4, background: colors.border, borderRadius: 999, overflow: "hidden",
                          marginTop: 4, width: 100, marginLeft: "auto", marginRight: "auto",
                        }}>
                          <div style={{
                            height: "100%", width: `${barPct}%`,
                            background: barColor, borderRadius: 999,
                            transition: "width 0.4s ease",
                          }} />
                        </div>
                      )}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

// ── Per-mode column ───────────────────────────────────────────────────────────

function ScoreBar({ label, value, colors }: { label: string; value: number; colors: ThemeColors }) {
  const pct = Math.round(value * 100);
  const color = pct >= 80 ? colors.green : pct >= 50 ? colors.yellow : colors.red;
  return (
    <div style={{ marginBottom: 6 }}>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 3 }}>
        <span style={{ color: colors.textMuted }}>{label}</span>
        <span style={{ fontWeight: 700, color }}>{value.toFixed(3)}</span>
      </div>
      <div style={{ height: 5, background: colors.border, borderRadius: 999 }}>
        <div style={{ height: "100%", width: `${pct}%`, background: color, borderRadius: 999 }} />
      </div>
    </div>
  );
}

function ModeResultCard({
  mode, result, evalResult, loading, error, colors,
}: {
  mode: { id: Mode; label: string };
  result: QueryResponse | null;
  evalResult: EvaluationResponse | null;
  loading: boolean;
  error: string | null;
  colors: ThemeColors;
}) {
  const [showSources, setShowSources] = useState(false);
  const [showCitations, setShowCitations] = useState(false);
  const c = modeColorFor(mode.id, colors);
  const GRADE = gradeStyles(colors);

  const grades      = evalResult?.citation_grades ?? [];
  const ragas       = evalResult?.ragas_scores;
  const green       = grades.filter((g) => g.grade === "GREEN").length;
  const yellow      = grades.filter((g) => g.grade === "YELLOW").length;
  const red         = grades.filter((g) => g.grade === "RED").length;
  const evalPending = result && (!evalResult || evalResult.status === "pending");

  function handleSourceClick(_num: number) {
    setShowSources(true);
  }

  return (
    <div style={{
      flex: 1, background: colors.surface, borderRadius: 12,
      border: `1px solid ${colors.border}`,
      borderTop: `3px solid ${c}`,
      boxShadow: colors.shadow,
      overflow: "hidden",
      display: "flex", flexDirection: "column", minWidth: 0,
    }}>
      {/* Header */}
      <div style={{
        padding: "12px 16px",
        borderBottom: `1px solid ${colors.border}`,
        display: "flex", alignItems: "center", justifyContent: "space-between",
      }}>
        <span style={{
          fontSize: 13, fontWeight: 700, color: c,
          background: c + "1f", border: `1px solid ${c}44`,
          padding: "3px 10px", borderRadius: 999,
        }}>
          {mode.label}
        </span>
        {result && (
          <span style={{ fontSize: 11, fontWeight: 600, color: colors.textFaint }}>
            {(result.latency_ms / 1000).toFixed(1)}s
          </span>
        )}
      </div>

      <div style={{ padding: 16, flex: 1, overflowY: "auto" }}>
        {loading && (
          <div style={{ color: colors.textMuted, fontStyle: "italic", fontSize: 13 }}>Retrieving...</div>
        )}

        {error && (
          <div style={{ color: colors.red, fontSize: 13 }}>{error}</div>
        )}

        {result && (
          <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            {/* Answer (markdown) */}
            <AnswerText
              text={result.answer}
              modeColor={c}
              colors={colors}
              onSourceClick={handleSourceClick}
            />

            {/* RAGAS */}
            <div style={{
              background: colors.surfaceMuted, borderRadius: 8, padding: "10px 12px",
              border: `1px solid ${colors.border}`,
            }}>
              <div style={{
                fontSize: 10, fontWeight: 700, color: colors.textMuted,
                textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 8,
              }}>
                RAGAS Scores
              </div>
              {evalPending && (
                <div style={{ fontSize: 12, color: colors.textFaint, fontStyle: "italic" }}>Evaluating...</div>
              )}
              {ragas && (
                <>
                  <ScoreBar label="Faithfulness" value={ragas.faithfulness}     colors={colors} />
                  <ScoreBar label="Relevancy"    value={ragas.answer_relevancy} colors={colors} />
                </>
              )}
            </div>

            {/* Citation grades summary + expand */}
            {(grades.length > 0 || evalPending) && (
              <div>
                {evalPending ? (
                  <div style={{ fontSize: 12, color: colors.textFaint, fontStyle: "italic" }}>Loading citation grades...</div>
                ) : (
                  <button
                    onClick={() => setShowCitations(!showCitations)}
                    style={{ background: "none", border: "none", cursor: "pointer", padding: 0, display: "flex", gap: 5, flexWrap: "wrap", alignItems: "center" }}
                  >
                    {green  > 0 && <span style={{ fontSize: 11, fontWeight: 700, padding: "2px 7px", borderRadius: 999, background: GRADE.GREEN.bg,  color: GRADE.GREEN.color,  border: `1px solid ${GRADE.GREEN.color}44`  }}>{green}G</span>}
                    {yellow > 0 && <span style={{ fontSize: 11, fontWeight: 700, padding: "2px 7px", borderRadius: 999, background: GRADE.YELLOW.bg, color: GRADE.YELLOW.color, border: `1px solid ${GRADE.YELLOW.color}44` }}>{yellow}Y</span>}
                    {red    > 0 && <span style={{ fontSize: 11, fontWeight: 700, padding: "2px 7px", borderRadius: 999, background: GRADE.RED.bg,    color: GRADE.RED.color,    border: `1px solid ${GRADE.RED.color}44`    }}>{red}R</span>}
                    <span style={{ fontSize: 11, color: colors.textMuted }}>{showCitations ? "▲" : "▼"}</span>
                  </button>
                )}

                {showCitations && (
                  <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 6 }}>
                    {grades.map((g, i) => {
                      const s = GRADE[g.grade];
                      return (
                        <div key={i} style={{ padding: "8px 10px", borderRadius: 6, background: s.bg, border: `1px solid ${s.color}44` }}>
                          <span style={{ fontSize: 10, fontWeight: 700, color: s.color }}>{g.grade} [Src {g.source_num}]</span>
                          <div style={{ fontSize: 12, color: colors.textPrimary, marginTop: 2 }}>"{g.claim.slice(0, 80)}{g.claim.length > 80 ? "..." : ""}"</div>
                          <div style={{ fontSize: 11, color: s.color, fontStyle: "italic", marginTop: 2 }}>{g.reason}</div>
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
                background: "none", border: `1px solid ${colors.border}`, cursor: "pointer",
                padding: "5px 10px", borderRadius: 6, fontSize: 11,
                color: colors.textMuted, width: "fit-content",
              }}
            >
              {showSources ? "▲" : "▼"} {result.sources.length} Sources
            </button>

            {showSources && (
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                {result.sources.map((src) => (
                  <div key={src.source_num} style={{ padding: "8px 10px", borderRadius: 6, background: colors.surfaceMuted, border: `1px solid ${colors.border}` }}>
                    <div style={{ display: "flex", gap: 6, alignItems: "center", marginBottom: 4, flexWrap: "wrap" }}>
                      <span style={{ fontSize: 10, fontWeight: 700, background: c + "1f", color: c, padding: "1px 6px", borderRadius: 3, border: `1px solid ${c}44` }}>
                        Src {src.source_num}
                      </span>
                      <span style={{ fontSize: 11, color: colors.textMuted }}>Pg {src.page_number}</span>
                      {src.section && <span style={{ fontSize: 11, color: colors.textMuted }}>| {src.section.slice(0, 30)}</span>}
                    </div>
                    <div style={{ fontSize: 11, color: colors.textSecondary, lineHeight: 1.5 }}>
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

// ── Top-level ─────────────────────────────────────────────────────────────────

export default function CompareView({ prefillQuestion, corpus = "corpus1" }: { prefillQuestion?: string; corpus?: string } = {}) {
  const { colors } = useTheme();
  const [question, setQuestion] = useState(prefillQuestion || "");
  const [results,  setResults]  = useState<Record<Mode, QueryResponse | null>>({ normal: null, graph: null, pageindex: null });
  const [evals,    setEvals]    = useState<Record<Mode, EvaluationResponse | null>>({ normal: null, graph: null, pageindex: null });
  const [loading,  setLoading]  = useState<Record<Mode, boolean>>({ normal: false, graph: false, pageindex: false });
  const [errors,   setErrors]   = useState<Record<Mode, string | null>>({ normal: null, graph: null, pageindex: null });
  const [hasRun,   setHasRun]   = useState(false);

  // Pre-fill from "Compare with all modes →" on a chat bubble.
  // Needed because the tab now stays mounted (App.tsx) — without this,
  // useState's initial value only applies on first mount.
  useEffect(() => {
    if (prefillQuestion) setQuestion(prefillQuestion);
  }, [prefillQuestion]);

  const anyLoading = Object.values(loading).some(Boolean);

  function handleClear() {
    setQuestion("");
    setResults({ normal: null, graph: null, pageindex: null });
    setEvals({ normal: null, graph: null, pageindex: null });
    setErrors({ normal: null, graph: null, pageindex: null });
    setLoading({ normal: false, graph: false, pageindex: false });
    setHasRun(false);
  }

  function handleCompare() {
    if (!question.trim()) return;
    setHasRun(true);
    setResults({ normal: null, graph: null, pageindex: null });
    setEvals({ normal: null, graph: null, pageindex: null });
    setErrors({ normal: null, graph: null, pageindex: null });
    setLoading({ normal: true, graph: true, pageindex: true });

    MODES.forEach(async (mode) => {
      try {
        const data = await queryRAG(question.trim(), mode.id, 5, corpus);
        setResults((prev) => ({ ...prev, [mode.id]: data }));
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
    <div style={{
      height: "100%", display: "flex", flexDirection: "column", gap: 14,
      overflowY: "auto", overflowX: "hidden",
      paddingRight: 4, // space for scrollbar
    }}>
      {/* Input */}
      <div style={{
        background: colors.surface, borderRadius: 12, padding: 14,
        boxShadow: colors.shadow, border: `1px solid ${colors.border}`,
      }}>
        <div style={{ fontSize: 13, fontWeight: 600, color: colors.textSecondary, marginBottom: 10 }}>
          Ask once — compare all 3 modes side by side
        </div>
        <div style={{ display: "flex", gap: 10 }}>
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleCompare()}
            placeholder="Enter your question..."
            style={{
              flex: 1, padding: "10px 14px", borderRadius: 8,
              border: `1px solid ${colors.border}`, fontSize: 14, outline: "none",
              fontFamily: "inherit",
              color: colors.textPrimary, background: colors.surfaceMuted,
            }}
          />
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            <button
              onClick={handleClear}
              disabled={anyLoading || (!hasRun && !question.trim())}
              title="Clear question, results, and evaluations"
              style={{
                padding: "5px 14px", borderRadius: 8,
                background: "transparent",
                border: `1px solid ${colors.border}`,
                color: anyLoading || (!hasRun && !question.trim()) ? colors.textFaint : colors.textMuted,
                fontWeight: 500, fontSize: 12,
                cursor: anyLoading || (!hasRun && !question.trim()) ? "not-allowed" : "pointer",
                transition: "color 0.15s, border-color 0.15s",
              }}
            >
              Clear
            </button>
            <button
              onClick={handleCompare}
              disabled={!question.trim() || anyLoading}
              style={{
                padding: "10px 22px", borderRadius: 8,
                background: anyLoading ? colors.surfaceMuted : colors.modeNormal,
                color: anyLoading ? colors.textMuted : "#ffffff",
                border: "none", fontWeight: 700, fontSize: 14,
                cursor: !question.trim() || anyLoading ? "not-allowed" : "pointer",
              }}
            >
              {anyLoading ? "Running..." : "Compare"}
            </button>
          </div>
        </div>
      </div>

      {/* Metrics radar (primary visual) */}
      {hasRun && <MetricsRadar results={results} evals={evals} />}

      {/* Metrics table (raw numbers below the radar) */}
      {hasRun && <MetricsTable results={results} evals={evals} colors={colors} />}

      {/* 3-column results — fixed min-height so they never get squeezed by
          the radar/table above; the whole page scrolls vertically if needed. */}
      {hasRun && (
        <div style={{ display: "flex", gap: 12, minHeight: 560, flexShrink: 0 }}>
          {MODES.map((mode) => (
            <ModeResultCard
              key={mode.id}
              mode={mode}
              result={results[mode.id]}
              evalResult={evals[mode.id]}
              loading={loading[mode.id]}
              error={errors[mode.id]}
              colors={colors}
            />
          ))}
        </div>
      )}

      {!hasRun && (
        <div style={{
          flex: 1, display: "flex", alignItems: "center", justifyContent: "center",
          color: colors.textFaint, fontSize: 14, flexDirection: "column", gap: 8,
        }}>
          <div style={{ fontSize: 32 }}>⚖</div>
          <div>Enter a question above to compare all 3 retrieval modes</div>
        </div>
      )}
    </div>
  );
}
