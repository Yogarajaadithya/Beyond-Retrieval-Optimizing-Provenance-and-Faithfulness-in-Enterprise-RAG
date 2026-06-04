import {
  Radar, RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis,
  BarChart, Bar, XAxis, YAxis,
  ResponsiveContainer, Tooltip, Legend,
} from "recharts";
import type { Mode, QueryResponse, EvaluationResponse } from "../types";
import { useTheme } from "../ThemeContext";
import type { ThemeColors } from "../theme";

const MODES: { id: Mode; label: string }[] = [
  { id: "normal",    label: "Normal RAG" },
  { id: "graph",     label: "Graph RAG"  },
  { id: "pageindex", label: "PageIndex"  },
];

function modeColor(m: Mode, c: ThemeColors): string {
  if (m === "graph")     return c.modeGraph;
  if (m === "pageindex") return c.modePageindex;
  return c.modeNormal;
}

interface RadarRow {
  metric: string;
  normal:    number | null;
  graph:     number | null;
  pageindex: number | null;
  // Raw display values for tooltip
  raw: Record<Mode, string>;
}

/**
 * Multi-axis radar visualization comparing the 3 modes across normalized metrics.
 *
 * Normalization rules:
 *   • "Lower is better" metrics (latency, tokens, cost) → score = min/this
 *     so fastest mode = 1.0, a 2× slower mode = 0.5.
 *   • "Higher is better" metrics (faithfulness, relevancy) → raw value (0-1).
 *
 * RAGAS axes (Faithfulness, Relevancy) are HIDDEN until all 3 modes have
 * completed evaluations, so the polygon never lies about missing data.
 */
export default function MetricsRadar({
  results, evals,
}: {
  results: Record<Mode, QueryResponse | null>;
  evals:   Record<Mode, EvaluationResponse | null>;
}) {
  const { colors } = useTheme();

  // Build base rows from /query results (Latency, Tokens, Cost)
  const minMaxByMode = <K extends keyof QueryResponse["metrics"]>(
    key: K,
    accessor: (r: QueryResponse) => number,
  ): { min: number; per: Record<Mode, number | null> } => {
    const per: Record<Mode, number | null> = { normal: null, graph: null, pageindex: null };
    for (const m of MODES) {
      const r = results[m.id];
      if (r) per[m.id] = accessor(r);
    }
    const vals = Object.values(per).filter((v): v is number => v !== null && v > 0);
    return { min: vals.length ? Math.min(...vals) : 0, per };
    void key; // keep generic shape for clarity
  };

  const lat   = minMaxByMode("latency_ms",     (r) => r.latency_ms);
  const tok   = minMaxByMode("total_tokens",   (r) => r.metrics.total_tokens);
  const cost  = minMaxByMode("estimated_cost_usd", (r) => r.metrics.estimated_cost_usd);

  // Score helper for "lower is better": min/this; null if no data
  const invertScore = (val: number | null, min: number): number | null => {
    if (val === null || val <= 0 || min <= 0) return null;
    return min / val;
  };

  const rows: RadarRow[] = [];

  // Speed (1 / latency)
  rows.push({
    metric: "Speed",
    normal:    invertScore(lat.per.normal,    lat.min),
    graph:     invertScore(lat.per.graph,     lat.min),
    pageindex: invertScore(lat.per.pageindex, lat.min),
    raw: {
      normal:    lat.per.normal    !== null ? `${(lat.per.normal    / 1000).toFixed(1)}s` : "—",
      graph:     lat.per.graph     !== null ? `${(lat.per.graph     / 1000).toFixed(1)}s` : "—",
      pageindex: lat.per.pageindex !== null ? `${(lat.per.pageindex / 1000).toFixed(1)}s` : "—",
    },
  });

  // Token efficiency
  rows.push({
    metric: "Token eff.",
    normal:    invertScore(tok.per.normal,    tok.min),
    graph:     invertScore(tok.per.graph,     tok.min),
    pageindex: invertScore(tok.per.pageindex, tok.min),
    raw: {
      normal:    tok.per.normal    !== null ? tok.per.normal.toLocaleString()    : "—",
      graph:     tok.per.graph     !== null ? tok.per.graph.toLocaleString()     : "—",
      pageindex: tok.per.pageindex !== null ? tok.per.pageindex.toLocaleString() : "—",
    },
  });

  // Cost efficiency
  rows.push({
    metric: "Cost eff.",
    normal:    invertScore(cost.per.normal,    cost.min),
    graph:     invertScore(cost.per.graph,     cost.min),
    pageindex: invertScore(cost.per.pageindex, cost.min),
    raw: {
      normal:    cost.per.normal    !== null ? `$${cost.per.normal.toFixed(4)}`    : "—",
      graph:     cost.per.graph     !== null ? `$${cost.per.graph.toFixed(4)}`     : "—",
      pageindex: cost.per.pageindex !== null ? `$${cost.per.pageindex.toFixed(4)}` : "—",
    },
  });

  // Conditional RAGAS axes — only when ALL 3 modes have completed evals
  const allEvalsDone = MODES.every((m) => evals[m.id]?.status === "done" && evals[m.id]?.ragas_scores);
  if (allEvalsDone) {
    rows.push({
      metric: "Faithful.",
      normal:    evals.normal!.ragas_scores!.faithfulness,
      graph:     evals.graph!.ragas_scores!.faithfulness,
      pageindex: evals.pageindex!.ragas_scores!.faithfulness,
      raw: {
        normal:    evals.normal!.ragas_scores!.faithfulness.toFixed(3),
        graph:     evals.graph!.ragas_scores!.faithfulness.toFixed(3),
        pageindex: evals.pageindex!.ragas_scores!.faithfulness.toFixed(3),
      },
    });
    rows.push({
      metric: "Relevancy",
      normal:    evals.normal!.ragas_scores!.answer_relevancy,
      graph:     evals.graph!.ragas_scores!.answer_relevancy,
      pageindex: evals.pageindex!.ragas_scores!.answer_relevancy,
      raw: {
        normal:    evals.normal!.ragas_scores!.answer_relevancy.toFixed(3),
        graph:     evals.graph!.ragas_scores!.answer_relevancy.toFixed(3),
        pageindex: evals.pageindex!.ragas_scores!.answer_relevancy.toFixed(3),
      },
    });
  }

  // Don't render until at least one mode returned
  const anyData = MODES.some((m) => results[m.id]);
  if (!anyData) return null;

  // ── Compute "best overall" = mode with largest normalized polygon area
  // (proxied by sum of axis scores). Only counts axes where mode has a score.
  const modeScores: { mode: Mode; total: number; count: number }[] = MODES.map((m) => {
    let total = 0;
    let count = 0;
    for (const r of rows) {
      const v = r[m.id];
      if (typeof v === "number") { total += v; count += 1; }
    }
    return { mode: m.id, total, count };
  });
  // Tie-break: more axes → "complete" winner first
  const bestOverall = [...modeScores]
    .filter((s) => s.count > 0)
    .sort((a, b) => (b.total - a.total) || (b.count - a.count))[0];
  const bestLabel = bestOverall ? MODES.find((m) => m.id === bestOverall.mode)!.label : null;
  const bestColor = bestOverall ? modeColor(bestOverall.mode, colors) : null;

  return (
    <div style={{
      background: colors.surface, borderRadius: 12,
      border: `1px solid ${colors.border}`,
      boxShadow: colors.shadow, padding: "14px 16px 10px",
      flexShrink: 0,
    }}>
      <div style={{
        display: "flex", alignItems: "baseline", justifyContent: "space-between",
        marginBottom: 8, gap: 12, flexWrap: "wrap",
      }}>
        <div style={{ display: "flex", alignItems: "baseline", gap: 14 }}>
          <div style={{
            fontSize: 11, fontWeight: 700, color: colors.textFaint,
            letterSpacing: "0.08em", textTransform: "uppercase",
          }}>
            Metrics
          </div>
          {bestLabel && bestColor && (
            <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 11 }}>
              <span style={{ color: colors.textMuted }}>Best overall:</span>
              <span style={{
                color: bestColor, fontWeight: 700,
                background: bestColor + "1f",
                border: `1px solid ${bestColor}44`,
                padding: "2px 8px", borderRadius: 999,
              }}>
                {bestLabel}
              </span>
              <span style={{ color: colors.textFaint, fontSize: 10 }}>
                ({bestOverall!.total.toFixed(2)} / {bestOverall!.count})
              </span>
            </div>
          )}
        </div>
        <div style={{ fontSize: 10, color: colors.textFaint }}>
          radar normalized · larger area wins
          {!allEvalsDone && <> · <span style={{ color: colors.textMuted }}>RAGAS axes & grades appear when all 3 evals complete</span></>}
        </div>
      </div>

      {/* 3-panel layout: tokens bar | radar | citation grades bar
          Ratio 2:5:2 → radar gets ~56% of the row; bars get ~22% each. */}
      <div style={{ display: "flex", gap: 12, alignItems: "stretch" }}>

        {/* LEFT — token composition */}
        <div style={{ flex: 2, minWidth: 0 }}>
          <SubChartTitle colors={colors}>Token composition</SubChartTitle>
          <TokenCompositionChart results={results} colors={colors} />
        </div>

        {/* CENTER — radar (made larger via outerRadius + tighter margins) */}
        <div style={{ flex: 5, minWidth: 0 }}>
          <SubChartTitle colors={colors}>Multi-metric radar</SubChartTitle>
          <div style={{ width: "100%", height: 380 }}>
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart
                data={rows}
                margin={{ top: 20, right: 30, bottom: 4, left: 30 }}
                outerRadius="88%"
              >
                <PolarGrid
                  gridType="circle"
                  stroke={colors.border}
                  strokeOpacity={0.6}
                />
                <PolarAngleAxis
                  dataKey="metric"
                  tick={{ fill: colors.textSecondary, fontSize: 12, fontWeight: 600 }}
                />
                <PolarRadiusAxis
                  domain={[0, 1]}
                  tick={false}
                  axisLine={false}
                  stroke={colors.border}
                />
                {MODES.map((m) => {
                  const c = modeColor(m.id, colors);
                  return (
                    <Radar
                      key={m.id}
                      name={m.label}
                      dataKey={m.id}
                      stroke={c}
                      strokeWidth={2}
                      fill={c}
                      fillOpacity={0.22}
                      isAnimationActive
                      dot={{ r: 3.5, fill: c, stroke: c, strokeWidth: 0 }}
                    />
                  );
                })}
                <Tooltip content={<RawValueTooltip colors={colors} />} />
                <Legend
                  iconSize={10}
                  wrapperStyle={{ fontSize: 11, color: colors.textSecondary, paddingTop: 4 }}
                />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* RIGHT — citation grades (when available) */}
        <div style={{ flex: 2, minWidth: 0 }}>
          <SubChartTitle colors={colors}>Citation grades</SubChartTitle>
          <CitationGradesChart evals={evals} allDone={allEvalsDone} colors={colors} />
        </div>
      </div>
    </div>
  );
}

// ── Sub-chart: Token composition (stacked horizontal bars) ────────────────────

function TokenCompositionChart({
  results, colors,
}: {
  results: Record<Mode, QueryResponse | null>;
  colors: ThemeColors;
}) {
  const data = MODES
    .filter((m) => results[m.id])
    .map((m) => {
      const r = results[m.id]!;
      return {
        mode:   shortModeLabel(m.id),
        prompt: r.metrics.prompt_tokens,
        output: r.metrics.completion_tokens,
      };
    });

  if (data.length === 0) return <EmptyChart colors={colors} hint="No results yet" />;

  // Prompt = muted; Output = green accent (visually = "value returned")
  const PROMPT_COLOR = colors.textMuted;
  const OUTPUT_COLOR = colors.modePageindex;

  return (
    <div style={{ width: "100%", height: 380 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          layout="vertical"
          margin={{ top: 16, right: 16, bottom: 24, left: 8 }}
        >
          <XAxis type="number" tick={{ fill: colors.textFaint, fontSize: 10 }} stroke={colors.border} tickFormatter={(v) => v >= 1000 ? `${(v/1000).toFixed(1)}k` : String(v)} />
          <YAxis type="category" dataKey="mode" tick={{ fill: colors.textSecondary, fontSize: 11, fontWeight: 600 }} stroke={colors.border} width={70} />
          <Tooltip
            cursor={{ fill: colors.surfaceHover }}
            contentStyle={{ background: colors.surface, border: `1px solid ${colors.border}`, borderRadius: 6, fontSize: 11 }}
            labelStyle={{ color: colors.textPrimary, fontWeight: 600 }}
            itemStyle={{ color: colors.textSecondary }}
            formatter={(v: any) => (v as number).toLocaleString()}
          />
          <Legend iconSize={8} wrapperStyle={{ fontSize: 10, color: colors.textSecondary, paddingTop: 4 }} />
          <Bar dataKey="prompt" stackId="t" fill={PROMPT_COLOR} name="Prompt" />
          <Bar dataKey="output" stackId="t" fill={OUTPUT_COLOR} name="Output" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

// ── Sub-chart: Citation grades (stacked horizontal G/Y/R bars) ────────────────

function CitationGradesChart({
  evals, allDone, colors,
}: {
  evals: Record<Mode, EvaluationResponse | null>;
  allDone: boolean;
  colors: ThemeColors;
}) {
  if (!allDone) {
    return <EmptyChart colors={colors} hint="Awaiting all 3 evals" />;
  }

  const data = MODES.map((m) => {
    const grades = evals[m.id]!.citation_grades ?? [];
    return {
      mode:   shortModeLabel(m.id),
      GREEN:  grades.filter((g) => g.grade === "GREEN").length,
      YELLOW: grades.filter((g) => g.grade === "YELLOW").length,
      RED:    grades.filter((g) => g.grade === "RED").length,
    };
  });

  return (
    <div style={{ width: "100%", height: 380 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          layout="vertical"
          margin={{ top: 16, right: 16, bottom: 24, left: 8 }}
        >
          <XAxis type="number" tick={{ fill: colors.textFaint, fontSize: 10 }} stroke={colors.border} allowDecimals={false} />
          <YAxis type="category" dataKey="mode" tick={{ fill: colors.textSecondary, fontSize: 11, fontWeight: 600 }} stroke={colors.border} width={70} />
          <Tooltip
            cursor={{ fill: colors.surfaceHover }}
            contentStyle={{ background: colors.surface, border: `1px solid ${colors.border}`, borderRadius: 6, fontSize: 11 }}
            labelStyle={{ color: colors.textPrimary, fontWeight: 600 }}
            itemStyle={{ color: colors.textSecondary }}
          />
          <Legend iconSize={8} wrapperStyle={{ fontSize: 10, color: colors.textSecondary, paddingTop: 4 }} />
          <Bar dataKey="GREEN"  stackId="g" fill={colors.green}  name="Green" />
          <Bar dataKey="YELLOW" stackId="g" fill={colors.yellow} name="Yellow" />
          <Bar dataKey="RED"    stackId="g" fill={colors.red}    name="Red" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

function SubChartTitle({ children, colors }: { children: React.ReactNode; colors: ThemeColors }) {
  return (
    <div style={{
      fontSize: 10, fontWeight: 700, letterSpacing: "0.06em",
      color: colors.textFaint, textTransform: "uppercase",
      textAlign: "center", paddingBottom: 4,
    }}>
      {children}
    </div>
  );
}

function EmptyChart({ colors, hint }: { colors: ThemeColors; hint: string }) {
  return (
    <div style={{
      width: "100%", height: 380,
      display: "flex", alignItems: "center", justifyContent: "center",
      color: colors.textFaint, fontSize: 11, fontStyle: "italic",
    }}>
      {hint}
    </div>
  );
}

function shortModeLabel(m: Mode): string {
  return m === "normal" ? "Normal" : m === "graph" ? "Graph" : "PageIndex";
}

// ── Custom tooltip — shows raw values, not the normalized 0-1 scores ──────────

function RawValueTooltip({ active, payload, colors }: any) {
  if (!active || !payload || payload.length === 0) return null;
  const row: RadarRow | undefined = payload[0]?.payload;
  if (!row) return null;

  return (
    <div style={{
      background: colors.surface,
      border: `1px solid ${colors.border}`,
      borderRadius: 8,
      padding: "8px 12px",
      boxShadow: colors.shadow,
      fontSize: 12,
      minWidth: 160,
    }}>
      <div style={{
        fontSize: 10, fontWeight: 700, color: colors.textFaint,
        textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 6,
      }}>
        {row.metric}
      </div>
      {MODES.map((m) => {
        const c = modeColor(m.id, colors);
        const score = row[m.id];
        return (
          <div key={m.id} style={{
            display: "flex", alignItems: "center", justifyContent: "space-between",
            gap: 12, padding: "2px 0",
          }}>
            <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <span style={{ width: 8, height: 8, borderRadius: "50%", background: c }} />
              <span style={{ color: colors.textSecondary }}>{m.label}</span>
            </span>
            <span style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
              <span style={{ color: colors.textPrimary, fontVariantNumeric: "tabular-nums", fontWeight: 600 }}>
                {row.raw[m.id]}
              </span>
              {score !== null && (
                <span style={{ color: colors.textFaint, fontSize: 10, fontVariantNumeric: "tabular-nums" }}>
                  ({(score * 100).toFixed(0)}%)
                </span>
              )}
            </span>
          </div>
        );
      })}
    </div>
  );
}
