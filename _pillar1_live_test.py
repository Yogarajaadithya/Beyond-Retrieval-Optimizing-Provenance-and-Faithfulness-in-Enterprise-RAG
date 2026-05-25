"""
_pillar1_live_test.py (throwaway)

End-to-end live test of Pillar 1: run Q-3.2, Q-5.1, Q-5.2 through the
full Graph RAG pipeline (BM25 retrieval + LLM answer generation) and
capture answers + sources. These are the same questions that previously
abstained or returned wrong-topic FH sources.
"""

import time
import traceback
from src.graph_rag.pipeline import GraphRAGPipeline

QUESTIONS = [
    (
        "Q-3.2 (relational; previously: abstained)",
        "Which committee makes ICOI recommendations, and to whom?",
        "Expected: ICOI Committee -> President; source = Doc 6 (Institutional COI) §7",
    ),
    (
        "Q-5.1 (cross-doc disambiguation; previously: partial - only ICOI half, wrong-topic FH sources)",
        "What is the difference between an Institutional Conflict of Interest (ICOI) and an individual Conflict of Interest in research at U-M, and which oversight body handles each?",
        "Expected: ICOI = institutional, handled by ICOI Committee -> President (Doc 6); individual COI = OVPR COI / MEDCOI under VPRI (Doc 7)",
    ),
    (
        "Q-5.2 (cross-doc; previously: 'not defined in any provided excerpts' + ECRT/Title IX sources)",
        "Where is the term 'institutional data' formally defined at U-M, and which other policy explicitly cross-references this definition?",
        "Expected: SPG 601.12 (Doc 9); cross-ref by SPG 601.33 (Doc 5)",
    ),
]

print("=" * 80)
print("Pillar 1 - Live end-to-end test: Graph RAG with Lucene BM25 retrieval")
print("=" * 80)

pipe = GraphRAGPipeline(top_k=5)
try:
    for label, question, expected in QUESTIONS:
        print()
        print("=" * 80)
        print(label)
        print(f"  Expected: {expected}")
        print(f"  Q: {question}")
        print("=" * 80)
        t = time.time()
        try:
            result = pipe.query(question)
            dt = time.time() - t
            answer = getattr(result, "answer", None) or "(no answer attr)"
            sources = getattr(result, "sources", []) or []
            print(f"\n--- ANSWER ({dt:.1f}s) ---")
            print(answer)
            print(f"\n--- SOURCES RETRIEVED ({len(sources)}) ---")
            for i, s in enumerate(sources, 1):
                # Sources may be GraphSource objects OR dicts depending on pipeline wrapping
                if hasattr(s, "doc_name"):
                    doc = s.doc_name or "?"
                    page = s.page_number or 0
                    ent = s.entity_name or "?"
                    text = (s.text_span or "")[:150]
                else:
                    doc = s.get("doc_name", "?") or "?"
                    page = s.get("page_number", 0) or 0
                    ent = s.get("entity_name", "?") or s.get("entity", "?")
                    text = (s.get("text_span", "") or s.get("text", ""))[:150]
                print(f"  [{i}] doc={doc[:55]}")
                print(f"      p{page} | entity: {ent}")
                print(f"      text: {text}...")
        except Exception:
            print(f"\n[ERROR after {time.time() - t:.1f}s]")
            traceback.print_exc()
finally:
    pipe.close()

print("\nDone.")
