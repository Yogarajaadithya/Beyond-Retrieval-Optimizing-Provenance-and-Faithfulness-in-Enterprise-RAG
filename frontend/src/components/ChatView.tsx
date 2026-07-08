import { useState, useRef, useEffect } from "react";
import { queryRAGStream, pollEvaluation } from "../api";
import type { Mode, Corpus, ChatMessage, EvaluationResponse, QueryResponse, SourceItem, EvalEntry } from "../types";
import ChatMessageBubble from "./ChatMessage";
import Sidebar from "./Sidebar";
import FaithfulnessPanel from "./FaithfulnessPanel";
import { useTheme } from "../ThemeContext";

const MODE_COLOR: Record<Mode, (c: ReturnType<typeof useTheme>["colors"]) => string> = {
  normal:    (c) => c.modeNormal,
  graph:     (c) => c.modeGraph,
  pageindex: (c) => c.modePageindex,
};

export default function ChatView({
  messages,
  setMessages,
  mode,
  setMode,
  corpus,
  setCorpus,
  onNewQuery,
  onEvalDone,
  onCompareAll,
  onNewChat,
  evalEntries,
  selectedQueryId,
  onSelectQuery,
  onClearEvals,
}: {
  messages: ChatMessage[];
  setMessages: React.Dispatch<React.SetStateAction<ChatMessage[]>>;
  mode: Mode;
  setMode: (m: Mode) => void;
  corpus: Corpus;
  setCorpus: (c: Corpus) => void;
  onNewQuery: (queryId: string, question: string, mode: Mode, latencyMs: number, sources: import("../types").SourceItem[]) => void;
  onEvalDone: (result: EvaluationResponse) => void;
  onCompareAll: (question: string) => void;
  onNewChat: () => void;
  evalEntries: EvalEntry[];
  selectedQueryId: string | null;
  onSelectQuery: (id: string | null) => void;
  onClearEvals: () => void;
}) {
  const { colors } = useTheme();
  const [input, setInput] = useState("");
  const bottomRef   = useRef<HTMLDivElement>(null);
  const scrollerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  function handleJumpToMessage(id: string) {
    const el = scrollerRef.current?.querySelector(`[data-msg-id="${id}"]`);
    if (el instanceof HTMLElement) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    // If the next message is a bot answer with a query_id, select it in the panel.
    const idx = messages.findIndex((m) => m.id === id);
    if (idx >= 0 && idx + 1 < messages.length) {
      const next = messages[idx + 1];
      const qid = next.role === "bot" ? next.result?.query_id : undefined;
      if (qid) onSelectQuery(qid);
    }
  }

  function handleSend() {
    if (!input.trim()) return;
    const question = input.trim();
    setInput("");

    const userId = Date.now().toString();
    const botId = userId + "_bot";
    const now = Date.now();

    setMessages((prev) => [...prev, { id: userId, role: "user", text: question, timestamp: now }]);
    setMessages((prev) => [...prev, { id: botId,  role: "bot",  text: "", loading: true, mode }]);

    // Placeholder result populated when sources arrive — tokens then append into answer.
    const placeholderResult = (sources: SourceItem[]): QueryResponse => ({
      query_id: "",
      question,
      mode,
      answer: "",
      sources,
      latency_ms: 0,
      metrics: {
        latency_ms: 0, llm_calls: 0,
        prompt_tokens: 0, completion_tokens: 0,
        total_tokens: 0, estimated_cost_usd: 0,
      },
    });

    queryRAGStream(question, mode, {
      onSources: (sources) => {  // handlers below; corpus + top_k passed after

        setMessages((prev) =>
          prev.map((m) =>
            m.id === botId
              ? { ...m, loading: false, streaming: true, mode, result: placeholderResult(sources) }
              : m
          )
        );
      },
      onToken: (tok) => {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === botId && m.result
              ? { ...m, result: { ...m.result, answer: m.result.answer + tok } }
              : m
          )
        );
      },
      onDone: (full) => {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === botId
              ? { ...m, loading: false, streaming: false, result: full, mode, timestamp: Date.now() }
              : m
          )
        );
        onNewQuery(full.query_id, question, mode, full.latency_ms, full.sources);
        pollEvaluation(full.query_id, onEvalDone);
      },
      onError: (err) => {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === botId
              ? { ...m, loading: false, streaming: false, error: err, timestamp: Date.now() }
              : m
          )
        );
      },
    }, 5, corpus);
  }

  const activeModeColor = MODE_COLOR[mode](colors);

  return (
    <div style={{ height: "100%", display: "flex", flexDirection: "row", gap: 14 }}>

      <Sidebar
        mode={mode}
        setMode={setMode}
        corpus={corpus}
        setCorpus={setCorpus}
        messages={messages}
        evalEntries={evalEntries}
        onJumpToMessage={handleJumpToMessage}
        onNewChat={onNewChat}
      />

      {/* Main chat column */}
      <div style={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column" }}>

        {/* Chat messages */}
        <div
          ref={scrollerRef}
          style={{
            flex: 1, overflowY: "auto", padding: "4px 0",
            display: "flex", flexDirection: "column",
          }}
        >
          {messages.map((msg) => (
            <div key={msg.id} data-msg-id={msg.id}>
              <ChatMessageBubble
                message={msg}
                onCompareAll={msg.result ? () => onCompareAll(msg.result!.question) : undefined}
              />
            </div>
          ))}
          <div ref={bottomRef} />
        </div>

        {/* Input bar (full visual refresh comes in step 4 — minimal theme pass here) */}
        <div style={{
          background: colors.surface, borderRadius: 12, padding: 12,
          boxShadow: colors.shadow, marginTop: 12,
          border: `1px solid ${colors.border}`,
          display: "flex", gap: 10,
          transition: "background-color 0.2s ease, border-color 0.2s ease",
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
              flex: 1, padding: "10px 14px", borderRadius: 8,
              border: `1px solid ${colors.border}`, fontSize: 14, resize: "none",
              outline: "none", fontFamily: "inherit",
              color: colors.textPrimary, background: colors.surfaceMuted,
            }}
          />
          <button
            onClick={handleSend}
            disabled={!input.trim()}
            style={{
              padding: "10px 20px", borderRadius: 8,
              background: !input.trim() ? colors.surfaceMuted : activeModeColor,
              color: !input.trim() ? colors.textFaint : "#ffffff",
              border: "none", fontWeight: 700, fontSize: 14,
              cursor: !input.trim() ? "not-allowed" : "pointer",
              transition: "background 0.15s",
            }}
          >
            Send
          </button>
        </div>
      </div>

      {/* Right-side Faithfulness panel — always visible */}
      <FaithfulnessPanel
        entries={evalEntries}
        selectedQueryId={selectedQueryId}
        onSelectQuery={onSelectQuery}
        onClearAll={onClearEvals}
      />
    </div>
  );
}
