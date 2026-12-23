"""EvaluationSample ↔ DeepEval test cases.

DeepEval is **not** a dependency of this project. The adapter exists so
that an offline suite *can* use it without the application knowing, and
the import happens inside the function — so a missing package produces a
clear instruction rather than an ImportError at start-up.

DeepEval এখানে dependency নয়। Import function-এর ভেতরে, তাই package না
থাকলে অ্যাপ চালু হতে কোনো সমস্যা হয় না — শুধু স্পষ্ট নির্দেশনা আসে।
"""

from __future__ import annotations

from typing import Any

from src.evaluation.schemas import EvaluationResult, EvaluationSample


def _require_deepeval() -> Any:
    try:
        import deepeval  # deliberately lazy: see the module docstring
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise ImportError(
            "DeepEval is not installed. It is an OPTIONAL evaluation "
            "dependency, not part of the application: install it only in "
            'the environment that runs the offline suites — pip install -e ".[eval]"'
        ) from exc
    return deepeval


def to_test_case(sample: EvaluationSample) -> Any:
    """One sample as a DeepEval ``LLMTestCase``.

    ``retrieval_context`` is the passage text in the order the pipeline
    ranked it. The order matters to DeepEval's contextual metrics, so it
    is preserved rather than sorted — re-sorting here would quietly change
    what the metric measures.
    """
    _require_deepeval()
    from deepeval.test_case import LLMTestCase

    return LLMTestCase(
        input=sample.question,
        actual_output=sample.answer or "",
        expected_output=sample.expected_answer,
        retrieval_context=[c.text for c in sample.retrieved],
        additional_metadata={
            "question_id": sample.question_id,
            "abstained": sample.abstained,
            "config_fingerprint": sample.config_fingerprint,
        },
    )


def from_metric_result(
    metric_key: str, question_id: str, metric: Any, judge_model: str = ""
) -> EvaluationResult:
    """A DeepEval metric's verdict, back in this project's own contract.

    Translating back matters as much as translating in: reports, the
    database and the API all speak ``EvaluationResult``, so a framework's
    result object never leaks past this module.
    """
    return EvaluationResult(
        metric_key=metric_key,
        question_id=question_id,
        score=float(getattr(metric, "score", 0.0) or 0.0),
        kind="judged",
        passed=bool(getattr(metric, "success", False)),
        reason=str(getattr(metric, "reason", "") or ""),
        judge_model=judge_model,
        details={"framework": "deepeval"},
    )
