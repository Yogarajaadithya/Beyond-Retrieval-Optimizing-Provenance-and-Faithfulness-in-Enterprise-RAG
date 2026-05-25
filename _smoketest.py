"""
_smoketest.py  (throwaway — safe to delete)

End-to-end sanity check: run ONE cross-doc question through all 3 RAG modes,
print the generated answer + which docs the sources came from + latency.
Skips RAGAS / citation validation (not needed to confirm the modes work).

The question is the canonical 2/3-vote query that all 3 modes were verified
on 2026-05-14 — re-running confirms nothing regressed after the PageIndex P1
routing changes.

Run:
    python _smoketest.py
"""

import os
import time
import traceback
from openai import AzureOpenAI
from dotenv import load_dotenv

load_dotenv()

QUESTION = (
    "What vote of the Board of Regents is required to enter a contract with "
    "a supplier affiliated with a university employee?"
)

llm = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
)
DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

SYSTEM_PROMPT = (
    "You are a helpful assistant answering questions about University of "
    "Michigan policy documents. Use ONLY the provided sources. Cite sources "
    "inline using [Source N]. If the sources do not contain enough "
    "information, say so. Be concise but complete."
)


def _generate(sources_block: str) -> str:
    resp = llm.chat.completions.create(
        model=DEPLOYMENT,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Question: {QUESTION}\n\nSources:\n{sources_block}"},
        ],
        temperature=0.0,
    )
    return resp.choices[0].message.content


def _doc_breakdown(doc_names: list[str]) -> str:
    counts: dict[str, int] = {}
    for d in doc_names:
        counts[d] = counts.get(d, 0) + 1
    return ", ".join(f"{k}:{v}" for k, v in counts.items())


def test_normal() -> None:
    print("\n" + "=" * 72)
    print("NORMAL RAG")
    print("=" * 72)
    from src.normal_rag.pipeline import NormalRAGPipeline
    t = time.time()
    pipe = NormalRAGPipeline(use_bm25=True, use_fusion=True, use_reranker=True,
                             candidate_k=10, final_top_k=5)
    result = pipe.retrieve(QUESTION, top_k=5)
    block = "\n---\n".join(
        f"[Source {i}]\nDocument: {s.doc_name}\nPage: {s.page_number} | Section: {s.section}\n"
        f"Text: {s.text}"
        for i, s in enumerate(result.sources, 1)
    )
    answer = _generate(block)
    dt = time.time() - t
    print(f"docs: {_doc_breakdown([s.doc_name for s in result.sources])} | {dt:.1f}s")
    print(f"ANSWER:\n{answer}\n")


def test_graph() -> None:
    print("\n" + "=" * 72)
    print("GRAPH RAG")
    print("=" * 72)
    from src.graph_rag.pipeline import GraphRAGPipeline
    t = time.time()
    pipe = GraphRAGPipeline(top_k=5)
    try:
        result = pipe.query(QUESTION)
        dt = time.time() - t
        docs = [s.get("doc_name", "?") for s in result.sources]
        print(f"docs: {_doc_breakdown(docs)} | {dt:.1f}s")
        print(f"ANSWER:\n{result.answer}\n")
    finally:
        pipe.close()


def test_pageindex() -> None:
    print("\n" + "=" * 72)
    print("PAGEINDEX")
    print("=" * 72)
    from src.pageindex_rag.pipeline import PageIndexPipeline
    t = time.time()
    pipe = PageIndexPipeline()
    result = pipe.retrieve(QUESTION, top_k=5)
    block = "\n---\n".join(
        f"[Source {i}]\nDocument: {s.doc_name}\nSection: {s.section}\n"
        f"Pages: {s.start_page}-{s.end_page}\nText: {s.text}"
        for i, s in enumerate(result.sources, 1)
    )
    answer = _generate(block)
    dt = time.time() - t
    print(f"selected docs: {result.selected_docs} | "
          f"docs: {_doc_breakdown([s.doc_name for s in result.sources])} | {dt:.1f}s")
    print(f"ANSWER:\n{answer}\n")


if __name__ == "__main__":
    print(f"QUESTION: {QUESTION}")
    for name, fn in (("normal", test_normal), ("graph", test_graph), ("pageindex", test_pageindex)):
        try:
            fn()
        except Exception:
            print(f"\n[{name.upper()} FAILED]")
            traceback.print_exc()
    print("\nSmoke test complete.")
