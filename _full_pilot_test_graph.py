"""
_full_pilot_test_graph.py (throwaway)

Run ALL 14 pilot questions through Graph RAG (with Pillar 1 = Lucene BM25 active).
Capture per-question: question, expected answer summary, actual answer, source
distribution by doc, abstention Y/N, latency. Produce a summary table at the end.
"""

import json
import time
import traceback
from pathlib import Path
from collections import Counter

from src.graph_rag.pipeline import GraphRAGPipeline


PILOT_PATH = Path("data/test_set/test_questions_pilot.json")


def detect_abstain(answer: str) -> bool:
    """
    Refined abstention detector (revised 2026-05-25 post-Pillar-4).

    Earlier version flagged any answer containing phrases like *"the provided
    sources do not state X"* — but those frequently appear as *qualifiers*
    inside otherwise-correct partial answers (e.g., Q-2.1, Q-2.2, Q-4.2),
    producing false positives that distort the pilot abstention metric.

    New rule (two conditions; either implies abstention):
      1. **Opens with refusal language** — answer begins with one of the
         canonical "I don't have enough information" / "the sources do not
         contain" phrasings.
      2. **Has zero `[Source N]` citations anywhere** — a real answer the
         LLM derived from context will always cite at least one source.
         No citation = the LLM had nothing to ground on.

    Conversely, an answer that opens with substantive content AND carries
    at least one `[Source N]` citation is NOT abstention, even if it
    contains qualifier phrases like "the provided sources do not state the
    full underlying criteria" further down.
    """
    if not answer or not answer.strip():
        return True

    text = answer.strip()
    head = text[:200].lower()

    refusal_openings = (
        "i don't have enough information",
        "i do not have enough information",
        "i cannot answer",
        "the provided sources do not contain",
        "the supplied sources do not",
        "i don't have additional information",
        "no information is available",
        "the provided sources do not provide",
        "the provided sources do not include",
        "the sources provided do not contain",
    )
    if head.startswith(refusal_openings):
        return True

    if "[source" not in text.lower():
        return True

    return False


def doc_short(name: str) -> str:
    """Compact a long doc_name to its core identifier."""
    if not name:
        return "?"
    # Drop common preamble and shorten
    for token, repl in [
        ("Compliance Policy", "ICOI"),
        ("Conflict of Interest Policy", "Indiv-COI"),
        ("Acceptable Use Policy", "AccUse"),
        ("Access Control", "Devices"),
        ("Procurement Policy", "Procurement"),
        ("Export Control Policy", "ExportControl"),
        ("Data Privacy", "DataPrivacy"),
        ("Information Security Policy", "InfoSec"),
        ("Workplace Harassment", "Misconduct"),
        ("Corporate Governance", "PolicyHier"),
        ("Environmental", "Climate"),
        ("Faculty Handbook", "FH"),
    ]:
        if token in name:
            return repl
    return name[:25]


with open(PILOT_PATH, encoding="utf-8") as f:
    pilot = json.load(f)

questions = pilot["questions"]
print(f"Loaded {len(questions)} pilot questions from {PILOT_PATH}")
print()

results: list[dict] = []

pipe = GraphRAGPipeline(top_k=5)
try:
    for i, q in enumerate(questions, 1):
        qid = q["id"]
        arch = q["archetype"]
        text = q["question"]
        expected_pred = q["paradigm_predictions"].get("graph", "?")
        difficulty = q.get("difficulty", "?")

        print(f"{'=' * 80}")
        print(f"[{i}/{len(questions)}] {qid} ({arch}, {difficulty}; predicted Graph: {expected_pred})")
        print(f"  Q: {text}")
        print(f"{'-' * 80}")

        t = time.time()
        answer = ""
        sources_summary: dict[str, int] = {}
        abstained = False
        err = None
        try:
            result = pipe.query(text)
            dt = time.time() - t
            answer = getattr(result, "answer", "") or ""
            sources = getattr(result, "sources", []) or []
            doc_counter: Counter = Counter()
            for s in sources:
                doc = s.get("doc_name", "?") if isinstance(s, dict) else getattr(s, "doc_name", "?")
                doc_counter[doc_short(doc) or "?"] += 1
            sources_summary = dict(doc_counter)
            abstained = detect_abstain(answer)
        except Exception as e:
            dt = time.time() - t
            err = f"{type(e).__name__}: {str(e)[:200]}"
            print(f"  ERROR: {err}")

        print(f"  Latency: {dt:.1f}s | abstained: {abstained}")
        print(f"  Source docs: {sources_summary}")
        snippet = answer[:300].replace("\n", " ").strip()
        if snippet:
            print(f"  Answer snippet: {snippet}{'...' if len(answer) > 300 else ''}")
        print()

        results.append({
            "id": qid,
            "archetype": arch,
            "difficulty": difficulty,
            "predicted_graph": expected_pred,
            "abstained": abstained,
            "latency_s": round(dt, 1),
            "source_docs": sources_summary,
            "answer_first_300": (answer[:300] or ""),
            "error": err,
        })

finally:
    pipe.close()

# ---------------------------------------------------------------------------
# Summary table
# ---------------------------------------------------------------------------
print()
print("=" * 80)
print("SUMMARY — all 14 pilot questions through Graph RAG (Pillar 1 active)")
print("=" * 80)
print()
print(f"{'ID':<6} {'archetype':<24} {'pred':<14} {'abstain':<8} {'latency':<8} {'docs'}")
print("-" * 100)
for r in results:
    docs = ", ".join(f"{k}:{v}" for k, v in r["source_docs"].items())
    print(f"{r['id']:<6} {r['archetype']:<24} {r['predicted_graph']:<14} "
          f"{'YES' if r['abstained'] else 'no':<8} "
          f"{r['latency_s']:>5}s   {docs}")

abstain_count = sum(1 for r in results if r["abstained"])
predicted_abstain = sum(1 for r in results if r["predicted_graph"] == "should_abstain")
unexpected_abstain = sum(
    1 for r in results
    if r["abstained"] and r["predicted_graph"] not in {"should_abstain", "likely_fail"}
)
correct_abstain = sum(
    1 for r in results
    if r["abstained"] and r["predicted_graph"] == "should_abstain"
)

print()
print(f"Total: {len(results)} questions")
print(f"  Abstained: {abstain_count}/{len(results)}")
print(f"  Predicted to abstain: {predicted_abstain}")
print(f"  Correct abstentions (should_abstain + did): {correct_abstain}")
print(f"  Unexpected abstentions (predicted correct/partial but abstained): {unexpected_abstain}")

# Save full results as JSON for the user's record
out_path = Path("data/test_set/_pilot_graphrag_pillar1_results.json")
out_path.parent.mkdir(parents=True, exist_ok=True)
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)
print(f"\nFull per-question results saved to {out_path}")
