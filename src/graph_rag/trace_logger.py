"""
trace_logger.py — Pillar 9 observability for Graph RAG.

When the env var GRAPH_RAG_TRACE=1 is set, the pipeline calls write_trace()
after every query, producing a JSON file in logs/graph_rag/<timestamp>_<slug>.json
that captures the full per-pillar retrieval trace plus answer-stage validation.

Addresses the professor's specific requirement (see CLAUDE.md):
  "Logging — what the model did, the steps, how it arrived at conclusion"

Trace contents:
    - query, timestamp
    - keywords (post-extraction, post-acronym-1.5)
    - chunk_direct_tags + chunk_direct_top  (Pillar 5.3)
    - bm25_top                              (Pillar 1)
    - ppr_seeds + ppr_top                   (Pillar 4)
    - rrf_top                               (RRF fusion)
    - final_sources                         (post-diversification top-K)
    - timings_ms                            (per-phase wall-clock)
    - answer                                (full LLM response)
    - answer_validation                     (citation parse + coverage)
    - tokens                                (prompt + completion counts)
"""

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

LOGS_DIR = Path("logs/graph_rag")
CITATION_PATTERN = re.compile(r"\[Source\s*(\d+)\]", re.IGNORECASE)


def _slug(text: str, max_len: int = 60) -> str:
    """Filename-safe slug from a query for the trace JSON filename."""
    safe = re.sub(r"[^A-Za-z0-9]+", "-", text.strip().lower())
    return safe[:max_len].strip("-") or "query"


def validate_answer_citations(answer: str, sources: list[dict]) -> dict:
    """
    Parse `[Source N]` citations out of the LLM answer and check that each
    refers to a source that was actually retrieved.

    Returns:
        {
          "citations_count":          int — number of [Source N] markers in answer
          "unique_sources_cited":     list[int] — unique N values cited
          "n_unique_cited":           int
          "all_citations_valid":      bool — every N is in 1..len(sources)
          "invalid_citations":        list[int] — N values that exceed the source list
          "uncited_sources":          list[int] — retrieved sources never referenced
          "citation_coverage":        float — n_unique_cited / max(1, len(sources))
        }

    "Coverage" is a soft signal — a good answer doesn't need to cite every
    retrieved source, but very low coverage on a multi-source question
    suggests retrieval over-fetched or the LLM ignored evidence.
    """
    if not answer:
        return {
            "citations_count":      0,
            "unique_sources_cited": [],
            "n_unique_cited":       0,
            "all_citations_valid":  True,
            "invalid_citations":    [],
            "uncited_sources":      list(range(1, len(sources) + 1)),
            "citation_coverage":    0.0,
        }

    citations = [int(m.group(1)) for m in CITATION_PATTERN.finditer(answer)]
    unique = sorted(set(citations))
    n_sources = len(sources)
    invalid = [n for n in unique if n < 1 or n > n_sources]
    uncited = sorted(set(range(1, n_sources + 1)) - set(unique)) if n_sources else []
    coverage = (len(unique) / n_sources) if n_sources else 0.0

    return {
        "citations_count":      len(citations),
        "unique_sources_cited": unique,
        "n_unique_cited":       len(unique),
        "all_citations_valid":  len(invalid) == 0,
        "invalid_citations":    invalid,
        "uncited_sources":      uncited,
        "citation_coverage":    round(coverage, 3),
    }


def write_trace(
    query: str,
    answer: str,
    retrieval_trace: dict,
    sources: list[dict],
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    llm_calls: int = 0,
    extra: dict | None = None,
) -> Path:
    """
    Serialize a complete per-query trace to JSON.

    The retrieval_trace argument is the dict that
    GraphRetriever.retrieve() populated on the returned
    GraphRetrievalResult.trace field. Mostly opaque to this function —
    we just append the answer + validation + token usage.

    Returns the path to the written file.
    """
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = f"{ts}_{_slug(query)}.json"
    path = LOGS_DIR / fname

    record = {
        "query":              query,
        "timestamp":          datetime.now().isoformat(),
        "retrieval":          retrieval_trace,
        "answer":             answer,
        "answer_validation":  validate_answer_citations(answer, sources),
        "sources":            [
            {
                "source_num":  s.get("source_num"),
                "entity":      s.get("entity"),
                "doc_name":    s.get("doc_name"),
                "page_number": s.get("page_number"),
                "section":     s.get("section"),
            }
            for s in sources
        ],
        "tokens": {
            "prompt":     prompt_tokens,
            "completion": completion_tokens,
            "llm_calls":  llm_calls,
        },
    }
    if extra:
        record["extra"] = extra

    path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return path
