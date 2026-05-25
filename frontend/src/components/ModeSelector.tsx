import type { Mode } from "../types";

interface Props {
  selected: Mode;
  onChange: (mode: Mode) => void;
  disabled: boolean;
}

const MODES: { id: Mode; label: string; description: string }[] = [
  { id: "normal", label: "Normal RAG", description: "Vector + BM25 + Reranker" },
  { id: "graph", label: "Graph RAG", description: "Neo4j Knowledge Graph" },
  { id: "pageindex", label: "PageIndex", description: "Reasoning-based Tree Search" },
];

export default function ModeSelector({ selected, onChange, disabled }: Props) {
  return (
    <div style={{ display: "flex", gap: "12px", marginBottom: "24px" }}>
      {MODES.map((mode) => (
        <button
          key={mode.id}
          onClick={() => onChange(mode.id)}
          disabled={disabled}
          style={{
            flex: 1,
            padding: "14px 16px",
            border: selected === mode.id ? "2px solid #2563eb" : "2px solid #e5e7eb",
            borderRadius: "10px",
            background: selected === mode.id ? "#eff6ff" : "#fff",
            color: selected === mode.id ? "#1d4ed8" : "#374151",
            cursor: disabled ? "not-allowed" : "pointer",
            opacity: disabled ? 0.6 : 1,
            textAlign: "left",
            transition: "all 0.15s",
          }}
        >
          <div style={{ fontWeight: 700, fontSize: "15px" }}>{mode.label}</div>
          <div style={{ fontSize: "12px", color: "#6b7280", marginTop: "3px" }}>
            {mode.description}
          </div>
        </button>
      ))}
    </div>
  );
}
