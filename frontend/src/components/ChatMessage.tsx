import { useState, useRef } from "react";
import type { ChatMessage } from "../types";

const MODE_LABELS: Record<string, string> = {
  normal:    "Normal RAG",
  graph:     "Graph RAG",
  pageindex: "PageIndex",
};

const MODE_COLORS: Record<string, string> = {
  normal:    "#2563eb",
  graph:     "#7c3aed",
  pageindex: "#059669",
};

// ── Inline markdown renderer ──────────────────────────────────────────────────

type InlineSegment =
  | { type: "text";   value: string }
  | { type: "bold";   value: string }
  | { type: "italic"; value: string }
  | { type: "source"; num: number; label: string };

function parseInline(text: string): InlineSegment[] {
  const segments: InlineSegment[] = [];
  const re = /(\*\*(.+?)\*\*|\*(.+?)\*|\[Source (\d+)\])/g;
  let last = 0;
  let match: RegExpExecArray | null;

  while ((match = re.exec(text)) !== null) {
    if (match.index > last)
      segments.push({ type: "text", value: text.slice(last, match.index) });

    if (match[0].startsWith("**"))
      segments.push({ type: "bold", value: match[2] });
    else if (match[0].startsWith("*"))
      segments.push({ type: "italic", value: match[3] });
    else
      segments.push({ type: "source", num: parseInt(match[4], 10), label: match[0] });

    last = match.index + match[0].length;
  }
  if (last < text.length)
    segments.push({ type: "text", value: text.slice(last) });

  return segments;
}

function InlineLine({
  text,
  modeColor,
  onSourceClick,
}: {
  text: string;
  modeColor: string;
  onSourceClick?: (num: number) => void;
}) {
  return (
    <>
      {parseInline(text).map((seg, i) => {
        if (seg.type === "bold")
          return <strong key={i} style={{ fontWeight: 700, color: "#111827" }}>{seg.value}</strong>;
        if (seg.type === "italic")
          return <em key={i} style={{ fontStyle: "italic" }}>{seg.value}</em>;
        if (seg.type === "source")
          return (
            <button
              key={i}
              onClick={() => onSourceClick?.(seg.num)}
              style={{
                fontWeight: 700, fontSize: "11px",
                color: modeColor, background: modeColor + "14",
                borderRadius: "4px", padding: "1px 6px",
                border: `1px solid ${modeColor}33`,
                whiteSpace: "nowrap", marginLeft: "2px",
                cursor: onSourceClick ? "pointer" : "default",
                display: "inline",
                transition: "background 0.15s",
              }}
              onMouseEnter={e => { if (onSourceClick) (e.target as HTMLElement).style.background = modeColor + "28"; }}
              onMouseLeave={e => { (e.target as HTMLElement).style.background = modeColor + "14"; }}
            >
              {seg.label}
            </button>
          );
        return <span key={i}>{seg.value}</span>;
      })}
    </>
  );
}

// ── Answer renderer ───────────────────────────────────────────────────────────

function renderLine(
  line: string,
  modeColor: string,
  onSourceClick?: (num: number) => void,
  idx?: number
) {
  // Bullet: "- text" or "• text"
  const bulletMatch = line.match(/^[-•]\s+(.*)/);
  if (bulletMatch) {
    return (
      <li key={idx} style={{ display: "flex", gap: "10px", alignItems: "flex-start" }}>
        <span style={{
          marginTop: "8px", flexShrink: 0,
          width: "5px", height: "5px", borderRadius: "50%",
          background: modeColor, opacity: 0.7, display: "inline-block",
        }} />
        <span style={{ fontSize: "14px", lineHeight: "1.85", color: "#111827" }}>
          <InlineLine text={bulletMatch[1]} modeColor={modeColor} onSourceClick={onSourceClick} />
        </span>
      </li>
    );
  }

  // Heading: "## text" or "# text"
  const headingMatch = line.match(/^(#{1,3})\s+(.*)/);
  if (headingMatch) {
    const level = headingMatch[1].length;
    const size = level === 1 ? "16px" : level === 2 ? "15px" : "14px";
    return (
      <div key={idx} style={{ fontSize: size, fontWeight: 700, color: "#111827", margin: "8px 0 4px" }}>
        <InlineLine text={headingMatch[2]} modeColor={modeColor} onSourceClick={onSourceClick} />
      </div>
    );
  }

  // Normal paragraph line
  return (
    <p key={idx} style={{ fontSize: "14px", lineHeight: "1.85", color: "#111827", margin: "0 0 6px" }}>
      <InlineLine text={line} modeColor={modeColor} onSourceClick={onSourceClick} />
    </p>
  );
}

function AnswerText({
  text,
  modeColor,
  onSourceClick,
}: {
  text: string;
  modeColor: string;
  onSourceClick?: (num: number) => void;
}) {
  const lines = text.split("\n").map(l => l.trim()).filter(Boolean);

  // Group consecutive bullet lines into a <ul>
  const blocks: React.ReactNode[] = [];
  let bulletBuffer: string[] = [];

  const flushBullets = (key: string) => {
    if (bulletBuffer.length === 0) return;
    blocks.push(
      <ul key={key} style={{ margin: "0 0 6px", padding: 0, listStyle: "none", display: "flex", flexDirection: "column", gap: "8px" }}>
        {bulletBuffer.map((b, i) => renderLine(b, modeColor, onSourceClick, i))}
      </ul>
    );
    bulletBuffer = [];
  };

  lines.forEach((line, idx) => {
    if (/^[-•]\s+/.test(line)) {
      bulletBuffer.push(line);
    } else {
      flushBullets(`bullets-${idx}`);
      blocks.push(renderLine(line, modeColor, onSourceClick, idx));
    }
  });
  flushBullets("bullets-end");

  return <div>{blocks}</div>;
}

// ── Source card ───────────────────────────────────────────────────────────────

function SourceCard({
  src,
  modeColor,
  highlight,
  cardRef,
}: {
  src: import("../types").SourceItem;
  modeColor: string;
  highlight: boolean;
  cardRef: (el: HTMLDivElement | null) => void;
}) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div
      ref={cardRef}
      style={{
        borderRadius: "8px",
        border: `1px solid ${highlight ? modeColor + "88" : "#e5e7eb"}`,
        background: highlight ? modeColor + "08" : "#f9fafb",
        overflow: "hidden",
        marginBottom: "6px",
        transition: "border-color 0.3s, background 0.3s",
      }}
    >
      <div
        onClick={() => setExpanded(e => !e)}
        style={{ padding: "8px 12px", cursor: "pointer", display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}
      >
        <span style={{
          fontSize: "11px", fontWeight: 700, background: modeColor + "18",
          color: modeColor, padding: "2px 7px", borderRadius: "4px",
          border: `1px solid ${modeColor}33`, flexShrink: 0,
        }}>
          Source {src.source_num}
        </span>
        <span style={{ fontSize: "12px", fontWeight: 600, color: "#374151" }}>{src.doc_name}</span>
        <span style={{ fontSize: "12px", color: "#6b7280" }}>Page {src.page_number}</span>
        {src.section && <span style={{ fontSize: "12px", color: "#6b7280" }}>· {src.section}</span>}
        <span style={{ marginLeft: "auto", fontSize: "11px", color: "#9ca3af" }}>{expanded ? "▲" : "▼"}</span>
      </div>
      <div style={{
        padding: "0 12px",
        maxHeight: expanded ? "400px" : "40px",
        overflow: "hidden",
        transition: "max-height 0.25s ease",
      }}>
        <div style={{
          fontSize: "12px", color: expanded ? "#374151" : "#9ca3af",
          lineHeight: "1.6", paddingBottom: "10px",
        }}>
          {expanded ? src.text : src.text.slice(0, 120) + (src.text.length > 120 ? "…" : "")}
        </div>
      </div>
    </div>
  );
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function TypingDots() {
  return (
    <div style={{ display: "flex", gap: "5px", alignItems: "center", padding: "4px 0" }}>
      {[0, 1, 2].map((i) => (
        <div key={i} style={{
          width: "7px", height: "7px", borderRadius: "50%",
          background: "#9ca3af",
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

// ── Main component ────────────────────────────────────────────────────────────

export default function ChatMessageBubble({
  message,
  onCompareAll,
}: {
  message: ChatMessage;
  onCompareAll?: () => void;
}) {
  const isUser    = message.role === "user";
  const ts        = message.timestamp;
  const result    = message.result;
  const modeColor = result ? (MODE_COLORS[result.mode] || "#2563eb") : "#2563eb";

  const [showSources, setShowSources]   = useState(false);
  const [highlighted, setHighlighted]   = useState<number | null>(null);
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

  return (
    <div style={{
      display: "flex",
      justifyContent: isUser ? "flex-end" : "flex-start",
      marginBottom: "16px",
    }}>
      <div style={{
        maxWidth: isUser ? "60%" : "82%",
        padding: isUser ? "10px 16px" : "0",
        borderRadius: isUser ? "18px 18px 4px 18px" : "0",
        background: isUser ? "#2563eb" : "transparent",
        color: isUser ? "#fff" : "#111827",
        boxShadow: isUser ? "0 1px 3px rgba(0,0,0,0.12)" : "none",
      }}>

        {/* ── User message ── */}
        {isUser && (
          <>
            <div style={{ fontSize: "14px", lineHeight: "1.6" }}>{message.text}</div>
            {ts && <div style={{ fontSize: "10px", color: "rgba(255,255,255,0.6)", marginTop: "4px", textAlign: "right" }}>{formatTime(ts)}</div>}
          </>
        )}

        {/* ── Bot: loading ── */}
        {!isUser && message.loading && (
          <div style={{ background: "#fff", borderRadius: "4px 16px 16px 16px", padding: "14px 16px", boxShadow: "0 1px 3px rgba(0,0,0,0.08)" }}>
            <TypingDots />
          </div>
        )}

        {/* ── Bot: error ── */}
        {!isUser && message.error && (
          <div style={{ background: "#fef2f2", borderRadius: "4px 16px 16px 16px", padding: "14px 16px", color: "#dc2626", fontSize: "14px", border: "1px solid #fecaca" }}>
            {message.error}
          </div>
        )}

        {/* ── Bot: welcome / plain ── */}
        {!isUser && !message.loading && !message.error && !result && (
          <div style={{ background: "#fff", borderRadius: "4px 16px 16px 16px", padding: "14px 16px", boxShadow: "0 1px 3px rgba(0,0,0,0.08)" }}>
            <div style={{ fontSize: "14px", lineHeight: "1.6", color: "#374151" }}>{message.text}</div>
            {ts && <div style={{ fontSize: "10px", color: "#9ca3af", marginTop: "6px" }}>{formatTime(ts)}</div>}
          </div>
        )}

        {/* ── Bot: answer ── */}
        {!isUser && result && (
          <div style={{
            background: "#fff",
            borderRadius: "4px 16px 16px 16px",
            boxShadow: "0 1px 3px rgba(0,0,0,0.08)",
            overflow: "hidden",
          }}>
            {/* Coloured top bar */}
            <div style={{ height: "3px", background: `linear-gradient(90deg, ${modeColor}, ${modeColor}88)` }} />

            <div style={{ padding: "14px 18px" }}>
              {/* Mode + latency header */}
              <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "14px" }}>
                <span style={{
                  fontSize: "11px", fontWeight: 700, padding: "3px 10px",
                  borderRadius: "999px", background: modeColor + "18",
                  color: modeColor, border: `1px solid ${modeColor}33`,
                }}>
                  {MODE_LABELS[result.mode] || result.mode}
                </span>
                <span style={{ fontSize: "11px", color: "#9ca3af" }}>
                  {(result.latency_ms / 1000).toFixed(1)}s
                </span>
                <span style={{ fontSize: "11px", color: "#d1d5db", marginLeft: "2px" }}>·</span>
                <span style={{ fontSize: "11px", color: "#9ca3af" }}>
                  {result.sources.length} sources
                </span>
              </div>

              {/* Answer body */}
              <AnswerText
                text={result.answer}
                modeColor={modeColor}
                onSourceClick={handleSourceClick}
              />

              {/* Sources toggle */}
              {result.sources.length > 0 && (
                <div style={{ marginTop: "14px" }}>
                  <button
                    onClick={() => setShowSources(s => !s)}
                    style={{
                      fontSize: "11px", fontWeight: 600, color: "#6b7280",
                      background: "none", border: "none", cursor: "pointer",
                      padding: "0", display: "flex", alignItems: "center", gap: "4px",
                    }}
                  >
                    <span>{showSources ? "▲" : "▼"}</span>
                    <span>{result.sources.length} Source{result.sources.length !== 1 ? "s" : ""}</span>
                  </button>

                  {showSources && (
                    <div style={{ marginTop: "10px" }}>
                      {result.sources.map((src) => (
                        <SourceCard
                          key={src.source_num}
                          src={src}
                          modeColor={modeColor}
                          highlight={highlighted === src.source_num}
                          cardRef={(el) => { sourceRefs.current[src.source_num] = el; }}
                        />
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Divider */}
              <div style={{ height: "1px", background: "#f3f4f6", margin: "14px 0" }} />

              {/* Footer */}
              <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                {ts && <span style={{ fontSize: "10px", color: "#9ca3af" }}>{formatTime(ts)}</span>}
                <span style={{ fontSize: "10px", color: "#9ca3af" }}>
                  See <strong style={{ color: "#6b7280" }}>Faithfulness & Provenance</strong> tab for evaluation
                </span>
                {onCompareAll && (
                  <button
                    onClick={onCompareAll}
                    style={{
                      marginLeft: "auto", padding: "5px 12px", borderRadius: "6px",
                      background: modeColor + "10", border: `1px solid ${modeColor}33`,
                      fontSize: "11px", fontWeight: 600, color: modeColor,
                      cursor: "pointer", transition: "background 0.15s",
                    }}
                  >
                    Compare with all modes →
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

      </div>
    </div>
  );
}
