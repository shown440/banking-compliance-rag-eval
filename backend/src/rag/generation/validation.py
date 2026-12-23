"""Application-level checks on whether an answer should be produced at all.

Abstention is decided **before** inference, not after. If nothing retrieved
clears the relevance floor there is no point paying for generation, and on
a paid provider that is a real saving across an evaluation sweep. More
importantly, a model given irrelevant context will usually still write
something confident.

উত্তর তৈরির *আগে* সিদ্ধান্ত হয় — কারণ অপ্রাসঙ্গিক context পেলেও মডেল
আত্মবিশ্বাসী কিছু একটা লিখে ফেলে।

The floor applies **only to reranked scores**, and that distinction is not
a detail. RRF values are reciprocal-rank sums in the region of 0.03;
comparing those against a 0.25 relevance floor would abstain on every
single question. Rerank scores are sigmoid-normalised to (0, 1), where the
threshold means something. Applying a threshold to the wrong scale is a
subtle, total failure, so the two cases are kept explicitly separate.
"""

from __future__ import annotations

from src.rag.constants import AbstainReason
from src.rag.schemas import Retrieved


def should_abstain(
    retrieved: list[Retrieved], min_context_score: float
) -> tuple[bool, AbstainReason | None, str | None]:
    """Pre-generation abstention check.

    Cheaper than generating and then discarding: if nothing clears the
    floor there is no point paying for inference, and on a paid
    provider that is a real saving across an evaluation sweep.

    The floor is applied **only to reranked scores**. RRF values are
    reciprocal-rank sums in the region of 0.03 — comparing those to a
    0.25 relevance floor would abstain on every single question. Rerank
    scores are sigmoid-normalised to (0, 1), where the threshold means
    something. Applying a threshold to the wrong scale is a subtle,
    total failure, so the two cases are kept explicitly separate.

    floor শুধু rerank score-এর উপর, কারণ RRF score-এর scale সম্পূর্ণ
    আলাদা (≈0.03) — ওটার সাথে 0.25 তুলনা করলে প্রতিটা প্রশ্নেই abstain
    হবে।
    """
    if not retrieved:
        return True, AbstainReason.NO_PASSAGES, "No passages were retrieved."

    best = retrieved[0]
    if best.rerank_score is None:
        # Not reranked: no comparable scale, so no score-based
        # abstention. The model can still decline via the sentinel.
        return False, None, None

    if best.rerank_score < min_context_score:
        return (
            True,
            AbstainReason.BELOW_SCORE_FLOOR,
            (
                f"The best passage scored {best.rerank_score:.3f}, below the "
                f"{min_context_score} relevance floor "
                "(MIN_CONTEXT_SCORE)."
            ),
        )
    return False, None, None
