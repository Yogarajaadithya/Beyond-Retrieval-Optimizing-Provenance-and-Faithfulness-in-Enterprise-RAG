import type { CitationGrade } from "../types";

const GRADE_STYLES: Record<string, { bg: string; color: string; border: string; label: string }> = {
  GREEN:  { bg: "#f0fdf4", color: "#166534", border: "#bbf7d0", label: "GREEN" },
  YELLOW: { bg: "#fefce8", color: "#854d0e", border: "#fde68a", label: "YELLOW" },
  RED:    { bg: "#fef2f2", color: "#991b1b", border: "#fecaca", label: "RED" },
};

interface Props {
  grades: CitationGrade[];
}

export default function CitationBadge({ grades }: Props) {
  if (!grades || grades.length === 0) {
    return (
      <div style={{ color: "#9ca3af", fontSize: "13px", fontStyle: "italic" }}>
        No cited claims found to validate.
      </div>
    );
  }

  const green  = grades.filter((g) => g.grade === "GREEN").length;
  const yellow = grades.filter((g) => g.grade === "YELLOW").length;
  const red    = grades.filter((g) => g.grade === "RED").length;

  return (
    <div>
      {/* Summary bar */}
      <div style={{ display: "flex", gap: "10px", marginBottom: "14px" }}>
        {[
          { label: `${green} GREEN`,  style: GRADE_STYLES.GREEN },
          { label: `${yellow} YELLOW`, style: GRADE_STYLES.YELLOW },
          { label: `${red} RED`,      style: GRADE_STYLES.RED },
        ].map(({ label, style }) => (
          <span
            key={label}
            style={{
              padding: "4px 12px",
              borderRadius: "999px",
              fontSize: "13px",
              fontWeight: 600,
              background: style.bg,
              color: style.color,
              border: `1px solid ${style.border}`,
            }}
          >
            {label}
          </span>
        ))}
      </div>

      {/* Individual claims */}
      <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
        {grades.map((g, i) => {
          const style = GRADE_STYLES[g.grade] || GRADE_STYLES.RED;
          return (
            <div
              key={i}
              style={{
                padding: "12px 14px",
                borderRadius: "8px",
                background: style.bg,
                border: `1px solid ${style.border}`,
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "4px" }}>
                <span
                  style={{
                    fontSize: "11px",
                    fontWeight: 700,
                    color: style.color,
                    background: style.border,
                    padding: "2px 8px",
                    borderRadius: "4px",
                  }}
                >
                  {style.label}
                </span>
                <span style={{ fontSize: "12px", color: "#6b7280" }}>
                  [Source {g.source_num}]
                </span>
              </div>
              <div style={{ fontSize: "14px", color: "#111827", marginBottom: "4px" }}>
                "{g.claim}"
              </div>
              <div style={{ fontSize: "12px", color: style.color, fontStyle: "italic" }}>
                {g.reason}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
