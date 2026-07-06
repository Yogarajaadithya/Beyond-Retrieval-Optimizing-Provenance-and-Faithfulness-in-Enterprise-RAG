"""Phase 2 smoke test — confirm all 3 retrieval modes work end-to-end on corpus 2
(Nestlé) before investing in a full test set. Uses a handful of questions that
should be answerable from the Nestlé policy docs.

Corpus-2 targeting:
  - Normal RAG : QDRANT_COLLECTION=nestle_corpus2  (set before import)
  - Graph RAG  : NEO4J_DATABASE=corpus2            (set before import)
  - PageIndex  : tree_dir=data/pageindex_corpus2, docs_root=data/document2
"""
import os
# MUST set before importing pipelines — load_dotenv(override=False) then keeps these.
os.environ["QDRANT_COLLECTION"] = "nestle_corpus2"
os.environ["NEO4J_DATABASE"] = "corpus2"

from src.evaluation.experiment_manager import SHARED_PROMPT, generate  # shared generator
from openai import AzureOpenAI
from dotenv import load_dotenv
load_dotenv()

QUESTIONS = [
    "What does Nestlé's Code of Business Conduct say about conflicts of interest?",
    "What is Nestlé's position on child labour in its supply chain?",
    "Who does the Nestlé Human Rights Policy apply to?",
    "What does Nestlé's anti-bribery guidance say about facilitation payments?",
    "What is a question with no answer in these documents — e.g. what is Nestlé's share price today?",
]

llm = AzureOpenAI(api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                   api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                   azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
                   timeout=90, max_retries=2)
dep = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")


def ctx_normal(pipe, q):
    res = pipe.retrieve(q, top_k=5)
    ctx = "\n---\n".join(
        f"[Source {i}]\nDocument: {s.doc_name}\nPage: {s.page_number} | Section: {s.section}\nText: {s.text}\n"
        for i, s in enumerate(res.sources, 1))
    src = [(s.doc_name, s.page_number) for s in res.sources[:3]]
    return ctx, src


def ctx_graph(pipe, q):
    ret = pipe.retrieve(q)
    ctx = "\n---\n".join(
        f"[Source {i}]\nDocument: {s.doc_name}\nPage: {s.page_number} | Section: {s.section}\nText: {s.text_span}\n"
        for i, s in enumerate(ret.sources, 1))
    src = [(s.doc_name, s.page_number) for s in ret.sources[:3]]
    return ctx, src


def ctx_pageindex(pipe, q):
    res = pipe.retrieve(q, top_k=5)
    ctx = "\n---\n".join(
        f"[Source {i}]\nDocument: {s.doc_name}\nSection: {s.section}\nPages: {s.start_page}-{s.end_page}\nText: {s.text}\n"
        for i, s in enumerate(res.sources, 1))
    src = [(s.doc_name, s.start_page) for s in res.sources[:3]]
    return ctx, src


def main():
    print("Loading pipelines pointed at corpus 2...")
    from src.normal_rag.pipeline import NormalRAGPipeline
    from src.graph_rag.graph_retriever import GraphRetriever
    from src.pageindex_rag.pipeline import PageIndexPipeline

    normal = NormalRAGPipeline(use_dense=True, use_bm25=True, use_fusion=True, use_reranker=True)
    graph = GraphRetriever()
    pageindex = PageIndexPipeline(tree_dir="data/pageindex_corpus2", docs_root="data/document2")

    modes = [("Normal", normal, ctx_normal), ("Graph", graph, ctx_graph), ("PageIndex", pageindex, ctx_pageindex)]

    for qi, q in enumerate(QUESTIONS, 1):
        print(f"\n{'#'*90}\nQ{qi}: {q}\n{'#'*90}")
        for name, pipe, ctxfn in modes:
            try:
                ctx, src = ctxfn(pipe, q)
                ans, pt, ct = generate(llm, dep, q, ctx)
                print(f"\n--- {name} ---  (top sources: {src})")
                print(ans[:600] + ("..." if len(ans) > 600 else ""))
            except Exception as e:
                print(f"\n--- {name} ---  ERROR {type(e).__name__}: {str(e)[:160]}")

    try:
        graph.close()
    except Exception:
        pass


if __name__ == "__main__":
    main()
