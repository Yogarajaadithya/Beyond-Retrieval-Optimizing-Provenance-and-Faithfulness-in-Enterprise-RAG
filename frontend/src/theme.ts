// Theme tokens for light + dark modes.
// Other components migrate from hex literals to these tokens as each is
// redesigned (see docs/frontend_handoff_2026-05-26.md §3 for the original
// light-mode hex tokens this file replaces).

export type ThemeMode = "light" | "dark";

export interface ThemeColors {
  // Surfaces
  bg: string;            // app background
  surface: string;       // cards, panels, top bar
  surfaceHover: string;  // hovered cards
  surfaceMuted: string;  // chip backgrounds, soft dividers

  // Borders
  border: string;
  borderStrong: string;

  // Text
  textPrimary: string;
  textSecondary: string;
  textMuted: string;
  textFaint: string;

  // Brand / mode colors — identity, kept consistent across themes
  // (slightly brightened in dark for readable contrast)
  modeNormal: string;
  modeGraph: string;
  modePageindex: string;

  // Grade colors (Green / Yellow / Red citation grades)
  green: string;     greenBg: string;
  yellow: string;    yellowBg: string;
  red: string;       redBg: string;

  shadow: string;
}

export const lightTheme: ThemeColors = {
  bg:           "#f3f4f6",
  surface:      "#ffffff",
  surfaceHover: "#f9fafb",
  surfaceMuted: "#f3f4f6",

  border:       "#e5e7eb",
  borderStrong: "#d1d5db",

  textPrimary:   "#111827",
  textSecondary: "#374151",
  textMuted:     "#6b7280",
  textFaint:     "#9ca3af",

  modeNormal:    "#2563eb",
  modeGraph:     "#7c3aed",
  modePageindex: "#059669",

  green:  "#16a34a", greenBg:  "#f0fdf4",
  yellow: "#d97706", yellowBg: "#fffbeb",
  red:    "#dc2626", redBg:    "#fef2f2",

  shadow: "0 1px 3px rgba(0,0,0,0.08)",
};

export const darkTheme: ThemeColors = {
  bg:           "#0f172a",  // slate-900
  surface:      "#1e293b",  // slate-800
  surfaceHover: "#273549",
  surfaceMuted: "#0b1220",

  border:       "#334155",  // slate-700
  borderStrong: "#475569",  // slate-600

  textPrimary:   "#f1f5f9",  // slate-100
  textSecondary: "#cbd5e1",  // slate-300
  textMuted:     "#94a3b8",  // slate-400
  textFaint:     "#64748b",  // slate-500

  modeNormal:    "#3b82f6",  // blue-500 (brighter than light's 600 for dark contrast)
  modeGraph:     "#a855f7",  // purple-500
  modePageindex: "#10b981",  // emerald-500

  green:  "#4ade80", greenBg:  "#052e1d",
  yellow: "#facc15", yellowBg: "#3f2d04",
  red:    "#f87171", redBg:    "#3a0c0c",

  shadow: "0 1px 3px rgba(0,0,0,0.4)",
};
