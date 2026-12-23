"""Deterministic citation checks.

Two questions, deliberately separate, because a system can satisfy one
while failing the other and the failure modes need different fixes:

**Did it cite anything at all?** An uncited answer cannot be verified
against the documents, whatever else is true of it.

**Does every citation resolve?** A marker pointing at a passage that was
never retrieved is fabricated. This is scored as exact set membership, not
partial credit: an answer with one invented citation among four is not
75% trustworthy, because a reader has no way to tell which one is the
invention.

একটা বানানো citation থাকলে উত্তরটা ৭৫% নির্ভরযোগ্য নয় — পাঠক তো জানে না
কোনটা বানানো। তাই আংশিক নম্বর নেই।
"""

from __future__ import annotations

from src.evaluation.schemas import EvaluationResult, EvaluationSample


def citation_presence(sample: EvaluationSample) -> EvaluationResult:
    """1.0 when a non-abstaining answer carries at least one citation."""
    if sample.abstained:
        return EvaluationResult(
            metric_key="citation_presence",
            question_id=sample.question_id,
            score=0.0,
            passed=None,
            reason="Abstained: there is no answer to require a citation for.",
            details={"measurable": False},
        )
    present = bool(sample.citations)
    return EvaluationResult(
        metric_key="citation_presence",
        question_id=sample.question_id,
        score=1.0 if present else 0.0,
        passed=present,
        details={"measurable": True, "citations": len(sample.citations)},
    )


def citation_resolution(sample: EvaluationSample) -> EvaluationResult:
    """1.0 only when EVERY cited chunk was actually retrieved.

    Deliberately all-or-nothing. The per-citation detail is still recorded
    so a failure names the offending markers rather than only the score.
    """
    if sample.abstained or not sample.citations:
        return EvaluationResult(
            metric_key="citation_resolution",
            question_id=sample.question_id,
            score=0.0,
            passed=None,
            reason="No citations to resolve.",
            details={"measurable": False},
        )

    retrieved_ids = {c.chunk_id for c in sample.retrieved}
    fabricated = sorted(set(sample.citations) - retrieved_ids)
    clean = not fabricated
    return EvaluationResult(
        metric_key="citation_resolution",
        question_id=sample.question_id,
        score=1.0 if clean else 0.0,
        passed=clean,
        reason="" if clean else f"Cited chunks never retrieved: {fabricated}",
        details={
            "measurable": True,
            "cited": len(sample.citations),
            "fabricated": fabricated,
        },
    )
