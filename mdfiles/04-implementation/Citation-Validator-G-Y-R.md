# Citation Validator (G/Y/R) — Implementation

**Tags**: #implementation

## Overview

The citation validator implements the [[Citation-Faithfulness-Grading]] three-class scheme. It runs as a **background task** after answer generation (so it doesn't block the user response) and grades each `[Source N]` citation as GREEN, YELLOW, or RED.

Main file: [`src/validation/citation_validator.py`](../../src/validation/citation_validator.py).

## Flow

```
Generated answer (with [Source N] citations) + source list
   ↓
Extract all [Source N] tags + their associated claim text
   ↓
Build a single LLM prompt: full answer + all source blocks
   ↓
GPT-5.4 returns JSON array:
   [{claim, source_num, grade: GREEN|YELLOW|RED, reason}, ...]
   ↓
Parse + return list[dict]
```

A single LLM call grades **all citations at once** — not one call per citation. This is cheaper and gives the model holistic context (it can see all claims together and judge consistency).

## Prompt design

```
SYSTEM_PROMPT = """You are a citation faithfulness judge.
Extract every cited claim from the answer and grade it:

GREEN  — the claim is directly and completely supported by the cited source
YELLOW — the claim is based on the source but contains scope changes, 
         minor inaccuracies, or modifications
RED    — the claim has no basis in the cited source or contradicts it

Return ONLY a JSON array."""

USER_PROMPT = """ANSWER:
{answer with [Source N] markers}

SOURCES:
[Source 1] ({doc_name}, page {page})
{source 1 text}

[Source 2] ({doc_name}, page {page})
{source 2 text}

...

Return JSON array of claims with grades:
[
  {"claim": "...", "source_num": 1, "grade": "GREEN", "reason": "..."},
  ...
]
"""
```

## Background task pattern

The validator runs **asynchronously** to avoid blocking the user response. Implementation in [`api/routes/query.py`](../../api/routes/query.py):

```python
@router.post("/query")
def query(req: QueryRequest, background_tasks: BackgroundTasks):
    # ... retrieval + generation ...
    
    # Fire validation as background task
    background_tasks.add_task(
        _run_evaluation,
        query_id=query_id,
        question=question,
        answer=answer,
        sources=sources,
    )
    
    # Return immediately to the user
    return QueryResponse(answer=answer, sources=sources, ...)
```

The background task populates `_eval_store[query_id]` with citation grades + RAGAS scores. The frontend polls `/evaluate/{query_id}` until `status == "done"`.

## Output format

```python
[
    {
        "claim": "Faculty members receive 30 days of annual leave",
        "source_num": 1,
        "grade": "GREEN",
        "reason": "Claim is directly supported by Source 1's text 'Faculty members are entitled to 30 days of annual leave'"
    },
    {
        "claim": "Sick leave is capped at 15 days per year",
        "source_num": 2,
        "grade": "YELLOW",
        "reason": "Source 2 mentions sick leave but does not state a 15-day cap; the claim adds specificity not present in the source"
    },
    {
        "claim": "Faculty earn double sabbatical credit",
        "source_num": 1,
        "grade": "RED",
        "reason": "Claim has no basis in Source 1's text about annual leave"
    },
]
```

## Robust JSON parsing

Same defensive parsing as [[Entity-Extractor]]:

```python
raw = response.choices[0].message.content.strip()
raw = re.sub(r"^```(?:json)?\s*", "", raw)
raw = re.sub(r"\s*```$", "", raw)
match = re.search(r"\[.*\]", raw, re.DOTALL)
if not match:
    return []
return json.loads(match.group(0))
```

Returns empty list on parse failure rather than raising.

## Frontend integration

Each citation in the answer text is color-coded by its grade in [`frontend/src/components/ChatMessage.tsx`](../../frontend/src/components/ChatMessage.tsx):

- 🟢 GREEN — green-bordered `[Source N]` badge
- 🟡 YELLOW — yellow-bordered badge
- 🔴 RED — red-bordered badge

Clicking the badge scrolls to and highlights the corresponding source card.

The full evaluation history accumulates in the "Faithfulness & Provenance" tab — see [[Frontend-Comparison-UI]].

## Performance characteristics

- **Latency**: ~1.5–3 s per validation call (single GPT-5.4 call)
- **Cost**: ~$0.005–0.02 per query (depends on source count and answer length)
- **Runs in background**: doesn't block user-perceived latency

## Validation status (planned)

The validator is itself an LLM — needs human validation to be defensible in the thesis. Per [[Citation-Faithfulness-Grading]]:

- ⏳ 50–100 human-annotated G/Y/R pairs (pending: `data/test_set/human_annotations.json`)
- ⏳ Per-class P/R/F1 against human labels
- ⏳ Bias probes (position, self-preference, test-retest)
- ⏳ Cross-judge with Claude as secondary LLM

## Related concepts

- [[Citation-Faithfulness-Grading]]

## See also

- Decision: [[2026-04-14_three-class-faithfulness-grading]]
- Decision: [[2026-04-14_skip-deberta-nli-validator]]
- Implementation: [[Frontend-Comparison-UI]]
