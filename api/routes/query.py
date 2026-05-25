"""
query.py — POST /query and GET /evaluate/{query_id}

POST /query  — fast path: retrieval + answer generation only (~30s)
               fires background task for RAGAS + citation validation
               returns query_id for polling

GET /evaluate/{query_id} — poll for evaluation results
               returns { status: "pending" | "done" | "error", ... }
"""

import time
import uuid
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from fastapi import APIRouter, HTTPException, BackgroundTasks
from openai import AzureOpenAI
from dotenv import load_dotenv

from api.schemas import (
    QueryRequest, QueryResponse, EvaluationResponse,
    SourceItem, CitationGrade, RagasScores, QueryMetrics,
)
from src.validation.citation_validator import validate_citations
from src.validation.ragas_evaluator import evaluate_answer

load_dotenv()

router = APIRouter()

# ── Shared LLM client ─────────────────────────────────────────────────────────
llm = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
)
DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

SYSTEM_PROMPT = """You are a helpful assistant answering questions about the University of Michigan Faculty Handbook.

You will be given a question and a list of relevant source excerpts from the handbook.
Each source is labelled [Source 1], [Source 2], etc. and includes the page number and section.

Instructions:
- Answer the question clearly and accurately using ONLY the provided sources.
- Cite sources inline using [Source N] notation after every claim.
- If the answer spans multiple sources, cite each one where relevant.
- If the sources do not contain enough information, say "I don't have enough information in the provided sources to answer this question."
- Be concise but complete.
"""

# ── Token / cost tracker ─────────────────────────────────────────────────────
# GPT pricing ($/1K tokens) — update when model changes
_COST_INPUT_PER_1K  = 0.005   # gpt-5.4 input
_COST_OUTPUT_PER_1K = 0.015   # gpt-5.4 output

class _Tracker:
    """Accumulates LLM usage across multiple calls in a single query."""
    def __init__(self):
        self.llm_calls        = 0
        self.prompt_tokens    = 0
        self.completion_tokens = 0

    def record(self, usage) -> None:
        """Pass the usage object from an OpenAI completion response."""
        if usage is None:
            return
        self.llm_calls        += 1
        self.prompt_tokens    += getattr(usage, "prompt_tokens", 0) or 0
        self.completion_tokens += getattr(usage, "completion_tokens", 0) or 0

    def to_metrics(self, latency_ms: float) -> "QueryMetrics":
        total = self.prompt_tokens + self.completion_tokens
        cost  = (self.prompt_tokens / 1000 * _COST_INPUT_PER_1K +
                 self.completion_tokens / 1000 * _COST_OUTPUT_PER_1K)
        return QueryMetrics(
            latency_ms=round(latency_ms, 1),
            llm_calls=self.llm_calls,
            prompt_tokens=self.prompt_tokens,
            completion_tokens=self.completion_tokens,
            total_tokens=total,
            estimated_cost_usd=round(cost, 6),
        )


# ── In-memory evaluation store ────────────────────────────────────────────────
# { query_id: { "status": "pending"|"done"|"error", "citation_grades": [...], "ragas_scores": {...}, "error": str } }
_eval_store: dict[str, dict] = {}

# ── Lazy-loaded pipelines ─────────────────────────────────────────────────────
_normal_pipeline = None
_graph_pipeline = None
_pageindex_pipeline = None


def _get_normal_pipeline():
    global _normal_pipeline
    if _normal_pipeline is None:
        from src.normal_rag.pipeline import NormalRAGPipeline
        _normal_pipeline = NormalRAGPipeline(
            use_bm25=True, use_fusion=True, use_reranker=True,
            candidate_k=10, final_top_k=5,
        )
    return _normal_pipeline


def _get_graph_pipeline():
    global _graph_pipeline
    if _graph_pipeline is None:
        from src.graph_rag.pipeline import GraphRAGPipeline
        _graph_pipeline = GraphRAGPipeline(top_k=5)
    return _graph_pipeline


def _get_pageindex_pipeline():
    global _pageindex_pipeline
    if _pageindex_pipeline is None:
        from src.pageindex_rag.pipeline import PageIndexPipeline
        _pageindex_pipeline = PageIndexPipeline()
    return _pageindex_pipeline


# ── Context builder ───────────────────────────────────────────────────────────

def _build_context(sources: list[SourceItem]) -> str:
    parts = []
    for src in sources:
        parts.append(
            f"[Source {src.source_num}]\n"
            f"Document: {src.doc_name}\n"
            f"Page: {src.page_number} | Section: {src.section}\n"
            f"Text: {src.text}\n"
        )
    return "\n---\n".join(parts)


# ── Mode handlers ─────────────────────────────────────────────────────────────

def _run_normal(question: str, top_k: int, tracker: _Tracker) -> tuple[str, list[SourceItem]]:
    pipeline = _get_normal_pipeline()
    result = pipeline.retrieve(question, top_k=top_k)
    sources = [
        SourceItem(
            source_num=i,
            doc_name=src.doc_name,
            page_number=src.page_number,
            section=src.section,
            text=src.text,
        )
        for i, src in enumerate(result.sources, 1)
    ]
    context = _build_context(sources)
    response = llm.chat.completions.create(
        model=DEPLOYMENT,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Question: {question}\n\nSources:\n{context}"},
        ],
        temperature=0.0,
    )
    tracker.record(response.usage)
    return response.choices[0].message.content, sources


def _run_graph(question: str, top_k: int, tracker: _Tracker) -> tuple[str, list[SourceItem]]:
    pipeline = _get_graph_pipeline()
    result = pipeline.query(question)
    # Graph pipeline manages its own LLM calls internally — count 1 call for the answer
    tracker.llm_calls += getattr(result, "llm_calls", 1)
    tracker.prompt_tokens     += getattr(result, "prompt_tokens", 0)
    tracker.completion_tokens += getattr(result, "completion_tokens", 0)
    sources = [
        SourceItem(
            source_num=src["source_num"],
            doc_name=src.get("doc_name", "Faculty Handbook"),
            page_number=src.get("page_number", 0),
            section=src.get("section", ""),
            text=src.get("text_span", ""),
        )
        for src in result.sources
    ]
    return result.answer, sources


def _run_pageindex(question: str, top_k: int, tracker: _Tracker) -> tuple[str, list[SourceItem]]:
    pipeline = _get_pageindex_pipeline()
    result = pipeline.retrieve(question, top_k=top_k)
    # PageIndex manages its own LLM calls — expose them if available
    tracker.llm_calls += getattr(result, "llm_calls", 1)
    tracker.prompt_tokens     += getattr(result, "prompt_tokens", 0)
    tracker.completion_tokens += getattr(result, "completion_tokens", 0)
    sources = [
        SourceItem(
            source_num=i,
            doc_name=src.doc_name,
            page_number=src.start_page,
            section=src.section,
            text=src.text,
        )
        for i, src in enumerate(result.sources, 1)
    ]
    context = _build_context(sources)
    response = llm.chat.completions.create(
        model=DEPLOYMENT,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Question: {question}\n\nSources:\n{context}"},
        ],
        temperature=0.0,
    )
    tracker.record(response.usage)
    return response.choices[0].message.content, sources


# ── Background evaluation task ────────────────────────────────────────────────

def _run_evaluation(query_id: str, question: str, answer: str, sources: list[SourceItem]):
    """Runs citation validation + RAGAS in the background. Stores result in _eval_store."""
    try:
        # Citation validation
        val_sources = [
            {"source_num": s.source_num, "text": s.text, "doc_name": s.doc_name, "page_number": s.page_number}
            for s in sources
        ]
        try:
            raw_grades = validate_citations(answer, val_sources)
            citation_grades = [
                {
                    "claim": g.get("claim", ""),
                    "source_num": g.get("source_num", 0),
                    "grade": g.get("grade", "RED"),
                    "reason": g.get("reason", ""),
                }
                for g in raw_grades
            ]
        except Exception as e:
            print(f"[Eval {query_id}] Citation validation error: {e}")
            citation_grades = []

        # RAGAS scores
        try:
            context_texts = [s.text for s in sources]
            raw_ragas = evaluate_answer(question, answer, context_texts)
            ragas_scores = {
                "faithfulness": raw_ragas.get("faithfulness", 0.0),
                "answer_relevancy": raw_ragas.get("answer_relevancy", 0.0),
            }
        except Exception as e:
            print(f"[Eval {query_id}] RAGAS error: {e}")
            ragas_scores = {"faithfulness": 0.0, "answer_relevancy": 0.0}

        _eval_store[query_id] = {
            "status": "done",
            "citation_grades": citation_grades,
            "ragas_scores": ragas_scores,
        }
        print(f"[Eval {query_id}] Done.")

    except Exception as e:
        print(f"[Eval {query_id}] Unexpected error: {e}")
        _eval_store[query_id] = {
            "status": "error",
            "citation_grades": [],
            "ragas_scores": {"faithfulness": 0.0, "answer_relevancy": 0.0},
            "error": str(e),
        }


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post("/query", response_model=QueryResponse)
def query(request: QueryRequest, background_tasks: BackgroundTasks):
    """
    Fast path: retrieval + answer generation.
    Fires background evaluation (RAGAS + citation validation) and returns immediately.
    """
    start = time.time()
    query_id = str(uuid.uuid4())

    tracker = _Tracker()

    try:
        if request.mode == "normal":
            answer, sources = _run_normal(request.question, request.top_k, tracker)
        elif request.mode == "graph":
            answer, sources = _run_graph(request.question, request.top_k, tracker)
        elif request.mode == "pageindex":
            answer, sources = _run_pageindex(request.question, request.top_k, tracker)
        else:
            raise HTTPException(status_code=400, detail=f"Unknown mode: {request.mode}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    latency_ms = (time.time() - start) * 1000
    metrics    = tracker.to_metrics(latency_ms)

    # Register as pending before firing background task
    _eval_store[query_id] = {"status": "pending"}

    background_tasks.add_task(
        _run_evaluation, query_id, request.question, answer, sources
    )

    return QueryResponse(
        query_id=query_id,
        question=request.question,
        mode=request.mode,
        answer=answer,
        sources=sources,
        latency_ms=round(latency_ms, 1),
        metrics=metrics,
    )


@router.get("/evaluate/{query_id}", response_model=EvaluationResponse)
def get_evaluation(query_id: str):
    """
    Poll for evaluation results for a given query_id.
    Returns { status: 'pending' } while running, { status: 'done', ... } when complete.
    """
    result = _eval_store.get(query_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"No evaluation found for query_id: {query_id}")

    if result["status"] == "pending":
        return EvaluationResponse(query_id=query_id, status="pending")

    if result["status"] == "error":
        return EvaluationResponse(
            query_id=query_id,
            status="error",
            error=result.get("error", "Unknown error"),
        )

    grades = [CitationGrade(**g) for g in result["citation_grades"]]
    scores = RagasScores(**result["ragas_scores"])

    return EvaluationResponse(
        query_id=query_id,
        status="done",
        citation_grades=grades,
        ragas_scores=scores,
    )
