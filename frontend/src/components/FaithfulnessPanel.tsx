import { useState, useMemo } from "react";
import type { EvalEntry, SourceItem } from "../types";
import { useTheme } from "../ThemeContext";
import type { ThemeColors } from "../theme";

const MODE_LABEL = { normal: "Normal RAG", graph: "Graph RAG", pageindex: "PageIndex" } as const;

function modeColor(mode: "normal" | "graph" | "pageindex", c: ThemeColors): string {
  if (mode === "graph")     return c.modeGraph;
  if (mode === "pageindex") return c.modePageindex;
  return c.modeNormal;
}

function gradeColor(g: "GREEN" | "YELLOW" | "RED", c: ThemeColors): { fg: string; bg: string } {
  if (g === "GREEN")  return { fg: c.green,  bg: c.greenBg  };
  if (g === "YELLOW") return { fg: c.yellow, bg: c.yellowBg };
  return { fg: c.red, bg: c.redBg };
}

interface PanelProps {
  entries: EvalEntry[];
  selectedQueryId: string | null;
  onSelectQuery: (queryId: string | null) => void;
  onClearAll: () => void;
}

export default function FaithfulnessPanel({ entries, selectedQueryId, onSelectQuery, onClearAll }: PanelProps) {
  const { colors } = useTheme();
  const [showHistory, setShowHistory] = useState(false);

  // The active entry: explicit selection wins; else newest.
  const activeEntry = useMemo(() => {
    if (selectedQueryId) {
      const hit = entries.find((e) => e.queryId === selectedQueryId);
      if (hit) return hit;
    }
    return entries[0] ?? null;
  }, [entries, selectedQueryId]);

  return (
    <aside style={{
      width: 380, flexShrink: 0, height: "100%",
      background: colors.surface, borderRadius: 12,
      border: `1px solid ${colors.border}`,
      display: "flex", flexDirection: "column",
      overflow: "hidden",
      transition: "background-color 0.2s ease, border-color 0.2s ease",
    }}>
      {/* Header */}
      <div style={{
        padding: "12px 14px",
        borderBottom: `1px solid ${colors.border}`,
        display: "flex", alignItems: "center", gap: 8,
      }}>
        <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: "0.06em", color: colors.textFaint, textTransform: "uppercase" }}>
          Faithfulness & Provenance
        </span>
        <div style={{ marginLeft: "auto", display: "flex", gap: 6 }}>
          {entries.length > 0 && (
            <button
              onClick={() => setShowHistory((s) => !s)}
              title="Toggle history view"
              style={btn(colors)}
            >
              {showHistory ? "Latest" : `History (${entries.length})`}
            </button>
          )}
          {entries.length > 0 && showHistory && (
            <button onClick={onClearAll} title="Clear all evaluations" style={btn(colors)}>Clear</button>
          )}
        </div>
      </div>

      {/* Body */}
      <div style={{ flex: 1, overflowY: "auto", padding: "12px 14px" }}>
        {entries.length === 0 && <EmptyState colors={colors} />}

        {entries.length > 0 && !showHistory && activeEntry && (
          <EvalEntryView entry={activeEntry} colors={colors} />
        )}

        {entries.length > 0 && showHistory && (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {entries.map((entry) => (
              <HistoryRow
                key={entry.queryId}
                entry={entry}
                colors={colors}
                isSelected={entry.queryId === activeEntry?.queryId}
                onClick={() => { onSelectQuery(entry.queryId); setShowHistory(false); }}
              />
            ))}
          </div>
        )}
      </div>
    </aside>
  );
}

// ── Empty state ───────────────────────────────────────────────────────────────

function EmptyState({ colors }: { colors: ThemeColors }) {
  return (
    <div style={{
      height: "100%", display: "flex", alignItems: "center", justifyContent: "center",
      textAlign: "center", padding: 20,
    }}>
      <div style={{ color: colors.textFaint, fontSize: 13, lineHeight: 1.6 }}>
        Ask a question — RAGAS and citation grades will appear here once the evaluation completes.
      </div>
    </div>
  );
}

// ── History row (compact summary) ─────────────────────────────────────────────

function HistoryRow({ entry, colors, isSelected, onClick }: { entry: EvalEntry; colors: ThemeColors; isSelected: boolean; onClick: () => void }) {
  const c = modeColor(entry.mode, colors);
  const grades = entry.evalResult?.citation_grades ?? [];
  const counts = {
    G: grades.filter((g) => g.grade === "GREEN").length,
    Y: grades.filter((g) => g.grade === "YELLOW").length,
    R: grades.filter((g) => g.grade === "RED").length,
  };
  const status = entry.evalResult?.status ?? "pending";

  return (
    <button
      onClick={onClick}
      style={{
        textAlign: "left", cursor: "pointer",
        background: isSelected ? colors.surfaceHover : "transparent",
        border: `1px solid ${isSelected ? c : colors.border}`,
        borderLeft: `3px solid ${c}`,
        borderRadius: 8, padding: "10px 12px",
        display: "flex", flexDirection: "column", gap: 6,
        transition: "all 0.15s",
      }}
    >
      <div style={{
        fontSize: 12, color: colors.textPrimary, fontWeight: 500,
        overflow: "hidden", display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical",
      }}>
        {entry.question}
      </div>
      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
        <span style={{ fontSize: 10, fontWeight: 700, color: c, padding: "1px 6px", borderRadius: 4, background: c + "1f", border: `1px solid ${c}44` }}>
          {MODE_LABEL[entry.mode]}
        </span>
        <span style={{ fontSize: 10, color: colors.textFaint }}>{(entry.latencyMs / 1000).toFixed(1)}s</span>
        {status === "done" && (
          <span style={{ fontSize: 10, color: colors.textMuted, marginLeft: "auto" }}>
            <span style={{ color: colors.green   }}>{counts.G}G </span>
            <span style={{ color: colors.yellow  }}>{counts.Y}Y </span>
            <span style={{ color: colors.red     }}>{counts.R}R</span>
          </span>
        )}
        {status === "pending" && <span style={{ fontSize: 10, color: colors.textFaint, marginLeft: "auto" }}>Evaluating…</span>}
        {status === "error"   && <span style={{ fontSize: 10, color: colors.red, marginLeft: "auto" }}>Error</span>}
      </div>
    </button>
  );
}

// ── Full eval view (single entry) ─────────────────────────────────────────────

function EvalEntryView({ entry, colors }: { entry: EvalEntry; colors: ThemeColors }) {
  const c = modeColor(entry.mode, colors);
  const evalResult = entry.evalResult;
  const isPending = !evalResult || evalResult.status === "pending";
  const isError   = evalResult?.status === "error";
  const isDone    = evalResult?.status === "done";
  const ragas     = evalResult?.ragas_scores;
  const grades    = evalResult?.citation_grades ?? [];

  const counts = {
    G: grades.filter((g) => g.grade === "GREEN").length,
    Y: grades.filter((g) => g.grade === "YELLOW").length,
    R: grades.filter((g) => g.grade === "RED").length,
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      {/* Question card */}
      <Card colors={colors} accent={c}>
        <SectionLabel colors={colors}>QUESTION</SectionLabel>
        <div style={{ fontSize: 13, color: colors.textPrimary, fontWeight: 500, lineHeight: 1.5, marginTop: 6 }}>
          {entry.question}
        </div>
        <div style={{ display: "flex", gap: 8, marginTop: 10 }}>
          <Pill label={MODE_LABEL[entry.mode]} color={c} />
          <Pill label={`${entry.latencyMs.toFixed(0)}ms`} color={colors.textMuted} />
        </div>
      </Card>

      {/* RAGAS */}
      {isPending && (
        <Card colors={colors}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, padding: "10px 0" }}>
            <Spinner colors={colors} />
            <span style={{ fontSize: 12, color: colors.textMuted }}>Evaluating with RAGAS + citation validator…</span>
          </div>
        </Card>
      )}
      {isError && (
        <Card colors={colors} style={{ background: colors.redBg, borderColor: colors.red + "55" }}>
          <div style={{ color: colors.red, fontSize: 13 }}>
            Evaluation failed: {evalResult?.error ?? "Unknown error"}
          </div>
        </Card>
      )}
      {isDone && ragas && (
        <Card colors={colors}>
          <SectionLabel colors={colors}>RAGAS SCORES</SectionLabel>
          <div style={{ marginTop: 10 }}>
            <ScoreBar label="Faithfulness"     value={ragas.faithfulness}     colors={colors} />
            <ScoreBar label="Answer Relevancy" value={ragas.answer_relevancy} colors={colors} />
          </div>
        </Card>
      )}

      {/* Citation grades */}
      {isDone && (
        <Card colors={colors}>
          <SectionLabel colors={colors}>CITATION GRADES</SectionLabel>
          <div style={{ display: "flex", gap: 8, margin: "10px 0 12px" }}>
            <GradeBadge grade="GREEN"  count={counts.G} colors={colors} />
            <GradeBadge grade="YELLOW" count={counts.Y} colors={colors} />
            <GradeBadge grade="RED"    count={counts.R} colors={colors} />
          </div>
          {grades.map((g, i) => {
            const gc = gradeColor(g.grade, colors);
            return (
              <div key={i} style={{
                borderRadius: 8, padding: "10px 12px", marginBottom: 8,
                background: gc.bg, border: `1px solid ${gc.fg}44`,
              }}>
                <div style={{ display: "flex", alignItems: "flex-start", gap: 8 }}>
                  <span style={{
                    fontSize: 10, fontWeight: 700, color: gc.fg,
                    background: gc.fg + "22", borderRadius: 4,
                    padding: "2px 6px", flexShrink: 0,
                  }}>
                    {g.grade}
                  </span>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: 12, color: colors.textPrimary, marginBottom: 4, lineHeight: 1.5 }}>
                      {g.claim} <span style={{ color: colors.textMuted, fontWeight: 600 }}>[Source {g.source_num}]</span>
                    </div>
                    <div style={{ fontSize: 11, color: colors.textMuted, lineHeight: 1.5 }}>{g.reason}</div>
                  </div>
                </div>
              </div>
            );
          })}
        </Card>
      )}

      {/* Sources & provenance with G/Y/R tint */}
      {(isPending || isDone) && entry.sources.length > 0 && (
        <Card colors={colors}>
          <SectionLabel colors={colors}>SOURCES & PROVENANCE</SectionLabel>
          <div style={{ marginTop: 10 }}>
            {entry.sources.map((src) => {
              const srcGrades = isDone
                ? grades.filter((g) => Number(g.source_num) === src.source_num).map((g) => g.grade)
                : [];
              const grade: "GREEN" | "YELLOW" | "RED" | undefined =
                srcGrades.includes("RED")    ? "RED"
                : srcGrades.includes("YELLOW") ? "YELLOW"
                : srcGrades.includes("GREEN")  ? "GREEN"
                : undefined;
              return <SourceCard key={src.source_num} src={src} grade={grade} colors={colors} />;
            })}
          </div>
        </Card>
      )}
    </div>
  );
}

// ── Sub-components ────────────────────────────────────────────────────────────

function Card({ children, colors, accent, style }: { children: React.ReactNode; colors: ThemeColors; accent?: string; style?: React.CSSProperties }) {
  return (
    <div style={{
      background: colors.surfaceMuted,
      borderRadius: 10, padding: "12px 14px",
      border: `1px solid ${colors.border}`,
      ...(accent ? { borderLeft: `3px solid ${accent}` } : null),
      ...style,
    }}>
      {children}
    </div>
  );
}

function SectionLabel({ children, colors }: { children: React.ReactNode; colors: ThemeColors }) {
  return (
    <div style={{
      fontSize: 10, fontWeight: 700, letterSpacing: "0.08em",
      color: colors.textFaint, textTransform: "uppercase",
    }}>
      {children}
    </div>
  );
}

function Pill({ label, color }: { label: string; color: string }) {
  return (
    <span style={{
      fontSize: 10, fontWeight: 700, padding: "2px 8px",
      borderRadius: 999, background: color + "1f",
      color, border: `1px solid ${color}44`,
    }}>
      {label}
    </span>
  );
}

function ScoreBar({ label, value, colors }: { label: string; value: number; colors: ThemeColors }) {
  const pct = Math.round(value * 100);
  const color = value >= 0.8 ? colors.green : value >= 0.5 ? colors.yellow : colors.red;
  return (
    <div style={{ marginBottom: 10 }}>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
        <span style={{ fontSize: 12, color: colors.textSecondary }}>{label}</span>
        <span style={{ fontSize: 12, fontWeight: 700, color }}>{value.toFixed(3)}</span>
      </div>
      <div style={{ height: 6, background: colors.border, borderRadius: 999, overflow: "hidden" }}>
        <div style={{ width: `${pct}%`, height: "100%", background: color, borderRadius: 999, transition: "width 0.6s ease" }} />
      </div>
    </div>
  );
}

function GradeBadge({ grade, count, colors }: { grade: "GREEN" | "YELLOW" | "RED"; count: number; colors: ThemeColors }) {
  const gc = gradeColor(grade, colors);
  return (
    <span style={{
      fontSize: 11, fontWeight: 700, padding: "3px 9px", borderRadius: 6,
      background: gc.bg, color: gc.fg, border: `1px solid ${gc.fg}44`,
    }}>
      {count} {grade}
    </span>
  );
}

function SourceCard({ src, grade, colors }: { src: SourceItem; grade?: "GREEN" | "YELLOW" | "RED"; colors: ThemeColors }) {
  const [expanded, setExpanded] = useState(false);
  const tint = grade ? gradeColor(grade, colors) : null;

  return (
    <div style={{
      borderRadius: 8,
      border: `1px solid ${tint?.fg ?? colors.border}${tint ? "55" : ""}`,
      background: tint?.bg ?? colors.surface,
      overflow: "hidden", marginBottom: 8,
    }}>
      <div
        onClick={() => setExpanded((e) => !e)}
        style={{ padding: "8px 12px", cursor: "pointer", display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}
      >
        <span style={{ fontSize: 11, fontWeight: 700, background: colors.surfaceMuted, color: colors.textSecondary, padding: "2px 7px", borderRadius: 4, border: `1px solid ${colors.border}` }}>
          Source {src.source_num}
        </span>
        <span style={{ fontSize: 11, fontWeight: 600, color: colors.textPrimary }}>{src.doc_name}</span>
        <span style={{ fontSize: 11, color: colors.textMuted }}>Page {src.page_number}</span>
        {src.section && <span style={{ fontSize: 11, color: colors.textMuted }}>· {src.section}</span>}
        {grade && tint && (
          <span style={{
            marginLeft: "auto", fontSize: 9, fontWeight: 700,
            padding: "2px 6px", borderRadius: 4,
            color: tint.fg, background: tint.fg + "22",
            border: `1px solid ${tint.fg}44`,
          }}>
            {grade}
          </span>
        )}
        <span style={{ fontSize: 10, color: colors.textFaint, marginLeft: grade ? 0 : "auto" }}>{expanded ? "▲" : "▼"}</span>
      </div>
      <div style={{ padding: "0 12px 10px", fontSize: 11, color: expanded ? colors.textSecondary : colors.textFaint, lineHeight: 1.6 }}>
        {expanded ? src.text : src.text.slice(0, 140) + (src.text.length > 140 ? "…" : "")}
      </div>
    </div>
  );
}

function Spinner({ colors }: { colors: ThemeColors }) {
  return (
    <div style={{
      width: 16, height: 16, borderRadius: "50%",
      border: `2px solid ${colors.border}`, borderTopColor: colors.modeNormal,
      animation: "spin 0.8s linear infinite",
    }} />
  );
}

function btn(colors: ThemeColors): React.CSSProperties {
  return {
    fontSize: 11, fontWeight: 600, color: colors.textMuted,
    background: "transparent", border: `1px solid ${colors.border}`,
    borderRadius: 6, padding: "4px 10px", cursor: "pointer",
    transition: "all 0.15s",
  };
}
