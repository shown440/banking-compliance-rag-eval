"""EvaluationSample ↔ Ragas inputs.

Like the DeepEval adapter, Ragas is optional and imported lazily. Ragas
wants column-oriented data rather than per-case objects, so the mapping is
a dict of lists — which is the only real difference between the two
adapters, and the reason both exist instead of one.

Ragas কলাম-ভিত্তিক ডেটা চায়, DeepEval চায় case-ভিত্তিক — এই পার্থক্যটাই
দুটো আলাদা adapter রাখার কারণ।
"""

from __future__ import annotations

from typing import Any

from src.evaluation.schemas import EvaluationResult, EvaluationSample


def to_dataset(samples: list[EvaluationSample]) -> dict[str, list[Any]]:
    """Samples as the column layout Ragas expects.

    ``ground_truth`` is left as an empty string rather than ``None`` where
    no reference answer was labelled: Ragas treats a missing column as a
    schema error, while an empty reference is simply a metric it cannot
    score — which is the honest state of an abstention question.
    """
    return {
        "question": [s.question for s in samples],
        "answer": [s.answer or "" for s in samples],
        "contexts": [[c.text for c in s.retrieved] for s in samples],
        "ground_truth": [s.expected_answer or "" for s in samples],
    }


def from_scores(
    metric_key: str, question_ids: list[str], scores: list[float], judge_model: str = ""
) -> list[EvaluationResult]:
    """Ragas's per-row scores, back in this project's contract.

    Raises when the lengths disagree. A silent ``zip`` would misalign
    every score with the wrong question from the first gap onwards, and
    the report would look entirely normal.

    দৈর্ঘ্য না মিললে error — চুপচাপ ``zip`` করলে প্রতিটা score ভুল প্রশ্নের
    সাথে জুড়ে যেত, আর রিপোর্ট দেখে কিছুই বোঝা যেত না।
    """
    if len(question_ids) != len(scores):
        raise ValueError(
            f"{metric_key}: {len(scores)} score(s) for {len(question_ids)} "
            "question(s). Refusing to pair them, because a mismatched pairing "
            "produces a plausible-looking report that is wrong throughout."
        )
    return [
        EvaluationResult(
            metric_key=metric_key,
            question_id=qid,
            score=float(score),
            kind="judged",
            judge_model=judge_model,
            details={"framework": "ragas"},
        )
        for qid, score in zip(question_ids, scores, strict=True)
    ]
