import { useState, useRef } from "react";
import type { ChatMessage, Mode } from "../types";
import { useTheme } from "../ThemeContext";
import type { ThemeColors } from "../theme";
import AnswerText from "./MarkdownAnswer";

const MODE_LABELS: Record<string, string> = {
  normal:    "Normal RAG",
  graph:     "Graph RAG",
  pageindex: "PageIndex",
};

const MODE_INITIAL: Record<string, string> = {
  normal:    "N",
  graph:     "G",
  pageindex: "P",
};

function modeColorFor(mode: string | undefined, c: ThemeColors): string {
  if (mode === "graph")     return c.modeGraph;
  if (mode === "pageindex") return c.modePageindex;
  return c.modeNormal; // default + "normal"
}

// ── Source card ───────────────────────────────────────────────────────────────

function SourceCard({
  src, modeColor, colors, highlight, cardRef,
}: {
  src: import("../types").SourceItem;
  modeColor: string;
  colors: ThemeColors;
  highlight: boolean;
  cardRef: (el: HTMLDivElement | null) => void;
}) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div
      ref={cardRef}
      style={{
        borderRadius: 8,
        border: `1px solid ${highlight ? modeColor + "aa" : colors.border}`,
        background: highlight ? modeColor + "14" : colors.surfaceMuted,
        overflow: "hidden",
        marginBottom: 6,
        transition: "border-color 0.3s, background 0.3s",
      }}
    >
      <div
        onClick={() => setExpanded((e) => !e)}
        style={{ padding: "8px 12px", cursor: "pointer", display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}
      >
        <span style={{
          fontSize: 11, fontWeight: 700, background: modeColor + "1f",
          color: modeColor, padding: "2px 7px", borderRadius: 4,
          border: `1px solid ${modeColor}44`, flexShrink: 0,
        }}>
          Source {src.source_num}
        </span>
        <span style={{ fontSize: 12, fontWeight: 600, color: colors.textSecondary }}>{src.doc_name}</span>
        <span style={{ fontSize: 12, color: colors.textMuted }}>Page {src.page_number}</span>
        {src.section && <span style={{ fontSize: 12, color: colors.textMuted }}>· {src.section}</span>}
        <span style={{ marginLeft: "auto", fontSize: 11, color: colors.textFaint }}>{expanded ? "▲" : "▼"}</span>
      </div>
      <div style={{
        padding: "0 12px",
        maxHeight: expanded ? 400 : 40,
        overflow: "hidden",
        transition: "max-height 0.25s ease",
      }}>
        <div style={{
          fontSize: 12, color: expanded ? colors.textSecondary : colors.textFaint,
          lineHeight: "1.6", paddingBottom: 10,
        }}>
          {expanded ? src.text : src.text.slice(0, 120) + (src.text.length > 120 ? "…" : "")}
        </div>
      </div>
    </div>
  );
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function TypingDots({ color }: { color: string }) {
  return (
    <div style={{ display: "flex", gap: 5, alignItems: "center", padding: "4px 0" }}>
      {[0, 1, 2].map((i) => (
        <div key={i} style={{
          width: 7, height: 7, borderRadius: "50%",
          background: color,
          animation: "bounce 1.2s infinite",
          animationDelay: `${i * 0.2}s`,
        }} />
      ))}
      <style>{`
        @keyframes bounce {
          0%, 80%, 100% { transform: scale(0.7); opacity: 0.5; }
          40% { transform: scale(1); opacity: 1; }
        }
      `}</style>
    </div>
  );
}

function formatTime(ts: number): string {
  return new Date(ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function StreamingCursor({ color }: { color: string }) {
  return (
    <span
      aria-hidden
      style={{
        display: "inline-block",
        width: 8, height: 14,
        background: color,
        marginLeft: 3,
        verticalAlign: "text-bottom",
        animation: "cursor-blink 1s steps(2, start) infinite",
        borderRadius: 1,
      }}
    >
      <style>{`@keyframes cursor-blink { 50% { opacity: 0; } }`}</style>
    </span>
  );
}

function BotAvatar({ mode, colors }: { mode: Mode | undefined; colors: ThemeColors }) {
  // Welcome message has no mode — use a neutral dot.
  if (!mode) {
    return (
      <div style={{
        width: 28, height: 28, borderRadius: "50%", flexShrink: 0,
        background: colors.surfaceMuted, border: `1px solid ${colors.border}`,
        display: "flex", alignItems: "center", justifyContent: "center",
        fontSize: 12, fontWeight: 700, color: colors.textMuted,
        marginTop: 2,
      }}>
        ✦
      </div>
    );
  }
  const color = modeColorFor(mode, colors);
  return (
    <div style={{
      width: 28, height: 28, borderRadius: "50%", flexShrink: 0,
      background: color, border: `1px solid ${color}`,
      display: "flex", alignItems: "center", justifyContent: "center",
      fontSize: 12, fontWeight: 700, color: "#ffffff",
      marginTop: 2,
      boxShadow: `0 0 0 3px ${color}22`,
    }}>
      {MODE_INITIAL[mode] || "?"}
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

export default function ChatMessageBubble({
  message,
  onCompareAll,
}: {
  message: ChatMessage;
  onCompareAll?: () => void;
}) {
  const { colors } = useTheme();
  const isUser    = message.role === "user";
  const ts        = message.timestamp;
  const result    = message.result;
  // Effective mode for avatar + accent: result.mode if answered, else loading/error message.mode
  const effectiveMode: Mode | undefined =
    (result?.mode as Mode | undefined) ?? message.mode;
  const modeColor = modeColorFor(effectiveMode, colors);

  const [showSources, setShowSources] = useState(false);
  const [highlighted, setHighlighted] = useState<number | null>(null);
  const sourceRefs = useRef<Record<number, HTMLDivElement | null>>({});

  function handleSourceClick(num: number) {
    const alreadyOpen = showSources && highlighted === num;
    if (alreadyOpen) {
      setShowSources(false);
      setHighlighted(null);
      return;
    }
    setShowSources(true);
    setHighlighted(num);
    setTimeout(() => {
      const el = sourceRefs.current[num];
      if (el) el.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }, 50);
    setTimeout(() => setHighlighted(null), 2000);
  }

  // ── User bubble (right-aligned) ─────────────────────────────────────────
  if (isUser) {
    return (
      <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 16 }}>
        <div style={{
          maxWidth: "60%",
          padding: "10px 16px",
          borderRadius: "18px 18px 4px 18px",
          background: colors.modeNormal,
          color: "#ffffff",
          boxShadow: colors.shadow,
        }}>
          <div style={{ fontSize: 14, lineHeight: "1.6" }}>{message.text}</div>
          {ts && <div style={{ fontSize: 10, color: "rgba(255,255,255,0.7)", marginTop: 4, textAlign: "right" }}>{formatTime(ts)}</div>}
        </div>
      </div>
    );
  }

  // ── Bot row: avatar + bubble container ──────────────────────────────────
  return (
    <div style={{ display: "flex", justifyContent: "flex-start", marginBottom: 16, alignItems: "flex-start", gap: 10 }}>
      <BotAvatar mode={effectiveMode} colors={colors} />

      <div style={{ maxWidth: "82%", minWidth: 0, flex: "0 1 auto" }}>

        {/* Loading state */}
        {message.loading && (
          <div style={{
            background: colors.surface,
            borderRadius: "4px 16px 16px 16px",
            padding: "14px 16px",
            boxShadow: colors.shadow,
            border: `1px solid ${colors.border}`,
            borderLeft: `3px solid ${modeColor}`,
          }}>
            <TypingDots color={colors.textMuted} />
          </div>
        )}

        {/* Error state */}
        {message.error && (
          <div style={{
            background: colors.redBg,
            borderRadius: "4px 16px 16px 16px",
            padding: "14px 16px",
            color: colors.red,
            fontSize: 14,
            border: `1px solid ${colors.red}55`,
            borderLeft: `3px solid ${colors.red}`,
          }}>
            {message.error}
          </div>
        )}

        {/* Welcome / plain (no result, not loading, no error) */}
        {!message.loading && !message.error && !result && (
          <div style={{
            background: colors.surface,
            borderRadius: "4px 16px 16px 16px",
            padding: "14px 16px",
            boxShadow: colors.shadow,
            border: `1px solid ${colors.border}`,
          }}>
            <div style={{ fontSize: 14, lineHeight: "1.6", color: colors.textSecondary }}>{message.text}</div>
            {ts && <div style={{ fontSize: 10, color: colors.textFaint, marginTop: 6 }}>{formatTime(ts)}</div>}
          </div>
        )}

        {/* Answer state */}
        {result && (
          <div style={{
            background: colors.surface,
            borderRadius: "4px 16px 16px 16px",
            boxShadow: colors.shadow,
            border: `1px solid ${colors.border}`,
            borderLeft: `3px solid ${modeColor}`,
            overflow: "hidden",
          }}>
            <div style={{ padding: "14px 18px" }}>

              {/* Mode pill + latency + source count */}
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 14 }}>
                <span style={{
                  fontSize: 11, fontWeight: 700, padding: "3px 10px",
                  borderRadius: 999, background: modeColor + "1f",
                  color: modeColor, border: `1px solid ${modeColor}44`,
                }}>
                  {MODE_LABELS[result.mode] || result.mode}
                </span>
                <span style={{ fontSize: 11, color: colors.textFaint }}>
                  {(result.latency_ms / 1000).toFixed(1)}s
                </span>
                <span style={{ fontSize: 11, color: colors.borderStrong }}>·</span>
                <span style={{ fontSize: 11, color: colors.textFaint }}>
                  {result.sources.length} source{result.sources.length === 1 ? "" : "s"}
                </span>
              </div>

              {/* Answer body */}
              <div style={{ position: "relative" }}>
                <AnswerText
                  text={result.answer}
                  modeColor={modeColor}
                  colors={colors}
                  onSourceClick={handleSourceClick}
                />
                {message.streaming && <StreamingCursor color={modeColor} />}
              </div>

              {/* Sources toggle */}
              {result.sources.length > 0 && (
                <div style={{ marginTop: 14 }}>
                  <button
                    onClick={() => setShowSources((s) => !s)}
                    style={{
                      fontSize: 11, fontWeight: 600, color: colors.textMuted,
                      background: "none", border: "none", cursor: "pointer",
                      padding: 0, display: "flex", alignItems: "center", gap: 4,
                    }}
                  >
                    <span>{showSources ? "▲" : "▼"}</span>
                    <span>{result.sources.length} Source{result.sources.length !== 1 ? "s" : ""}</span>
                  </button>

                  {showSources && (
                    <div style={{ marginTop: 10 }}>
                      {result.sources.map((src) => (
                        <SourceCard
                          key={src.source_num}
                          src={src}
                          modeColor={modeColor}
                          colors={colors}
                          highlight={highlighted === src.source_num}
                          cardRef={(el) => { sourceRefs.current[src.source_num] = el; }}
                        />
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Divider + footer (only after streaming completes) */}
              {!message.streaming && (
                <>
                  <div style={{ height: 1, background: colors.border, margin: "14px 0", opacity: 0.6 }} />
                  <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                    {ts && <span style={{ fontSize: 10, color: colors.textFaint }}>{formatTime(ts)}</span>}
                    {onCompareAll && (
                      <button
                        onClick={onCompareAll}
                        style={{
                          marginLeft: "auto", padding: "5px 12px", borderRadius: 6,
                          background: modeColor + "14", border: `1px solid ${modeColor}44`,
                          fontSize: 11, fontWeight: 600, color: modeColor,
                          cursor: "pointer", transition: "background 0.15s",
                        }}
                        onMouseEnter={(e) => { e.currentTarget.style.background = modeColor + "26"; }}
                        onMouseLeave={(e) => { e.currentTarget.style.background = modeColor + "14"; }}
                      >
                        Compare with all modes →
                      </button>
                    )}
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
