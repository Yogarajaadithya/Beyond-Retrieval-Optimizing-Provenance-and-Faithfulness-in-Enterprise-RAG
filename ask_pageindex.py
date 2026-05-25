"""
ask_pageindex.py

Interactive CLI — ask questions using the PageIndex RAG pipeline.
Retrieves relevant sections via LLM tree search, then generates an answer
with GPT-5.4 and inline [Source N] citations.

Run:
    python ask_pageindex.py
"""

import os
from openai import AzureOpenAI
from dotenv import load_dotenv
from src.pageindex_rag.pipeline import PageIndexPipeline
from src.validation.ragas_evaluator import evaluate_answer, format_ragas_scores
from src.validation.citation_validator import validate_citations, format_validation_results

load_dotenv()

llm = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
)
DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

SYSTEM_PROMPT = """You are a helpful assistant answering questions about the University of Michigan Faculty Handbook.

You will be given a question and a list of relevant source excerpts from the handbook.
Each source is labelled [Source 1], [Source 2], etc. and includes the section title and page numbers.

Instructions:
- Answer the question clearly and accurately using ONLY the provided sources.
- Cite sources inline using [Source N] notation after every claim.
- If the answer spans multiple sources, cite each one where relevant.
- If the sources do not contain enough information, say "I don't have enough information in the provided sources to answer this question."
- Be concise but complete.
"""


def build_context(sources) -> str:
    parts = []
    for i, src in enumerate(sources, 1):
        parts.append(
            f"[Source {i}]\n"
            f"Document: {src.doc_name}\n"
            f"Section: {src.section}\n"
            f"Pages: {src.start_page}-{src.end_page}\n"
            f"Text: {src.text}\n"
        )
    return "\n---\n".join(parts)


def ask(pipeline: PageIndexPipeline, query: str) -> None:
    print(f"\n🔍 Searching tree...")
    result = pipeline.retrieve(query, top_k=1)

    print(f"✅ Found {len(result.sources)} sources (tree search: {result.latency_tree_ms:.0f}ms)\n")

    if not result.sources:
        print("No relevant sections found in the document tree.")
        return

    context = build_context(result.sources)
    user_message = f"Question: {query}\n\nSources:\n{context}"

    print("💬 Generating answer...\n")
    response = llm.chat.completions.create(
        model=DEPLOYMENT,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        temperature=0.0,
    )

    answer = response.choices[0].message.content

    print("=" * 70)
    print("ANSWER")
    print("=" * 70)
    print(answer)

    print("\n" + "=" * 70)
    print("SOURCES")
    print("=" * 70)
    for i, src in enumerate(result.sources, 1):
        print(f"\n[Source {i}] {src.doc_name} | Pages {src.start_page}-{src.end_page} | {src.section}")
        print(f"  Node ID: {src.node_id}")
        print(f"  Preview: {src.text[:150]}...")
    print()

    # ── Citation validation ───────────────────────────────────────────────────
    print("Running citation validation...")
    val_sources = [
        {"source_num": i, "text": src.text, "doc_name": src.doc_name, "page_number": src.start_page}
        for i, src in enumerate(result.sources, 1)
    ]
    val_results = validate_citations(answer, val_sources)
    print(format_validation_results(val_results))

    # ── RAGAS evaluation ──────────────────────────────────────────────────────
    print("\nRunning RAGAS evaluation...")
    context_texts = [src.text for src in result.sources]
    ragas_scores = evaluate_answer(query, answer, context_texts)
    print(format_ragas_scores(ragas_scores))
    print()


if __name__ == "__main__":
    print("=" * 70)
    print("  Faculty Handbook — PageIndex RAG Q&A")
    print("  Type your question and press Enter. Type 'quit' to exit.")
    print("=" * 70)

    print("\nInitializing PageIndex pipeline...")
    pipeline = PageIndexPipeline()

    while True:
        print()
        try:
            query = input("❓ Your question: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not query:
            continue
        if query.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break

        ask(pipeline, query)
