import type { SourceItem } from "../types";

interface Props {
  sources: SourceItem[];
}

export default function SourceList({ sources }: Props) {
  if (!sources || sources.length === 0) return null;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
      {sources.map((src) => (
        <div
          key={src.source_num}
          style={{
            padding: "12px 14px",
            borderRadius: "8px",
            background: "#f9fafb",
            border: "1px solid #e5e7eb",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "6px" }}>
            <span
              style={{
                fontWeight: 700,
                fontSize: "13px",
                color: "#1d4ed8",
                background: "#eff6ff",
                padding: "2px 8px",
                borderRadius: "4px",
                border: "1px solid #bfdbfe",
              }}
            >
              Source {src.source_num}
            </span>
            <span style={{ fontSize: "13px", color: "#374151", fontWeight: 600 }}>
              {src.doc_name}
            </span>
            <span style={{ fontSize: "12px", color: "#6b7280" }}>
              Page {src.page_number}
            </span>
            {src.section && (
              <span style={{ fontSize: "12px", color: "#6b7280" }}>
                | {src.section}
              </span>
            )}
          </div>
          <div
            style={{
              fontSize: "13px",
              color: "#4b5563",
              lineHeight: "1.6",
              maxHeight: "80px",
              overflow: "hidden",
              textOverflow: "ellipsis",
            }}
          >
            {src.text.slice(0, 220)}
            {src.text.length > 220 ? "..." : ""}
          </div>
        </div>
      ))}
    </div>
  );
}
