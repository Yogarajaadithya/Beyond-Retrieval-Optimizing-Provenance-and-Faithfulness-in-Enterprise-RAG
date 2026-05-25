"""
ask.py

Interactive CLI — ask questions to the Faculty Handbook using Normal RAG.
Retrieves top sources, sends to GPT-5.4, returns answer with citations.

Run:
    python ask.py
"""

import os
from openai import AzureOpenAI
from dotenv import load_dotenv
from src.normal_rag.pipeline import NormalRAGPipeline
from src.validation.ragas_evaluator import evaluate_answer, format_ragas_scores
from src.validation.citation_validator import validate_citations, format_validation_results

load_dotenv()

# ---------------------------------------------------------------------------
# LLM client
# ---------------------------------------------------------------------------

llm = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
)
DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are a helpful assistant answering questions about the University of Michigan Faculty Handbook.

You will be given a question and a list of relevant source excerpts from the handbook.
Each source is labelled [Source 1], [Source 2], etc. and includes the page number and section.

Instructions:
- Answer the question clearly and accurately using ONLY the provided sources.
- Cite sources inline using [Source N] notation after every claim.
- If the answer spans multiple sources, cite each one where relevant.
- If the sources do not contain enough information to answer, say "I don't have enough information in the provided sources to answer this question."
- Be concise but complete.
"""

def build_context(sources) -> str:
    parts = []
    for i, src in enumerate(sources, 1):
        parts.append(
            f"[Source {i}]\n"
            f"Document: {src.doc_name}\n"
            f"Page: {src.page_number} | Section: {src.section}\n"
            f"Characters: {src.char_start}-{src.char_end}\n"
            f"Text: {src.text}\n"
        )
    return "\n---\n".join(parts)


def ask(pipeline: NormalRAGPipeline, query: str) -> None:
    print(f"\n🔍 Retrieving sources...")
    result = pipeline.retrieve(query, top_k=5)

    print(f"✅ Found {len(result.sources)} sources "
          f"(total: {result.latency_total_ms:.0f}ms | "
          f"embed: {result.latency_embed_ms:.0f}ms | "
          f"dense: {result.latency_dense_ms:.0f}ms | "
          f"rerank: {result.latency_rerank_ms:.0f}ms)\n")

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
        print(f"\n[Source {i}] {src.doc_name} | Page {src.page_number} | {src.section}")
        print(f"  Chars: {src.char_start}-{src.char_end}")
        boost = getattr(src, "title_boost", 0)
        final = getattr(src, "final_score", src.rerank_score)
        boost_str = f" + {boost:.1f} title boost" if boost > 0 else ""
        print(f"  Score: {final:.4f} (rerank: {src.rerank_score:.4f}{boost_str})")
        print(f"  Preview: {src.text[:120]}...")
    print()

    # ── Citation validation ───────────────────────────────────────────────────
    print("Running citation validation...")
    val_sources = [
        {"source_num": i, "text": src.text, "doc_name": src.doc_name, "page_number": src.page_number}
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


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 70)
    print("  Faculty Handbook — Normal RAG Q&A")
    print("  Type your question and press Enter. Type 'quit' to exit.")
    print("=" * 70)

    print("\nInitializing pipeline (loading models)...")
    pipeline = NormalRAGPipeline(
        use_bm25=True,
        use_fusion=True,
        use_reranker=True,
        candidate_k=10,
        final_top_k=5,
    )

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
