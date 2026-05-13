import { useState } from "react";
import ChatView from "./components/ChatView";
import FaithfulnessView from "./components/FaithfulnessView";
import CompareView from "./components/CompareView";
import type { ChatMessage, Mode, EvaluationResponse, SourceItem, EvalEntry } from "./types";

type Tab = "chat" | "faithfulness" | "compare";

const WELCOME: ChatMessage = {
  id: "welcome",
  role: "bot",
  text: "Hello! Ask me anything about the Faculty Handbook. Select a retrieval mode above, then type your question.",
};

const TABS: { id: Tab; label: string }[] = [
  { id: "chat",          label: "Chat" },
  { id: "faithfulness",  label: "Faithfulness & Provenance" },
  { id: "compare",       label: "Compare" },
];

export default function App() {
  const [tab, setTab] = useState<Tab>("chat");
  const [messages, setMessages] = useState<ChatMessage[]>([WELCOME]);
  const [chatMode, setChatMode] = useState<Mode>("normal");

  // Evaluation history — newest entry first
  const [evalEntries, setEvalEntries] = useState<EvalEntry[]>([]);
  const evalReady = evalEntries.some((e) => e.evalResult?.status === "done");

  // Compare tab prefill
  const [compareQuestion, setCompareQuestion]   = useState<string | undefined>();

  function handleClearChat() {
    setMessages([WELCOME]);
    setEvalEntries([]);
  }

  function handleClearEvals() {
    setEvalEntries([]);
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
      background: "#f3f4f6", fontFamily: "'Inter', 'Segoe UI', sans-serif",
    }}>
      {/* Top bar */}
      <div style={{
        background: "#fff", borderBottom: "1px solid #e5e7eb",
        padding: "0 24px", display: "flex", alignItems: "center",
        height: "56px", flexShrink: 0,
      }}>
        <div style={{ fontWeight: 800, fontSize: "16px", color: "#111827", marginRight: "32px" }}>
          Faculty Handbook RAG
          <span style={{ fontWeight: 400, fontSize: "12px", color: "#9ca3af", marginLeft: "8px" }}>
            Master's Thesis Demo
          </span>
        </div>

        {/* Tabs */}
        {TABS.map((t) => (
          <button key={t.id} onClick={() => setTab(t.id)} style={{
            padding: "0 20px", height: "56px", border: "none",
            background: "none", cursor: "pointer",
            fontSize: "14px", fontWeight: 600,
            color: tab === t.id ? "#2563eb" : "#6b7280",
            borderBottom: tab === t.id ? "2px solid #2563eb" : "2px solid transparent",
            transition: "all 0.15s",
            position: "relative",
          }}>
            {t.label}
            {/* Dot indicator on Faithfulness tab when eval is ready */}
            {t.id === "faithfulness" && evalReady && tab !== "faithfulness" && (
              <span style={{
                position: "absolute", top: "12px", right: "8px",
                width: "7px", height: "7px", borderRadius: "50%",
                background: "#22c55e", display: "inline-block",
              }} />
            )}
          </button>
        ))}

        <div style={{ marginLeft: "auto", display: "flex", gap: "12px", alignItems: "center" }}>
          {tab === "chat" && (
            <button onClick={handleClearChat} style={{
              padding: "5px 12px", borderRadius: "6px",
              background: "none", border: "1px solid #e5e7eb",
              fontSize: "12px", color: "#6b7280", cursor: "pointer",
              fontWeight: 500,
            }}>
              Clear chat
            </button>
          )}
          {tab === "faithfulness" && evalEntries.length > 0 && (
            <button onClick={handleClearEvals} style={{
              padding: "5px 12px", borderRadius: "6px",
              background: "none", border: "1px solid #e5e7eb",
              fontSize: "12px", color: "#6b7280", cursor: "pointer",
              fontWeight: 500,
            }}>
              Clear all
            </button>
          )}
          <div style={{ display: "flex", gap: "8px" }}>
            {[
              { label: "Normal RAG", color: "#2563eb" },
              { label: "Graph RAG",  color: "#7c3aed" },
              { label: "PageIndex",  color: "#059669" },
            ].map(({ label, color }) => (
              <span key={label} style={{
                fontSize: "11px", fontWeight: 600, padding: "2px 8px",
                borderRadius: "999px", background: color + "18",
                color, border: `1px solid ${color}44`,
              }}>
                {label}
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* Main content */}
      <div style={{ flex: 1, padding: "16px 24px", overflow: "hidden", display: "flex", flexDirection: "column" }}>
        {tab === "chat" && (
          <ChatView
            messages={messages}
            setMessages={setMessages}
            mode={chatMode}
            setMode={setChatMode}
            onNewQuery={handleNewQuery}
            onEvalDone={handleEvalDone}
            onCompareAll={handleCompareAll}
          />
        )}
        {tab === "faithfulness" && (
          <FaithfulnessView entries={evalEntries} />
        )}
        {tab === "compare" && (
          <CompareView prefillQuestion={compareQuestion} />
        )}
      </div>
    </div>
  );
}
