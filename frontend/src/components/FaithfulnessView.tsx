import { useState } from "react";
import type { EvalEntry, SourceItem } from "../types";

const MODE_COLOR = { normal: "#2563eb", graph: "#7c3aed", pageindex: "#059669" };
const MODE_LABEL = { normal: "Normal RAG", graph: "Graph RAG", pageindex: "PageIndex" };
const GRADE_COLOR = { GREEN: "#16a34a", YELLOW: "#d97706", RED: "#dc2626" };
const GRADE_BG    = { GREEN: "#f0fdf4", YELLOW: "#fffbeb", RED: "#fef2f2" };

export default function FaithfulnessView({ entries }: { entries: EvalEntry[] }) {
  if (entries.length === 0) {
    return (
      <div style={{
        flex: 1, display: "flex", alignItems: "center", justifyContent: "center",
        color: "#9ca3af", fontSize: "14px",
      }}>
        Ask a question in the Chat tab to see faithfulness evaluation here.
      </div>
    );
  }

  return (
    <div style={{ flex: 1, overflowY: "auto", display: "flex", flexDirection: "column", gap: "20px" }}>
      {entries.map((entry, idx) => (
        <EvalCard key={entry.queryId} entry={entry} isLatest={idx === 0} />
      ))}
    </div>
  );
}

function EvalCard({ entry, isLatest }: { entry: EvalEntry; isLatest: boolean }) {
  const { question, mode, latencyMs, sources, evalResult } = entry;

  const isPending = !evalResult || evalResult.status === "pending";
  const isError   = evalResult?.status === "error";
  const isDone    = evalResult?.status === "done";

  const grades      = evalResult?.citation_grades ?? [];
  const ragas       = evalResult?.ragas_scores;
  const greenCount  = grades.filter((g) => g.grade === "GREEN").length;
  const yellowCount = grades.filter((g) => g.grade === "YELLOW").length;
  const redCount    = grades.filter((g) => g.grade === "RED").length;

  return (
    <div style={{
      display: "flex", flexDirection: "column", gap: "12px",
      opacity: isLatest ? 1 : 0.85,
    }}>
      {/* Divider for older entries */}
      {!isLatest && (
        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
          <div style={{ flex: 1, height: "1px", background: "#e5e7eb" }} />
          <span style={{ fontSize: "11px", color: "#9ca3af", fontWeight: 600 }}>EARLIER RESULT</span>
          <div style={{ flex: 1, height: "1px", background: "#e5e7eb" }} />
        </div>
      )}

      {/* Header */}
      <div style={{
        background: "#fff", borderRadius: "12px", padding: "16px 20px",
        boxShadow: "0 1px 3px rgba(0,0,0,0.08)",
        display: "flex", flexWrap: "wrap", gap: "12px", alignItems: "center",
      }}>
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ fontSize: "11px", color: "#9ca3af", fontWeight: 600, marginBottom: "4px" }}>QUESTION</div>
          <div style={{ fontSize: "14px", color: "#111827", fontWeight: 500 }}>{question}</div>
        </div>
        <div style={{ display: "flex", gap: "12px", flexShrink: 0 }}>
          <Pill label={MODE_LABEL[mode]} color={MODE_COLOR[mode]} />
          <Pill label={`${latencyMs.toFixed(0)}ms`} color="#6b7280" />
        </div>
      </div>

      {/* Loading */}
      {isPending && (
        <div style={{
          background: "#fff", borderRadius: "12px", padding: "32px 20px",
          boxShadow: "0 1px 3px rgba(0,0,0,0.08)",
          display: "flex", alignItems: "center", justifyContent: "center", gap: "12px",
        }}>
          <Spinner />
          <span style={{ color: "#6b7280", fontSize: "14px" }}>Evaluating answer with RAGAS + citation validator...</span>
        </div>
      )}

      {/* Error */}
      {isError && (
        <div style={{
          background: "#fef2f2", borderRadius: "12px", padding: "20px",
          border: "1px solid #fecaca", color: "#dc2626", fontSize: "14px",
        }}>
          Evaluation failed: {evalResult?.error ?? "Unknown error"}
        </div>
      )}

      {/* Results */}
      {isDone && (
        <>
          {ragas && (
            <div style={{
              background: "#fff", borderRadius: "12px", padding: "16px 20px",
              boxShadow: "0 1px 3px rgba(0,0,0,0.08)",
            }}>
              <SectionLabel>RAGAS SCORES</SectionLabel>
              <ScoreBar label="Faithfulness" value={ragas.faithfulness} />
              <ScoreBar label="Answer Relevancy" value={ragas.answer_relevancy} />
            </div>
          )}

          <div style={{
            background: "#fff", borderRadius: "12px", padding: "16px 20px",
            boxShadow: "0 1px 3px rgba(0,0,0,0.08)",
          }}>
            <SectionLabel>CITATION GRADES</SectionLabel>
            <div style={{ display: "flex", gap: "10px", marginBottom: grades.length ? "16px" : 0 }}>
              <GradeBadge grade="GREEN" count={greenCount} />
              <GradeBadge grade="YELLOW" count={yellowCount} />
              <GradeBadge grade="RED" count={redCount} />
            </div>
            {grades.map((g, i) => (
              <div key={i} style={{
                borderRadius: "8px", padding: "12px 14px", marginBottom: "8px",
                background: GRADE_BG[g.grade], border: `1px solid ${GRADE_COLOR[g.grade]}33`,
              }}>
                <div style={{ display: "flex", alignItems: "flex-start", gap: "10px" }}>
                  <span style={{
                    fontSize: "11px", fontWeight: 700, color: GRADE_COLOR[g.grade],
                    background: GRADE_COLOR[g.grade] + "22", borderRadius: "4px",
                    padding: "2px 6px", flexShrink: 0, marginTop: "1px",
                  }}>
                    {g.grade}
                  </span>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: "13px", color: "#111827", marginBottom: "4px" }}>
                      {g.claim} <span style={{ color: "#6b7280", fontWeight: 600 }}>[Source {g.source_num}]</span>
                    </div>
                    <div style={{ fontSize: "12px", color: "#6b7280" }}>{g.reason}</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      {/* Sources — shown while pending and after done */}
      {(isPending || isDone) && sources.length > 0 && (
        <div style={{
          background: "#fff", borderRadius: "12px", padding: "16px 20px",
          boxShadow: "0 1px 3px rgba(0,0,0,0.08)",
        }}>
          <SectionLabel>SOURCES &amp; PROVENANCE</SectionLabel>
          {sources.map((src) => {
            const srcGrades = isDone
              ? grades.filter((g) => Number(g.source_num) === src.source_num).map((g) => g.grade)
              : [];
            const grade = srcGrades.includes("RED") ? "RED"
              : srcGrades.includes("YELLOW") ? "YELLOW"
              : srcGrades.includes("GREEN") ? "GREEN"
              : undefined;
            return <SourceCard key={src.source_num} src={src} grade={grade} />;
          })}
        </div>
      )}
    </div>
  );
}

// ── Sub-components ─────────────────────────────────────────────────────────────

function SourceCard({ src, grade }: { src: SourceItem; grade?: string }) {
  const [expanded, setExpanded] = useState(false);
  const borderColor = grade ? GRADE_COLOR[grade as keyof typeof GRADE_COLOR] ?? "#e5e7eb" : "#e5e7eb";
  const bgColor     = grade ? GRADE_BG[grade as keyof typeof GRADE_BG] ?? "#f9fafb" : "#f9fafb";

  return (
    <div style={{
      borderRadius: "8px", border: `1px solid ${borderColor}`,
      background: bgColor, overflow: "hidden", marginBottom: "8px",
    }}>
      <div
        onClick={() => setExpanded(!expanded)}
        style={{ padding: "10px 14px", cursor: "pointer", display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}
      >
        <span style={{ fontSize: "11px", fontWeight: 700, background: "#eff6ff", color: "#1d4ed8", padding: "2px 8px", borderRadius: "4px", border: "1px solid #bfdbfe" }}>
          Source {src.source_num}
        </span>
        <span style={{ fontSize: "12px", fontWeight: 600, color: "#374151" }}>{src.doc_name}</span>
        <span style={{ fontSize: "12px", color: "#6b7280" }}>Page {src.page_number}</span>
        {src.section && <span style={{ fontSize: "12px", color: "#6b7280" }}>· {src.section}</span>}
        {grade && (
          <span style={{
            marginLeft: "auto", fontSize: "10px", fontWeight: 700,
            padding: "2px 7px", borderRadius: "4px",
            color: GRADE_COLOR[grade as keyof typeof GRADE_COLOR],
            background: GRADE_BG[grade as keyof typeof GRADE_BG],
            border: `1px solid ${GRADE_COLOR[grade as keyof typeof GRADE_COLOR]}44`,
          }}>
            {grade}
          </span>
        )}
        <span style={{ fontSize: "11px", color: "#9ca3af", marginLeft: grade ? "0" : "auto" }}>{expanded ? "▲" : "▼"}</span>
      </div>
      {!expanded && (
        <div style={{ padding: "0 14px 10px", fontSize: "12px", color: "#9ca3af", lineHeight: "1.5" }}>
          {src.text.slice(0, 140)}{src.text.length > 140 ? "…" : ""}
        </div>
      )}
      {expanded && (
        <div style={{ padding: "0 14px 12px", fontSize: "13px", color: "#374151", lineHeight: "1.75", borderTop: "1px solid #f0f0f0", paddingTop: "10px" }}>
          {src.text}
        </div>
      )}
    </div>
  );
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <div style={{ fontSize: "11px", fontWeight: 700, color: "#6b7280", marginBottom: "12px", letterSpacing: "0.05em" }}>
      {children}
    </div>
  );
}

function Pill({ label, color }: { label: string; color: string }) {
  return (
    <span style={{
      fontSize: "11px", fontWeight: 600, padding: "3px 10px",
      borderRadius: "999px", background: color + "18",
      color, border: `1px solid ${color}44`,
    }}>
      {label}
    </span>
  );
}

function ScoreBar({ label, value }: { label: string; value: number }) {
  const pct   = Math.round(value * 100);
  const color = value >= 0.8 ? "#16a34a" : value >= 0.5 ? "#d97706" : "#dc2626";
  return (
    <div style={{ marginBottom: "10px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "4px" }}>
        <span style={{ fontSize: "13px", color: "#374151" }}>{label}</span>
        <span style={{ fontSize: "13px", fontWeight: 700, color }}>{value.toFixed(3)}</span>
      </div>
      <div style={{ height: "6px", background: "#f3f4f6", borderRadius: "999px", overflow: "hidden" }}>
        <div style={{ width: `${pct}%`, height: "100%", background: color, borderRadius: "999px", transition: "width 0.6s ease" }} />
      </div>
    </div>
  );
}

function GradeBadge({ grade, count }: { grade: "GREEN" | "YELLOW" | "RED"; count: number }) {
  return (
    <span style={{
      fontSize: "12px", fontWeight: 700, padding: "4px 10px", borderRadius: "6px",
      background: GRADE_BG[grade], color: GRADE_COLOR[grade],
      border: `1px solid ${GRADE_COLOR[grade]}44`,
    }}>
      {count} {grade}
    </span>
  );
}

function Spinner() {
  return (
    <div style={{
      width: "18px", height: "18px", borderRadius: "50%",
      border: "2px solid #e5e7eb", borderTopColor: "#2563eb",
      animation: "spin 0.8s linear infinite",
    }} />
  );
}
