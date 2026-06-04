import { useState } from "react";
import ChatView from "./components/ChatView";
import CompareView from "./components/CompareView";
import { useTheme } from "./ThemeContext";
import { chatToMarkdown, downloadText } from "./exportMarkdown";
import type { ChatMessage, Mode, EvaluationResponse, SourceItem, EvalEntry } from "./types";

type Tab = "chat" | "compare";

const WELCOME: ChatMessage = {
  id: "welcome",
  role: "bot",
  text: "Hello! Ask me anything about the Faculty Handbook. Select a retrieval mode above, then type your question.",
};

const TABS: { id: Tab; label: string }[] = [
  { id: "chat",    label: "Chat" },
  { id: "compare", label: "Compare" },
];

const TOP_BAR_HEIGHT = 48; // slimmed from 56px

export default function App() {
  const { mode: themeMode, colors, toggle: toggleTheme } = useTheme();
  const [tab, setTab] = useState<Tab>("chat");
  const [messages, setMessages] = useState<ChatMessage[]>([WELCOME]);
  const [chatMode, setChatMode] = useState<Mode>("normal");

  // Evaluation history — newest entry first.
  const [evalEntries, setEvalEntries] = useState<EvalEntry[]>([]);
  // Which entry the Faithfulness side panel is focused on (null = follow latest).
  const [selectedQueryId, setSelectedQueryId] = useState<string | null>(null);

  // Compare tab prefill
  const [compareQuestion, setCompareQuestion]   = useState<string | undefined>();

  function handleClearChat() {
    setMessages([WELCOME]);
    setEvalEntries([]);
    setSelectedQueryId(null);
  }

  function handleClearEvals() {
    setEvalEntries([]);
    setSelectedQueryId(null);
  }

  function handleExportChat() {
    const md = chatToMarkdown(messages, evalEntries);
    const ts = new Date().toISOString().replace(/[:T]/g, "-").slice(0, 19);
    downloadText(md, `chat-${ts}.md`);
  }

  function handleCompareAll(question: string) {
    setCompareQuestion(question);
    setTab("compare");
  }

  function handleNewQuery(queryId: string, question: string, mode: Mode, latencyMs: number, sources: SourceItem[]) {
    const newEntry: EvalEntry = { queryId, question, mode, latencyMs, sources, evalResult: null };
    setEvalEntries((prev) => [newEntry, ...prev]);
  }

  function handleEvalDone(result: EvaluationResponse) {
    setEvalEntries((prev) =>
      prev.map((e) => e.queryId === result.query_id ? { ...e, evalResult: result } : e)
    );
  }

  return (
    <div style={{
      height: "100vh", display: "flex", flexDirection: "column",
      background: colors.bg, fontFamily: "'Inter', 'Segoe UI', sans-serif",
      transition: "background-color 0.2s ease",
    }}>
      {/* Top bar */}
      <div style={{
        background: colors.surface, borderBottom: `1px solid ${colors.border}`,
        padding: "0 20px", display: "flex", alignItems: "center",
        height: `${TOP_BAR_HEIGHT}px`, flexShrink: 0,
        transition: "background-color 0.2s ease, border-color 0.2s ease",
      }}>
        <div style={{ fontWeight: 700, fontSize: "14px", color: colors.textPrimary, marginRight: "28px", letterSpacing: "-0.01em" }}>
          Multi-Mode RAG System
          <span style={{ fontWeight: 400, fontSize: "11px", color: colors.textFaint, marginLeft: "8px" }}>
            Master's Thesis Demo
          </span>
        </div>

        {/* Tabs */}
        {TABS.map((t) => (
          <button key={t.id} onClick={() => setTab(t.id)} style={{
            padding: "0 16px", height: `${TOP_BAR_HEIGHT}px`, border: "none",
            background: "none", cursor: "pointer",
            fontSize: "13px", fontWeight: 600,
            color: tab === t.id ? colors.modeNormal : colors.textMuted,
            borderBottom: tab === t.id ? `2px solid ${colors.modeNormal}` : "2px solid transparent",
            transition: "all 0.15s",
            position: "relative",
          }}>
            {t.label}
          </button>
        ))}

        <div style={{ marginLeft: "auto", display: "flex", gap: "10px", alignItems: "center" }}>
          {tab === "chat" && messages.length > 1 && (
            <button
              onClick={handleExportChat}
              title="Download chat as Markdown"
              style={{
                padding: "5px 11px", borderRadius: "6px",
                background: "none", border: `1px solid ${colors.border}`,
                fontSize: "11px", color: colors.textMuted, cursor: "pointer",
                fontWeight: 500,
              }}>
              ⤓ Export
            </button>
          )}
          {tab === "chat" && (
            <button onClick={handleClearChat} style={{
              padding: "5px 11px", borderRadius: "6px",
              background: "none", border: `1px solid ${colors.border}`,
              fontSize: "11px", color: colors.textMuted, cursor: "pointer",
              fontWeight: 500,
            }}>
              Clear chat
            </button>
          )}
          <div style={{ display: "flex", gap: "6px" }}>
            {[
              { label: "Normal RAG", color: colors.modeNormal },
              { label: "Graph RAG",  color: colors.modeGraph },
              { label: "PageIndex",  color: colors.modePageindex },
            ].map(({ label, color }) => (
              <span key={label} style={{
                fontSize: "10px", fontWeight: 600, padding: "2px 7px",
                borderRadius: "999px", background: color + "18",
                color, border: `1px solid ${color}44`,
              }}>
                {label}
              </span>
            ))}
          </div>

          {/* Theme toggle */}
          <button
            onClick={toggleTheme}
            title={themeMode === "dark" ? "Switch to light theme" : "Switch to dark theme"}
            aria-label="Toggle theme"
            style={{
              width: "28px", height: "28px", borderRadius: "7px",
              background: "none", border: `1px solid ${colors.border}`,
              color: colors.textSecondary, cursor: "pointer",
              fontSize: "13px", lineHeight: 1, display: "flex",
              alignItems: "center", justifyContent: "center",
              transition: "background-color 0.15s, border-color 0.15s",
            }}
          >
            {themeMode === "dark" ? "☀" : "🌙"}
          </button>
        </div>
      </div>

      {/* Main content — both tabs stay mounted (display toggle) so in-flight
          requests on the inactive tab keep updating their local state. */}
      <div style={{ flex: 1, padding: "14px 20px", overflow: "hidden", display: "flex", flexDirection: "column" }}>
        <div style={{ flex: 1, minHeight: 0, display: tab === "chat" ? "flex" : "none", flexDirection: "column" }}>
          <ChatView
            messages={messages}
            setMessages={setMessages}
            mode={chatMode}
            setMode={setChatMode}
            onNewQuery={handleNewQuery}
            onEvalDone={handleEvalDone}
            onCompareAll={handleCompareAll}
            onNewChat={handleClearChat}
            evalEntries={evalEntries}
            selectedQueryId={selectedQueryId}
            onSelectQuery={setSelectedQueryId}
            onClearEvals={handleClearEvals}
          />
        </div>
        <div style={{ flex: 1, minHeight: 0, display: tab === "compare" ? "flex" : "none", flexDirection: "column" }}>
          <CompareView prefillQuestion={compareQuestion} />
        </div>
      </div>
    </div>
  );
}
