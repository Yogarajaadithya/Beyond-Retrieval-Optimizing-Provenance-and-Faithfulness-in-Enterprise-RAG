import type { RagasScores } from "../types";

interface Props {
  scores: RagasScores;
  latency_ms: number;
}

function ScoreBar({ label, value }: { label: string; value: number }) {
  const pct = Math.round(value * 100);
  const color = pct >= 80 ? "#16a34a" : pct >= 50 ? "#d97706" : "#dc2626";

  return (
    <div style={{ marginBottom: "10px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "4px" }}>
        <span style={{ fontSize: "13px", color: "#374151" }}>{label}</span>
        <span style={{ fontSize: "13px", fontWeight: 700, color }}>{value.toFixed(3)}</span>
      </div>
      <div style={{ height: "6px", background: "#e5e7eb", borderRadius: "999px" }}>
        <div
          style={{
            height: "100%",
            width: `${pct}%`,
            background: color,
            borderRadius: "999px",
            transition: "width 0.4s ease",
          }}
        />
      </div>
    </div>
  );
}

export default function RagasPanel({ scores, latency_ms }: Props) {
  return (
    <div>
      <ScoreBar label="Faithfulness" value={scores.faithfulness} />
      <ScoreBar label="Answer Relevancy" value={scores.answer_relevancy} />
      {scores.context_precision !== undefined && (
        <ScoreBar label="Context Precision" value={scores.context_precision} />
      )}
      <div style={{ marginTop: "12px", fontSize: "12px", color: "#9ca3af" }}>
        Total latency: {(latency_ms / 1000).toFixed(1)}s
      </div>
    </div>
  );
}
