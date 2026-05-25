import { useState, useRef, useEffect } from "react";
import { queryRAG, pollEvaluation } from "../api";
import type { Mode, ChatMessage, EvaluationResponse } from "../types";
import ChatMessageBubble from "./ChatMessage";

const MODES: { id: Mode; label: string; color: string }[] = [
  { id: "normal",    label: "Normal RAG",  color: "#2563eb" },
  { id: "graph",     label: "Graph RAG",   color: "#7c3aed" },
  { id: "pageindex", label: "PageIndex",   color: "#059669" },
];

export default function ChatView({
  messages,
  setMessages,
  mode,
  setMode,
  onNewQuery,
  onEvalDone,
  onCompareAll,
}: {
  messages: ChatMessage[];
  setMessages: React.Dispatch<React.SetStateAction<ChatMessage[]>>;
  mode: Mode;
  setMode: (m: Mode) => void;
  onNewQuery: (queryId: string, question: string, mode: Mode, latencyMs: number, sources: import("../types").SourceItem[]) => void;
  onEvalDone: (result: EvaluationResponse) => void;
  onCompareAll: (question: string) => void;
}) {
  const [input, setInput] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);



  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function handleSend() {
    if (!input.trim()) return;
    const question = input.trim();
    setInput("");

    const userId = Date.now().toString();
    const botId = userId + "_bot";

    const now = Date.now();

    // Add user message
    setMessages((prev) => [...prev, { id: userId, role: "user", text: question, timestamp: now }]);

    // Add loading bot message
    setMessages((prev) => [...prev, { id: botId, role: "bot", text: "", loading: true, mode }]);

    try {
      const result = await queryRAG(question, mode);
      setMessages((prev) =>
        prev.map((m) =>
          m.id === botId ? { ...m, loading: false, result, mode, timestamp: Date.now() } : m
        )
      );
      // Notify App of new query and start polling for evaluation
      onNewQuery(result.query_id, question, mode, result.latency_ms, result.sources);
      pollEvaluation(result.query_id, onEvalDone);
    } catch (e) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === botId
            ? { ...m, loading: false, error: e instanceof Error ? e.message : "Request failed. Is the API running?", timestamp: Date.now() }
            : m
        )
      );
    }
  }

  const selectedMode = MODES.find((m) => m.id === mode)!;

  return (
    <div style={{ height: "100%", display: "flex", flexDirection: "column" }}>

      {/* Mode selector */}
      <div style={{
        background: "#fff", borderRadius: "12px", padding: "12px 16px",
        boxShadow: "0 1px 3px rgba(0,0,0,0.08)", marginBottom: "12px",
        display: "flex", gap: "8px", alignItems: "center",
      }}>
        <span style={{ fontSize: "12px", color: "#6b7280", fontWeight: 600, marginRight: "4px" }}>Mode:</span>
        {MODES.map((m) => (
          <button
            key={m.id}
            onClick={() => setMode(m.id)}
            style={{
              padding: "6px 14px", borderRadius: "999px", border: "2px solid",
              borderColor: mode === m.id ? m.color : "#e5e7eb",
              background: mode === m.id ? m.color : "#fff",
              color: mode === m.id ? "#fff" : "#374151",
              fontSize: "13px", fontWeight: 600, cursor: "pointer",
              transition: "all 0.15s",
            }}
          >
            {m.label}
          </button>
        ))}
        <div style={{ marginLeft: "auto", fontSize: "11px", color: "#9ca3af" }}>
          Active: <span style={{ color: selectedMode.color, fontWeight: 700 }}>{selectedMode.label}</span>
        </div>
      </div>

      {/* Chat messages */}
      <div style={{
        flex: 1, overflowY: "auto", padding: "4px 0",
        display: "flex", flexDirection: "column",
      }}>
        {messages.map((msg) => (
          <ChatMessageBubble
            key={msg.id}
            message={msg}
            onCompareAll={msg.result ? () => onCompareAll(msg.result!.question) : undefined}

          />
        ))}
        <div ref={bottomRef} />
      </div>

      {/* Input bar */}
      <div style={{
        background: "#fff", borderRadius: "12px", padding: "12px",
        boxShadow: "0 1px 3px rgba(0,0,0,0.08)", marginTop: "12px",
        display: "flex", gap: "10px",
      }}>
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              handleSend();
            }
          }}
          placeholder="Ask a question about the Faculty Handbook... (Enter to send, Shift+Enter for new line)"
          rows={2}
          style={{
            flex: 1, padding: "10px 14px", borderRadius: "8px",
            border: "1px solid #d1d5db", fontSize: "14px", resize: "none",
            outline: "none", fontFamily: "inherit", color: "#111827",
          }}
        />
        <button
          onClick={handleSend}
          disabled={!input.trim()}
          style={{
            padding: "10px 20px", borderRadius: "8px",
            background: !input.trim() ? "#e5e7eb" : selectedMode.color,
            color: !input.trim() ? "#9ca3af" : "#fff",
            border: "none", fontWeight: 700, fontSize: "14px",
            cursor: !input.trim() ? "not-allowed" : "pointer",
            transition: "background 0.15s",
          }}
        >
          Send
        </button>
      </div>
    </div>
  );
}
