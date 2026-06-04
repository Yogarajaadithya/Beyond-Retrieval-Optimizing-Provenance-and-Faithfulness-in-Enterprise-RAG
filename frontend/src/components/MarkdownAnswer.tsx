import type { ThemeColors } from "../theme";

// Lightweight inline-markdown renderer shared by Chat bubbles and Compare columns.
// Supports: **bold**, *italic*, # / ## / ###, "- " / "• " bullets, [Source N] badges.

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
  text, modeColor, colors, onSourceClick,
}: {
  text: string;
  modeColor: string;
  colors: ThemeColors;
  onSourceClick?: (num: number) => void;
}) {
  return (
    <>
      {parseInline(text).map((seg, i) => {
        if (seg.type === "bold")
          return <strong key={i} style={{ fontWeight: 700, color: colors.textPrimary }}>{seg.value}</strong>;
        if (seg.type === "italic")
          return <em key={i} style={{ fontStyle: "italic" }}>{seg.value}</em>;
        if (seg.type === "source")
          return (
            <button
              key={i}
              onClick={() => onSourceClick?.(seg.num)}
              style={{
                fontWeight: 700, fontSize: 11,
                color: modeColor, background: modeColor + "1f",
                borderRadius: 4, padding: "1px 6px",
                border: `1px solid ${modeColor}44`,
                whiteSpace: "nowrap", marginLeft: 2,
                cursor: onSourceClick ? "pointer" : "default",
                display: "inline",
                transition: "background 0.15s",
              }}
              onMouseEnter={(e) => { if (onSourceClick) (e.currentTarget as HTMLElement).style.background = modeColor + "33"; }}
              onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.background = modeColor + "1f"; }}
            >
              {seg.label}
            </button>
          );
        return <span key={i}>{seg.value}</span>;
      })}
    </>
  );
}

function renderLine(
  line: string,
  modeColor: string,
  colors: ThemeColors,
  onSourceClick: ((num: number) => void) | undefined,
  idx: number,
) {
  const bulletMatch = line.match(/^[-•]\s+(.*)/);
  if (bulletMatch) {
    return (
      <li key={idx} style={{ display: "flex", gap: 10, alignItems: "flex-start" }}>
        <span style={{
          marginTop: 8, flexShrink: 0,
          width: 5, height: 5, borderRadius: "50%",
          background: modeColor, opacity: 0.8, display: "inline-block",
        }} />
        <span style={{ fontSize: 14, lineHeight: "1.85", color: colors.textPrimary }}>
          <InlineLine text={bulletMatch[1]} modeColor={modeColor} colors={colors} onSourceClick={onSourceClick} />
        </span>
      </li>
    );
  }

  const headingMatch = line.match(/^(#{1,3})\s+(.*)/);
  if (headingMatch) {
    const level = headingMatch[1].length;
    const size = level === 1 ? 16 : level === 2 ? 15 : 14;
    return (
      <div key={idx} style={{ fontSize: size, fontWeight: 700, color: colors.textPrimary, margin: "8px 0 4px" }}>
        <InlineLine text={headingMatch[2]} modeColor={modeColor} colors={colors} onSourceClick={onSourceClick} />
      </div>
    );
  }

  return (
    <p key={idx} style={{ fontSize: 14, lineHeight: "1.85", color: colors.textPrimary, margin: "0 0 6px" }}>
      <InlineLine text={line} modeColor={modeColor} colors={colors} onSourceClick={onSourceClick} />
    </p>
  );
}

export default function AnswerText({
  text, modeColor, colors, onSourceClick,
}: {
  text: string;
  modeColor: string;
  colors: ThemeColors;
  onSourceClick?: (num: number) => void;
}) {
  const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);

  const blocks: React.ReactNode[] = [];
  let bulletBuffer: string[] = [];

  const flushBullets = (key: string) => {
    if (bulletBuffer.length === 0) return;
    blocks.push(
      <ul key={key} style={{ margin: "0 0 6px", padding: 0, listStyle: "none", display: "flex", flexDirection: "column", gap: 8 }}>
        {bulletBuffer.map((b, i) => renderLine(b, modeColor, colors, onSourceClick, i))}
      </ul>
    );
    bulletBuffer = [];
  };

  lines.forEach((line, idx) => {
    if (/^[-•]\s+/.test(line)) {
      bulletBuffer.push(line);
    } else {
      flushBullets(`bullets-${idx}`);
      blocks.push(renderLine(line, modeColor, colors, onSourceClick, idx));
    }
  });
  flushBullets("bullets-end");

  return <div>{blocks}</div>;
}
