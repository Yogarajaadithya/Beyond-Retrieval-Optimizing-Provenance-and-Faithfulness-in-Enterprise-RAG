"""
schemas.py — Pydantic request/response models for the FastAPI backend.
"""

from pydantic import BaseModel
from typing import Literal


# ── Request ───────────────────────────────────────────────────────────────────

class QueryRequest(BaseModel):
    question: str
    mode: Literal["normal", "graph", "pageindex"]
    top_k: int = 5
    corpus: Literal["corpus1", "corpus2"] = "corpus1"


# ── Response building blocks ──────────────────────────────────────────────────

class SourceItem(BaseModel):
    source_num: int
    doc_name: str
    page_number: int | str
    section: str
    text: str

class CitationGrade(BaseModel):
    claim: str
    source_num: int | str
    grade: Literal["GREEN", "YELLOW", "RED"]
    reason: str

class RagasScores(BaseModel):
    faithfulness: float
    answer_relevancy: float
    context_precision: float | None = None


# ── Metrics ───────────────────────────────────────────────────────────────────

class QueryMetrics(BaseModel):
    latency_ms: float
    llm_calls: int              # number of LLM API calls made
    prompt_tokens: int          # total input tokens across all LLM calls
    completion_tokens: int      # total output tokens across all LLM calls
    total_tokens: int
    estimated_cost_usd: float   # rough estimate based on gpt pricing


# ── Full response ─────────────────────────────────────────────────────────────

class QueryResponse(BaseModel):
    query_id: str
    question: str
    mode: str
    answer: str
    sources: list[SourceItem]
    latency_ms: float
    metrics: QueryMetrics


# ── Evaluation response (async, polled separately) ────────────────────────────

class EvaluationResponse(BaseModel):
    query_id: str
    status: Literal["pending", "done", "error"]
    citation_grades: list[CitationGrade] = []
    ragas_scores: RagasScores | None = None
    error: str | None = None
