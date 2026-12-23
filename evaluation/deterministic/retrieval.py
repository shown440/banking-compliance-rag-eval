"""Deterministic retrieval metrics, applied to EvaluationSample records.

**Nothing is re-implemented here.** Every formula is imported from
``src.harness.metrics``, which is the single place Recall@k, Precision@k,
MRR and nDCG are defined in this project. This module only adapts the
framework-neutral sample contract to those functions.

এখানে কোনো সূত্র আবার লেখা হয়নি — সব আসে ``src.harness.metrics`` থেকে।
দুই জায়গায় লিখলে একদিন দুটো আলাদা উত্তর আসত, আর কোনটা ঠিক বোঝা যেত না।

That direction of dependency is deliberate and one-way: this directory
imports from ``src/``, and ``src/`` never imports from here. The offline
suites may be absent, half-written or mid-refactor without the running
application caring.
"""

from __future__ import annotations

from src.evaluation.schemas import EvaluationResult, EvaluationSample
from src.harness.metrics import (
    hit,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)

#: Metric key -> (function, whether it takes a `k` argument).
_FUNCTIONS = {
    "recall_at_k": (recall_at_k, True),
    "precision_at_k": (precision_at_k, True),
    "ndcg_at_k": (ndcg_at_k, True),
    "mrr": (reciprocal_rank, False),
    "hit_rate": (hit, False),
}


def score(sample: EvaluationSample, metric_key: str, k: int = 5) -> EvaluationResult:
    """One retrieval metric on one sample.

    An abstention question — one with no labelled chunks, where declining
    is the correct behaviour — is **not** scored zero. Zero would say the
    retriever failed; in fact there was nothing to retrieve, and the two
    belong in different columns of the report.

    abstention প্রশ্নে শূন্য দেওয়া হয় না: শূন্য মানে retriever ব্যর্থ, আর
    এখানে আসলে আনার মতো কিছুই ছিল না — দুটো আলাদা কথা।
    """
    if metric_key not in _FUNCTIONS:
        raise KeyError(
            f"{metric_key!r} is not a deterministic retrieval metric. "
            f"Available: {', '.join(sorted(_FUNCTIONS))}"
        )

    if not sample.expected_chunk_ids:
        return EvaluationResult(
            metric_key=metric_key,
            question_id=sample.question_id,
            score=0.0,
            passed=None,
            reason="No labelled chunks: retrieval is not measurable for this question.",
            details={"measurable": False, "k": k},
        )

    function, takes_k = _FUNCTIONS[metric_key]
    retrieved_ids = [c.chunk_id for c in sample.retrieved]
    relevant = set(sample.expected_chunk_ids)
    value = function(retrieved_ids, relevant, k) if takes_k else function(retrieved_ids, relevant)

    return EvaluationResult(
        metric_key=metric_key,
        question_id=sample.question_id,
        score=float(value),
        details={"measurable": True, "k": k, "retrieved": len(retrieved_ids)},
    )


def score_all(
    samples: list[EvaluationSample], metric_keys: list[str], k: int = 5
) -> list[EvaluationResult]:
    """Every requested metric over every sample, flat."""
    return [score(s, key, k) for s in samples for key in metric_keys]
