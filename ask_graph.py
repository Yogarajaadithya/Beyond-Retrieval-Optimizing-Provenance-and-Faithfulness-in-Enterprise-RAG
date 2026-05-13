"""
ask_graph.py — Interactive CLI for Graph RAG.
Ask questions and get answers with provenance from the Neo4j knowledge graph.

Usage:
    python ask_graph.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from src.graph_rag.pipeline import GraphRAGPipeline
from src.validation.ragas_evaluator import evaluate_answer, format_ragas_scores
from src.validation.citation_validator import validate_citations, format_validation_results


def print_result(result) -> None:
    print("\n" + "=" * 60)
    print("ANSWER")
    print("=" * 60)
    print(result.answer)

    print("\n" + "-" * 60)
    print(f"KEYWORDS SEARCHED: {', '.join(result.keywords)}")
    print("-" * 60)

    if result.sources:
        print(f"\nSOURCES ({len(result.sources)} retrieved from knowledge graph)\n")
        for src in result.sources:
            print(f"  [Source {src['source_num']}]")
            print(f"    Entity   : {src['entity']} ({src['type']})")
            print(f"    Document : {src['doc_name']}")
            print(f"    Page     : {src['page_number']}")
            print(f"    Section  : {src['section']}")
            if src["text_span"]:
                print(f"    Text     : \"{src['text_span'][:120]}\"")
            if src["relationships"]:
                print(f"    Graph connections ({len(src['relationships'])}):")
                for rel in src["relationships"][:3]:
                    print(f"      → [{rel['relation']}] {rel['other_entity']}")
            print()
    else:
        print("\nNo sources found in knowledge graph.")
    print("=" * 60)


def main() -> None:
    print("=" * 60)
    print("  Graph RAG — Faculty Handbook (Neo4j)")
    print("  Type 'quit' to exit")
    print("=" * 60)

    pipeline = GraphRAGPipeline(top_k=5)

    try:
        while True:
            print()
            question = input("Your question: ").strip()

            if not question:
                continue
            if question.lower() in ("quit", "exit", "q"):
                break

            print("\nSearching knowledge graph...")
            result = pipeline.query(question)
            print_result(result)

            # ── Citation validation ───────────────────────────────────────────
            print("Running citation validation...")
            val_sources = [
                {"source_num": src["source_num"], "text": src.get("text_span", ""), "doc_name": src.get("doc_name", ""), "page_number": src.get("page_number", "")}
                for src in result.sources
            ]
            val_results = validate_citations(result.answer, val_sources)
            print(format_validation_results(val_results))

            # ── RAGAS evaluation ──────────────────────────────────────────────
            print("\nRunning RAGAS evaluation...")
            context_texts = [src["text_span"] for src in result.sources if src.get("text_span")]
            ragas_scores = evaluate_answer(question, result.answer, context_texts)
            print(format_ragas_scores(ragas_scores))
            print()

    except KeyboardInterrupt:
        print("\n\nExiting...")
    finally:
        pipeline.close()


if __name__ == "__main__":
    main()
