import { useTheme } from "../ThemeContext";
import type { ChatMessage, Mode, Corpus, EvalEntry } from "../types";

const MODES: { id: Mode; label: string }[] = [
  { id: "normal",    label: "Normal RAG" },
  { id: "graph",     label: "Graph RAG"  },
  { id: "pageindex", label: "PageIndex"  },
];

const CORPORA: { id: Corpus; label: string; sub: string }[] = [
  { id: "corpus1", label: "U-M",    sub: "12 docs" },
  { id: "corpus2", label: "Nestlé", sub: "11 docs" },
];

const MODE_INITIAL: Record<Mode, string> = { normal: "N", graph: "G", pageindex: "P" };

interface SidebarProps {
  mode: Mode;
  setMode: (m: Mode) => void;
  corpus: Corpus;
  setCorpus: (c: Corpus) => void;
  messages: ChatMessage[];
  evalEntries: EvalEntry[];
  onJumpToMessage: (id: string) => void;
  onNewChat: () => void;
}

export default function Sidebar({ mode, setMode, corpus, setCorpus, messages, evalEntries, onJumpToMessage, onNewChat }: SidebarProps) {
  const { colors } = useTheme();

  const modeColor = (m: Mode): string =>
    m === "normal" ? colors.modeNormal
    : m === "graph" ? colors.modeGraph
    : colors.modePageindex;

  const sessionQs = messages.filter((m) => m.role === "user");

  // ── Live stats ───────────────────────────────────────────────────────────
  const botResults = messages
    .filter((m) => m.role === "bot" && m.result)
    .map((m) => m.result!);

  const countByMode: Record<Mode, number> = {
    normal:    botResults.filter((r) => r.mode === "normal").length,
    graph:     botResults.filter((r) => r.mode === "graph").length,
    pageindex: botResults.filter((r) => r.mode === "pageindex").length,
  };
  const totalQs = countByMode.normal + countByMode.graph + countByMode.pageindex;

  const avgLatencyMs = (m: Mode): number | null => {
    const arr = botResults.filter((r) => r.mode === m).map((r) => r.latency_ms);
    if (arr.length === 0) return null;
    return arr.reduce((a, b) => a + b, 0) / arr.length;
  };

  const totalTokens = botResults.reduce((acc, r) => acc + r.metrics.total_tokens, 0);
  const totalCost   = botResults.reduce((acc, r) => acc + r.metrics.estimated_cost_usd, 0);

  const doneEvals = evalEntries.filter((e) => e.evalResult?.status === "done");
  const pendingEvals = evalEntries.filter((e) => !e.evalResult || e.evalResult.status === "pending").length;
  const allGrades = doneEvals.flatMap((e) => e.evalResult!.citation_grades ?? []);
  const gCount = allGrades.filter((x) => x.grade === "GREEN").length;
  const yCount = allGrades.filter((x) => x.grade === "YELLOW").length;
  const rCount = allGrades.filter((x) => x.grade === "RED").length;
  const gradeTotal = gCount + yCount + rCount;
  const greenRate = gradeTotal > 0 ? gCount / gradeTotal : null;

  return (
    <aside style={{
      width: 260, flexShrink: 0, height: "100%",
      background: colors.surface, borderRadius: 12,
      border: `1px solid ${colors.border}`,
      display: "flex", flexDirection: "column",
      overflow: "hidden",
      transition: "background-color 0.2s ease, border-color 0.2s ease",
    }}>
      {/* CORPUS section — swap between the two document collections */}
      <div style={{ padding: "14px 14px 4px" }}>
        <SectionLabel color={colors.textFaint}>CORPUS</SectionLabel>
        <div style={{ display: "flex", gap: 6, marginTop: 8 }}>
          {CORPORA.map((c) => {
            const active = corpus === c.id;
            return (
              <button
                key={c.id}
                onClick={() => setCorpus(c.id)}
                title={`${c.label} — ${c.sub}`}
                style={{
                  flex: 1, padding: "7px 8px", borderRadius: 8,
                  border: `1px solid ${active ? colors.textPrimary : colors.border}`,
                  background: active ? colors.textPrimary : "transparent",
                  color: active ? colors.surface : colors.textSecondary,
                  fontSize: 12, fontWeight: 700, cursor: "pointer",
                  display: "flex", flexDirection: "column", alignItems: "center", gap: 1,
                  transition: "all 0.15s",
                }}
              >
                {c.label}
                <span style={{ fontSize: 9, fontWeight: 500, opacity: 0.75 }}>{c.sub}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* MODE section */}
      <div style={{ padding: "8px 14px 12px" }}>
        <SectionLabel color={colors.textFaint}>MODE</SectionLabel>
        <div style={{ display: "flex", flexDirection: "column", gap: 6, marginTop: 8 }}>
          {MODES.map((m) => {
            const color = modeColor(m.id);
            const active = mode === m.id;
            return (
              <button
                key={m.id}
                onClick={() => setMode(m.id)}
                style={{
                  padding: "8px 12px", borderRadius: 8,
                  border: `1px solid ${active ? color : colors.border}`,
                  background: active ? color : "transparent",
                  color: active ? "#ffffff" : colors.textSecondary,
                  fontSize: 13, fontWeight: 600, cursor: "pointer",
                  textAlign: "left", display: "flex", alignItems: "center", gap: 10,
                  transition: "all 0.15s",
                  boxShadow: active ? `0 0 0 3px ${color}33` : "none",
                }}
              >
                <span style={{
                  width: 8, height: 8, borderRadius: "50%",
                  background: active ? "#ffffff" : color, flexShrink: 0,
                }} />
                {m.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* STATS + SESSION scrollable middle */}
      <div style={{ flex: 1, overflowY: "auto", padding: "0 14px" }}>
        {sessionQs.length > 0 && (
          <div style={{ paddingTop: 4 }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", paddingRight: 4 }}>
              <SectionLabel color={colors.textFaint}>SESSION</SectionLabel>
              <button
                onClick={onNewChat}
                title="Clear session history (also resets evaluations)"
                style={{
                  background: "transparent", border: "none", cursor: "pointer",
                  color: colors.textFaint, fontSize: 9, fontWeight: 700,
                  letterSpacing: "0.08em", padding: "0 4px",
                  transition: "color 0.15s",
                }}
                onMouseEnter={(e) => { e.currentTarget.style.color = colors.textMuted; }}
                onMouseLeave={(e) => { e.currentTarget.style.color = colors.textFaint; }}
              >
                CLEAR
              </button>
            </div>
            <ul style={{ listStyle: "none", margin: 0, padding: "6px 0 14px", display: "flex", flexDirection: "column", gap: 2 }}>
              {sessionQs.map((q, i) => (
                <li key={q.id}>
                  <button
                    onClick={() => onJumpToMessage(q.id)}
                    title={q.text}
                    style={{
                      width: "100%", textAlign: "left",
                      background: "transparent", border: "none", cursor: "pointer",
                      padding: "6px 8px", borderRadius: 6,
                      color: colors.textSecondary, fontSize: 12, fontWeight: 500,
                      overflow: "hidden", whiteSpace: "nowrap", textOverflow: "ellipsis",
                      display: "block",
                      transition: "background-color 0.1s",
                    }}
                    onMouseEnter={(e) => { e.currentTarget.style.background = colors.surfaceHover; }}
                    onMouseLeave={(e) => { e.currentTarget.style.background = "transparent"; }}
                  >
                    <span style={{ color: colors.textFaint, marginRight: 6, fontWeight: 700 }}>Q{i + 1}</span>
                    {q.text}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}

        {totalQs > 0 && (
          <div style={{ paddingTop: sessionQs.length === 0 ? 4 : 0, paddingBottom: 14 }}>
            <SectionLabel color={colors.textFaint}>STATS</SectionLabel>

            {/* Card wrapper */}
            <div style={{
              marginTop: 8,
              background: colors.surfaceMuted,
              border: `1px solid ${colors.border}`,
              borderRadius: 10,
              padding: "10px 10px 12px",
              display: "flex", flexDirection: "column", gap: 4,
            }}>

              {/* Questions row + per-mode chips */}
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", fontSize: 11 }}>
                <span style={{ color: colors.textMuted }}>Questions</span>
                <span style={{ color: colors.textPrimary, fontWeight: 700 }}>{totalQs}</span>
              </div>
              <div style={{ display: "flex", gap: 4, paddingBottom: 6, flexWrap: "wrap" }}>
                {MODES.map((m) => {
                  const n = countByMode[m.id];
                  if (n === 0) return null;
                  const c = modeColor(m.id);
                  return (
                    <span
                      key={m.id}
                      title={`${n} question${n === 1 ? "" : "s"} in ${m.label}`}
                      style={{
                        fontSize: 10, fontWeight: 700, padding: "1px 6px",
                        borderRadius: 4, background: c + "1f", color: c,
                        border: `1px solid ${c}44`, cursor: "help",
                      }}
                    >
                      {n} {MODE_INITIAL[m.id]}
                    </span>
                  );
                })}
              </div>

              {/* Avg latency per mode (only modes used) */}
              {MODES.some((m) => avgLatencyMs(m.id) !== null) && (
                <>
                  <CardLabel colors={colors}>Avg latency</CardLabel>
                  {MODES.map((m) => {
                    const lat = avgLatencyMs(m.id);
                    if (lat === null) return null;
                    const c = modeColor(m.id);
                    return (
                      <div
                        key={m.id}
                        title={m.label}
                        style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 11, cursor: "help" }}
                      >
                        <span style={{ width: 8, height: 8, borderRadius: "50%", background: c, flexShrink: 0 }} />
                        <span style={{ color: colors.textMuted, flex: 1 }}>{MODE_INITIAL[m.id]}</span>
                        <span style={{ color: colors.textSecondary, fontVariantNumeric: "tabular-nums" }}>{(lat / 1000).toFixed(1)}s</span>
                      </div>
                    );
                  })}
                </>
              )}

              {/* Tokens + Cost */}
              <CardLabel colors={colors}>Spend</CardLabel>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11 }}>
                <span style={{ color: colors.textMuted }}>Tokens</span>
                <span style={{ color: colors.textSecondary, fontVariantNumeric: "tabular-nums" }}>{totalTokens.toLocaleString()}</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11 }}>
                <span style={{ color: colors.textMuted }}>Cost</span>
                <span style={{ color: colors.textSecondary, fontVariantNumeric: "tabular-nums" }}>${totalCost.toFixed(4)}</span>
              </div>

              {/* Eval grades */}
              {(gradeTotal > 0 || pendingEvals > 0) && (
                <>
                  <CardLabel colors={colors}>Evals</CardLabel>
                  {gradeTotal > 0 && (
                    <>
                      <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                        {gCount > 0 && <GradeChip count={gCount} fg={colors.green}  bg={colors.greenBg}  label="G" title={`${gCount} GREEN — fully supported`} />}
                        {yCount > 0 && <GradeChip count={yCount} fg={colors.yellow} bg={colors.yellowBg} label="Y" title={`${yCount} YELLOW — partially supported`} />}
                        {rCount > 0 && <GradeChip count={rCount} fg={colors.red}    bg={colors.redBg}    label="R" title={`${rCount} RED — unsupported / hallucinated`} />}
                      </div>
                      {greenRate !== null && (
                        <div>
                          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 10, color: colors.textMuted, marginTop: 4, marginBottom: 3 }}>
                            <span>Green rate</span>
                            <span style={{ color: colors.green, fontWeight: 700, fontVariantNumeric: "tabular-nums" }}>{Math.round(greenRate * 100)}%</span>
                          </div>
                          <div style={{ height: 4, background: colors.border, borderRadius: 999, overflow: "hidden" }}>
                            <div style={{ width: `${greenRate * 100}%`, height: "100%", background: colors.green, borderRadius: 999, transition: "width 0.4s ease" }} />
                          </div>
                        </div>
                      )}
                    </>
                  )}
                  {pendingEvals > 0 && (
                    <div style={{ fontSize: 10, color: colors.textFaint }}>
                      {pendingEvals} pending…
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        )}
      </div>

      {/* + New chat */}
      <div style={{ padding: 14, borderTop: `1px solid ${colors.border}` }}>
        <button
          onClick={onNewChat}
          style={{
            width: "100%", padding: "8px 12px", borderRadius: 8,
            background: "transparent", border: `1px dashed ${colors.borderStrong}`,
            color: colors.textMuted, cursor: "pointer",
            fontSize: 13, fontWeight: 600,
            transition: "all 0.15s",
          }}
          onMouseEnter={(e) => {
            e.currentTarget.style.background = colors.surfaceHover;
            e.currentTarget.style.color = colors.textPrimary;
          }}
          onMouseLeave={(e) => {
            e.currentTarget.style.background = "transparent";
            e.currentTarget.style.color = colors.textMuted;
          }}
        >
          + New chat
        </button>
      </div>
    </aside>
  );
}

function SectionLabel({ children, color }: { children: React.ReactNode; color: string }) {
  return (
    <div style={{
      fontSize: 10, fontWeight: 700, letterSpacing: "0.08em",
      color, textTransform: "uppercase", padding: "0 4px",
    }}>
      {children}
    </div>
  );
}

function CardLabel({ children, colors }: { children: React.ReactNode; colors: { textFaint: string } }) {
  return (
    <div style={{
      fontSize: 9, fontWeight: 700, letterSpacing: "0.08em",
      color: colors.textFaint, textTransform: "uppercase",
      marginTop: 6, marginBottom: 2,
    }}>
      {children}
    </div>
  );
}

function GradeChip({ count, fg, bg, label, title }: { count: number; fg: string; bg: string; label: string; title?: string }) {
  return (
    <span title={title} style={{
      fontSize: 10, fontWeight: 700, padding: "1px 6px",
      borderRadius: 4, background: bg, color: fg,
      border: `1px solid ${fg}44`, cursor: title ? "help" : "default",
    }}>
      {count}{label}
    </span>
  );
}
