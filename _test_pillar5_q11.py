"""
_test_pillar5_q11.py (throwaway)

Focused smoke test: Q-1.1 (the canonical F3 body-text question) through
Graph RAG with Pillar 5.2 + 5.3 (chunk-direct path) active. Compare:
  - question class classification output
  - which docs the chunk-direct path surfaces
  - whether the final answer references the 24-hour rule
"""

from src.graph_rag.pipeline import GraphRAGPipeline
from src.graph_rag.graph_retriever import _classify_question, _extract_keywords

Q11 = ("Within how many hours must a lost, stolen, or compromised personally owned "
       "device that accesses sensitive institutional data be reported under U-M's "
       "Security of Personally Owned Devices policy?")

print("Query:", Q11)
print()
print("Keywords:", _extract_keywords(Q11))
print("Question tags:", _classify_question(Q11))
print()

pipe = GraphRAGPipeline(top_k=5)
try:
    result = pipe.query(Q11)
    print("Sources retrieved:")
    sources = getattr(result, "sources", []) or []
    for i, s in enumerate(sources, 1):
        # Robust to dict or object form
        get = (lambda k, d="": s.get(k, d)) if isinstance(s, dict) else (lambda k, d="": getattr(s, k, d))
        ent = get("entity_name", "")
        doc = get("doc_name", "")
        page = get("page_number", 0)
        section = get("section", "")
        text = (get("text_span", "") or "")[:200].replace("\n", " ")
        print(f"  [{i}] entity={ent!r}")
        print(f"      doc={doc} | page={page} | section={section}")
        print(f"      text: {text}...")
    print()
    answer = getattr(result, "answer", "") or ""
    print("ANSWER:")
    print(answer)
finally:
    pipe.close()
