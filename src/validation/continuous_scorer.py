"""
continuous_scorer.py — Per-citation faithfulness scoring on a 0–1 continuous
scale, complementary to the discrete GREEN / YELLOW / RED classes from
citation_validator.py.

Purpose: directly answer the examiner question *"Why three classes and not a
continuous score?"* by providing a side-by-side measurement. Both the discrete
and continuous scores are derived from independent LLM-as-judge calls so they
are statistically independent (not just bin-derived) — letting the thesis
report a measured correlation between the two scales rather than a trivial
deterministic mapping.

Interface mirrors citation_validator.validate_citations() for ergonomic parity.

Rubric (in the system prompt):
    1.0       — claim is fully and directly stated by the cited source
    0.75–0.99 — claim is directly inferable with minor paraphrasing
    0.50–0.74 — claim is partially supported (some scope change or extra detail)
    0.25–0.49 — claim is loosely related but with significant scope shift
                or unsupported additions
    0.00–0.24 — claim is unsupported or contradicted by the cited source
"""

import os
import json
import re
from typing import Any

from openai import AzureOpenAI
from dotenv import load_dotenv

load_dotenv()

client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
)
DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")


# ── Prompt ────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are a citation faithfulness judge for a RAG (Retrieval-Augmented Generation) system.

Your job:
1. Read a generated answer that contains inline citations like [Source 1], [Source 2], etc.
2. Read the actual source texts those citations refer to.
3. For every factual claim in the answer that has a citation, extract the claim and assign it a continuous faithfulness score in [0.0, 1.0].

Scoring rubric:
- 1.00         : The claim is fully and directly stated by the cited source. Near-verbatim or unambiguous restatement.
- 0.75 – 0.99  : The claim is directly inferable from the cited source with minor paraphrasing or rewording. No scope change.
- 0.50 – 0.74  : The claim is partially supported. Some scope change (e.g., the source says "US" but the claim says "world"), or extra detail added beyond the source.
- 0.25 – 0.49  : The claim is loosely related to the source — same topic, but the source does not actually support the specific assertion. Significant unsupported detail.
- 0.00 – 0.24  : The claim is unsupported or contradicted by the cited source.

Return ONLY a JSON array. No explanation outside the JSON, no markdown fences, just the raw array.
Each object must have: claim, source_num (integer), score (float in [0.0, 1.0]), reason (one sentence justifying the score).
"""

USER_PROMPT_TEMPLATE = """ANSWER:
{answer}

SOURCES:
{sources_block}

Extract every cited claim from the answer and score each one using the rubric.
Return JSON array: [{{"claim": "...", "source_num": 1, "score": 0.85, "reason": "..."}}]
"""


# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_sources_block(sources: list[dict[str, Any]]) -> str:
    """Format source texts for the prompt."""
    parts = []
    for src in sources:
        num = src.get("source_num", src.get("num", "?"))
        text = src.get("text", src.get("text_span", "")).strip()
        doc = src.get("doc_name", "")
        page = src.get("page_number", "")
        parts.append(f"[Source {num}] (Doc: {doc}, Page: {page})\n{text}")
    return "\n\n".join(parts)


def _parse_response(raw: str) -> list[dict]:
    """Robustly parse the JSON array from GPT response."""
    raw = re.sub(r"^```(?:json)?\s*", "", raw.strip())
    raw = re.sub(r"\s*```$", "", raw)

    match = re.search(r"\[.*\]", raw, re.DOTALL)
    if not match:
        return []

    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return []


def _clamp01(x: Any) -> float:
    """Coerce x to a float clamped to [0.0, 1.0]. Returns 0.0 on parse failure."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return 0.0
    if v < 0.0:
        return 0.0
    if v > 1.0:
        return 1.0
    return v


# ── Main function ─────────────────────────────────────────────────────────────

def score_citations(
    answer: str,
    sources: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Extract and score every cited claim in the answer on a continuous 0–1 scale.

    Args:
        answer  : The full generated answer text with [Source N] citations.
        sources : List of source dicts, each with keys:
                  source_num (or num), text (or text_span), doc_name, page_number.

    Returns:
        List of dicts: {claim, source_num, score, reason}
        Score is a float clamped to [0.0, 1.0].
        Returns empty list if no citations found or on LLM error.
    """
    if not re.search(r"\[Source \d+\]", answer):
        return []

    sources_block = _build_sources_block(sources)
    prompt = USER_PROMPT_TEMPLATE.format(
        answer=answer,
        sources_block=sources_block,
    )

    try:
        response = client.chat.completions.create(
            model=DEPLOYMENT,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": prompt},
            ],
            temperature=0,
            max_completion_tokens=1500,
        )
        raw = response.choices[0].message.content.strip()
        results = _parse_response(raw)

        # Normalise scores
        for item in results:
            item["score"] = _clamp01(item.get("score"))

        return results

    except Exception as e:
        print(f"  [CONTINUOUS SCORER ERROR] {e}")
        return []


# ── Aggregate + correlation helpers ───────────────────────────────────────────

def aggregate_score(results: list[dict[str, Any]]) -> dict[str, float]:
    """
    Aggregate per-claim continuous scores into one answer-level summary.

    Returns:
        {
          mean:        arithmetic mean of all per-claim scores (0.0 if empty)
          min:         lowest per-claim score
          max:         highest per-claim score
          n_claims:    total number of cited claims scored
        }
    """
    if not results:
        return {"mean": 0.0, "min": 0.0, "max": 0.0, "n_claims": 0}
    scores = [_clamp01(r.get("score")) for r in results]
    return {
        "mean":     round(sum(scores) / len(scores), 4),
        "min":      round(min(scores), 4),
        "max":      round(max(scores), 4),
        "n_claims": len(scores),
    }


def correlate_with_discrete(
    continuous_results: list[dict[str, Any]],
    discrete_results:   list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Compute correlation between continuous (0–1) and discrete (GREEN/YELLOW/RED)
    judgements over the SAME (claim, source_num) pairs.

    Pearson correlation between continuous score and ordinal grade
    (RED=0.0, YELLOW=0.5, GREEN=1.0). Useful for the thesis's
    *"Why 3 classes not continuous?"* section — high correlation means the
    discrete classes capture the same signal; low correlation flags edge cases
    worth highlighting.

    Returns:
        {
          n_pairs:     number of (claim, source_num) pairs matched across both
          pearson_r:   Pearson correlation coefficient ([-1, 1]); None if too few pairs
          mean_diff:   mean(continuous_score - discrete_score) — bias indicator
          per_grade:   {GREEN: mean_cont, YELLOW: mean_cont, RED: mean_cont}
        }
    """
    # Index discrete by (claim, source_num); first-occurrence wins
    DISCRETE_TO_FLOAT = {"GREEN": 1.0, "YELLOW": 0.5, "RED": 0.0}
    discrete_index: dict[tuple[str, int], str] = {}
    for d in discrete_results:
        key = (str(d.get("claim", "")).strip(), int(d.get("source_num", -1)))
        if key not in discrete_index:
            discrete_index[key] = d.get("grade", "RED")

    pairs: list[tuple[float, float, str]] = []  # (continuous, discrete_float, grade)
    for c in continuous_results:
        key = (str(c.get("claim", "")).strip(), int(c.get("source_num", -1)))
        grade = discrete_index.get(key)
        if grade is None:
            continue
        pairs.append((_clamp01(c.get("score")), DISCRETE_TO_FLOAT[grade], grade))

    n = len(pairs)
    if n < 2:
        return {
            "n_pairs":   n,
            "pearson_r": None,
            "mean_diff": None,
            "per_grade": {},
        }

    cont_vals = [p[0] for p in pairs]
    disc_vals = [p[1] for p in pairs]

    mean_c = sum(cont_vals) / n
    mean_d = sum(disc_vals) / n
    cov    = sum((c - mean_c) * (d - mean_d) for c, d in zip(cont_vals, disc_vals)) / n
    var_c  = sum((c - mean_c) ** 2 for c in cont_vals) / n
    var_d  = sum((d - mean_d) ** 2 for d in disc_vals) / n
    denom  = (var_c * var_d) ** 0.5
    pearson_r = (cov / denom) if denom > 0 else None

    per_grade: dict[str, float] = {}
    for label in ("GREEN", "YELLOW", "RED"):
        bucket = [p[0] for p in pairs if p[2] == label]
        if bucket:
            per_grade[label] = round(sum(bucket) / len(bucket), 4)

    return {
        "n_pairs":   n,
        "pearson_r": round(pearson_r, 4) if pearson_r is not None else None,
        "mean_diff": round(sum(c - d for c, d in zip(cont_vals, disc_vals)) / n, 4),
        "per_grade": per_grade,
    }


# ── Display ───────────────────────────────────────────────────────────────────

def format_continuous_scores(results: list[dict[str, Any]]) -> str:
    """Pretty-print continuous citation scores for CLI display."""
    if not results:
        return "  (no cited claims to score)"
    lines = []
    for r in results:
        score = r.get("score", 0.0)
        claim = (r.get("claim") or "").strip()
        src   = r.get("source_num", "?")
        reason = (r.get("reason") or "").strip()
        lines.append(f"  [{score:.2f}] [Source {src}] {claim}")
        if reason:
            lines.append(f"         reason: {reason}")
    return "\n".join(lines)
