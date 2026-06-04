import type { ChatMessage, EvalEntry } from "./types";

const MODE_LABEL: Record<string, string> = {
  normal:    "Normal RAG",
  graph:     "Graph RAG",
  pageindex: "PageIndex",
};

/**
 * Render the entire chat session as Markdown — user questions, bot answers
 * (with cited sources), and any completed RAGAS + citation-grade evaluations.
 *
 * Use case: paste into the thesis writeup as a figure / evidence block.
 */
export function chatToMarkdown(messages: ChatMessage[], evalEntries: EvalEntry[]): string {
  const evalByQueryId = new Map<string, EvalEntry>();
  for (const e of evalEntries) evalByQueryId.set(e.queryId, e);

  const lines: string[] = [];
  lines.push("# Multi-Mode RAG System — Chat Export");
  lines.push("");
  lines.push(`_Exported ${new Date().toLocaleString()}_`);
  lines.push("");

  for (const msg of messages) {
    if (msg.role === "user") {
      lines.push("## User");
      lines.push("");
      lines.push(msg.text);
      lines.push("");
    } else if (msg.result) {
      const r = msg.result;
      const modeLabel = MODE_LABEL[r.mode] ?? r.mode;
      const latency = (r.latency_ms / 1000).toFixed(1);
      lines.push(`## ${modeLabel} — answer (${latency}s)`);
      lines.push("");
      lines.push(r.answer);
      lines.push("");

      if (r.sources.length > 0) {
        lines.push("### Sources");
        lines.push("");
        for (const s of r.sources) {
          lines.push(`- **[Source ${s.source_num}]** ${s.doc_name} · Page ${s.page_number}${s.section ? ` · ${s.section}` : ""}`);
          const preview = s.text.length > 240 ? s.text.slice(0, 240) + "…" : s.text;
          lines.push(`  > ${preview.replace(/\n/g, " ")}`);
        }
        lines.push("");
      }

      const evalEntry = r.query_id ? evalByQueryId.get(r.query_id) : undefined;
      const ev = evalEntry?.evalResult;
      if (ev?.status === "done") {
        lines.push("### Evaluation");
        lines.push("");
        if (ev.ragas_scores) {
          lines.push(`- Faithfulness: **${ev.ragas_scores.faithfulness.toFixed(3)}**`);
          lines.push(`- Answer Relevancy: **${ev.ragas_scores.answer_relevancy.toFixed(3)}**`);
        }
        const g = ev.citation_grades ?? [];
        const counts = {
          GREEN:  g.filter((x) => x.grade === "GREEN").length,
          YELLOW: g.filter((x) => x.grade === "YELLOW").length,
          RED:    g.filter((x) => x.grade === "RED").length,
        };
        lines.push(`- Citation grades: ${counts.GREEN} GREEN · ${counts.YELLOW} YELLOW · ${counts.RED} RED`);
        if (g.length > 0) {
          lines.push("");
          for (const cg of g) {
            lines.push(`  - **${cg.grade}** [Source ${cg.source_num}] — _${cg.reason}_`);
            lines.push(`    > ${cg.claim}`);
          }
        }
        lines.push("");
      }

      // Metrics
      const m = r.metrics;
      lines.push("### Metrics");
      lines.push("");
      lines.push(`- LLM calls: ${m.llm_calls} · Tokens: ${m.prompt_tokens.toLocaleString()} in / ${m.completion_tokens.toLocaleString()} out · Est. cost: $${m.estimated_cost_usd.toFixed(4)}`);
      lines.push("");
      lines.push("---");
      lines.push("");
    } else if (msg.error) {
      lines.push(`## Error (${MODE_LABEL[msg.mode ?? "normal"] ?? msg.mode ?? ""})`);
      lines.push("");
      lines.push(`> ${msg.error}`);
      lines.push("");
    }
    // Welcome / loading / streaming-in-progress messages are skipped.
  }

  return lines.join("\n");
}

/** Trigger a browser download of `content` as `filename`. */
export function downloadText(content: string, filename: string, mime: string = "text/markdown"): void {
  const blob = new Blob([content], { type: `${mime};charset=utf-8` });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  // Defer revoke so the browser has time to start the download
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
