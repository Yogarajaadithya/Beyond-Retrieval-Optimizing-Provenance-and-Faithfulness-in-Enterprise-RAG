"""
ragas_evaluator.py — Evaluate RAG answers using RAGAS metrics.

Metrics computed:
  - faithfulness      : Are the claims in the answer supported by the retrieved context? (0–1)
  - answer_relevancy  : Does the answer actually address the question? (0–1)
  - context_precision : Are the retrieved chunks relevant to the question? (0–1)

Uses Azure OpenAI (GPT-5.4) as the judge LLM via LlamaIndex wrapper.
"""

import os
import concurrent.futures
import threading
from typing import Any
from dotenv import load_dotenv

load_dotenv()

# ── LlamaIndex Azure LLM & Embeddings ────────────────────────────────────────
from llama_index.llms.azure_openai import AzureOpenAI as LlamaAzureOpenAI
from llama_index.embeddings.azure_openai import AzureOpenAIEmbedding

# ── RAGAS ─────────────────────────────────────────────────────────────────────
from ragas import evaluate
from ragas.metrics import faithfulness, answer_relevancy, context_precision
from ragas.llms import LlamaIndexLLMWrapper
from ragas.embeddings import LlamaIndexEmbeddingsWrapper
from datasets import Dataset


# ── Build LlamaIndex clients pointing at Azure ────────────────────────────────
# RAGAS judge model: use a FAST non-reasoning model (gpt-4.1), NOT the system's
# gpt-5.4 generator. RAGAS makes many sequential judge calls per metric; on a
# reasoning model each is 5-15s, so one eval takes 30-90s and three colliding
# (Compare view) saturate the deployment's rate limit. gpt-4.1 cuts each call to
# ~1-2s. This only affects the RAGAS *metric* — retrieval + answer generation
# stay on AZURE_OPENAI_DEPLOYMENT_NAME (gpt-5.4), so no reported result changes.
# Override via RAGAS_JUDGE_MODEL if needed.
_llm = LlamaAzureOpenAI(
    engine=os.getenv("RAGAS_JUDGE_MODEL", "gpt-4.1"),
    azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE", ""),
    api_key=os.getenv("AZURE_OPENAI_API_KEY", ""),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION", ""),
    temperature=0,
)

_embed = AzureOpenAIEmbedding(
    model="text-embedding-ada-002",
    deployment_name=os.getenv("AZURE_OPENAI_EMBEDDINGS_DEPLOYMENT", "embeddings"),
    azure_endpoint=os.getenv("AZURE_OPENAI_EMBEDDINGS_ENDPOINT", ""),
    api_key=os.getenv("AZURE_OPENAI_EMBEDDINGS_API_KEY", ""),
    api_version=os.getenv("AZURE_OPENAI_EMBEDDINGS_API_VERSION", ""),
)

# ── Wrap for RAGAS ────────────────────────────────────────────────────────────
_ragas_llm = LlamaIndexLLMWrapper(_llm)
_ragas_embed = LlamaIndexEmbeddingsWrapper(_embed)

# context_precision requires ground_truth — only used when ground_truth is provided
METRICS_NO_GT = [faithfulness, answer_relevancy]
METRICS_WITH_GT = [faithfulness, answer_relevancy, context_precision]


_RAGAS_TIMEOUT_SECONDS = int(os.getenv("RAGAS_TIMEOUT_SECONDS", "120"))

# Serialize RAGAS evals so the three Compare-view requests don't fire ~20
# concurrent judge calls at the same Azure deployment (which triggers 429
# rate-limit backoff and makes all three stall). With a fast judge model each
# eval is short, so they populate one-after-another instead of colliding.
_RAGAS_LOCK = threading.Semaphore(1)


def _run_ragas(
    question: str,
    answer: str,
    contexts: list[str],
    ground_truth: str | None,
) -> dict[str, float]:
    """Inner RAGAS call — runs in a thread so it can be timed out."""
    data: dict[str, list] = {
        "question": [question],
        "answer":   [answer],
        "contexts": [contexts],
    }

    if ground_truth:
        data["reference"] = [ground_truth]
        metrics = METRICS_WITH_GT
    else:
        metrics = METRICS_NO_GT

    dataset = Dataset.from_dict(data)

    result = evaluate(
        dataset=dataset,
        metrics=metrics,
        llm=_ragas_llm,
        embeddings=_ragas_embed,
        raise_exceptions=False,
    )

    scores = result.to_pandas().iloc[0]

    output = {
        "faithfulness":     round(float(scores.get("faithfulness", 0.0)), 3),
        "answer_relevancy": round(float(scores.get("answer_relevancy", 0.0)), 3),
    }
    if ground_truth:
        output["context_precision"] = round(float(scores.get("context_precision", 0.0)), 3)

    return output


def evaluate_answer(
    question: str,
    answer: str,
    contexts: list[str],
    ground_truth: str | None = None,
    timeout: int = _RAGAS_TIMEOUT_SECONDS,
) -> dict[str, float]:
    """
    Run RAGAS evaluation on a single question-answer pair.

    Runs in a background thread with a hard timeout (default 120s, override via
    RAGAS_TIMEOUT_SECONDS env var). Returns 0.0 scores if the timeout is hit.

    Args:
        question     : The user's original question.
        answer       : The generated answer from the RAG pipeline.
        contexts     : List of retrieved source texts (the raw text of each source).
        ground_truth : Optional reference answer. If provided, context_precision is also computed.
        timeout      : Max seconds to wait for RAGAS to complete before giving up.

    Returns:
        Dict with keys: faithfulness, answer_relevancy, and optionally context_precision.
        Values are floats in [0, 1]. Returns 0.0 on timeout or error.
    """
    with _RAGAS_LOCK:   # one RAGAS eval at a time — avoids concurrent-Compare rate-limit collision
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(_run_ragas, question, answer, contexts, ground_truth)
                return future.result(timeout=timeout)

        except concurrent.futures.TimeoutError:
            print(f"  [RAGAS TIMEOUT] Evaluation exceeded {timeout}s — returning 0.0 scores.")
            return {"faithfulness": 0.0, "answer_relevancy": 0.0}

        except Exception as e:
            print(f"  [RAGAS ERROR] {e}")
            return {"faithfulness": 0.0, "answer_relevancy": 0.0}


def format_ragas_scores(scores: dict[str, float]) -> str:
    """
    Pretty-print RAGAS scores for CLI display.

    Example output:
        [RAGAS Scores]
           Faithfulness      : 0.875
           Answer Relevancy  : 0.920
           Context Precision : 0.750
    """
    lines = [
        "\n[RAGAS Scores]",
        f"   Faithfulness      : {scores['faithfulness']:.3f}",
        f"   Answer Relevancy  : {scores['answer_relevancy']:.3f}",
    ]
    if "context_precision" in scores:
        lines.append(f"   Context Precision : {scores['context_precision']:.3f}")
    return "\n".join(lines)
