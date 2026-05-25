"""
citation_validator.py — Grade each citation in a RAG answer as GREEN / YELLOW / RED.

Uses GPT-5.4 (Azure) as a one-shot judge:
  - Extracts every claim from the answer
  - Identifies which [Source N] each claim cites
  - Grades the claim against the actual source text

Grades:
  GREEN  — claim is fully and directly supported by the cited source
  YELLOW — claim is partially supported but modified, overgeneralised, or incomplete
  RED    — claim is not supported by or contradicts the cited source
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
3. For every factual claim in the answer that has a citation, extract the claim and grade it.

Grading rules:
- GREEN  : The claim is fully and directly supported by the cited source text. The source clearly states what the claim says.
- YELLOW : The claim is partially supported. The source is related, but the claim overgeneralises, changes scope, adds detail not in the source, or is slightly inaccurate.
- RED    : The claim is not supported by the cited source, contradicts it, or the source does not contain the information claimed.

Return ONLY a JSON array. No explanation, no markdown, just raw JSON.
Each object must have: claim, source_num (integer), grade (GREEN/YELLOW/RED), reason (one sentence).
"""

USER_PROMPT_TEMPLATE = """ANSWER:
{answer}

SOURCES:
{sources_block}

Extract every cited claim from the answer and grade each one.
Return JSON array: [{{"claim": "...", "source_num": 1, "grade": "GREEN", "reason": "..."}}]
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

    # Find JSON array
    match = re.search(r"\[.*\]", raw, re.DOTALL)
    if not match:
        return []

    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return []


# ── Main function ─────────────────────────────────────────────────────────────

def validate_citations(
    answer: str,
    sources: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Extract and grade every cited claim in the answer.

    Args:
        answer  : The full generated answer text with [Source N] citations.
        sources : List of source dicts, each with keys:
                  source_num (or num), text (or text_span), doc_name, page_number.

    Returns:
        List of dicts: {claim, source_num, grade, reason}
        Returns empty list if no citations found or on error.
    """
    # Quick check — if no [Source N] tags, nothing to validate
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
                {"role": "user", "content": prompt},
            ],
            temperature=0,
            max_completion_tokens=1500,
        )
        raw = response.choices[0].message.content.strip()
        results = _parse_response(raw)

        # Normalise grades to uppercase
        for item in results:
            item["grade"] = item.get("grade", "RED").upper().strip()
            if item["grade"] not in ("GREEN", "YELLOW", "RED"):
                item["grade"] = "RED"

        return results

    except Exception as e:
        print(f"  [VALIDATOR ERROR] {e}")
        return []


# ── Display ───────────────────────────────────────────────────────────────────

GRADE_LABEL = {
    "GREEN":  "GREEN  [+]",
    "YELLOW": "YELLOW [~]",
    "RED":    "RED    [-]",
}


def format_validation_results(results: list[dict[str, Any]]) -> str:
    """
    Pretty-print citation validation results for CLI display.

    Example:
        [Citation Validation]
          Claim 1 [Source 1]: "Faculty need 6 years of service"
          Grade  : GREEN  [+]
          Reason : Directly stated in the source text.
          ...
        Summary: 2 GREEN | 1 YELLOW | 0 RED
    """
    if not results:
        return "\n[Citation Validation]\n  No cited claims found to validate."

    lines = ["\n[Citation Validation]"]

    green = yellow = red = 0
    for i, item in enumerate(results, 1):
        grade = item.get("grade", "RED")
        claim = item.get("claim", "").strip()
        src_num = item.get("source_num", "?")
        reason = item.get("reason", "").strip()

        if grade == "GREEN":
            green += 1
        elif grade == "YELLOW":
            yellow += 1
        else:
            red += 1

        lines.append(f"\n  Claim {i} [Source {src_num}]: \"{claim[:100]}\"")
        lines.append(f"  Grade  : {GRADE_LABEL.get(grade, grade)}")
        lines.append(f"  Reason : {reason}")

    lines.append(f"\n  Summary: {green} GREEN | {yellow} YELLOW | {red} RED")
    return "\n".join(lines)
