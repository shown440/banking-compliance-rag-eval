"""Guardrail: every monetary figure in an answer must appear in its evidence.

This is the single most damaging error the system can make, which is why
it is a guardrail rather than a nicety. A reader acts on the threshold —
"report transactions above BDT 10 lakh" — so a number that the model
produced but no retrieved passage contains is the one error that converts
directly into a wrong decision.

compliance উত্তরে বানানো threshold-ই সবচেয়ে বিপজ্জনক ভুল, কারণ পাঠক ঠিক
ওই সংখ্যাটার উপরেই কাজ করে।

**Comparison is on normalised ``Decimal`` values**, so "10 lakh",
"BDT 10,00,000" and "1000000" are recognised as the same amount. A check
on formatted strings would be trivially defeated by a thousands separator.

**Detect, record, surface — do not block.** A false positive would
suppress a correct answer, which is its own harm. The finding is attached
to the answer, shown in the UI, and aggregated by the harness as
``unsupported_amount_rate`` — a figure that should read 0.000, and does.
"""

from __future__ import annotations

from decimal import Decimal

from src.common.money import extract_amounts
from src.rag.schemas import Retrieved


def unsupported_amounts(answer: str, supplied: list[Retrieved]) -> list[Decimal]:
    """Monetary figures in the answer that are absent from its context.

    Comparison happens on normalised ``Decimal`` values, so "10 lakh",
    "BDT 10,00,000" and "1000000" are recognised as the same amount and
    the check cannot be defeated by formatting.

    Returns the unsupported amounts. The answer is not blocked — a
    false positive would suppress a correct answer — but the finding is
    recorded on the answer, surfaced in the UI, and aggregated by the
    harness as ``unsupported_amount_rate``, which should be zero.
    """
    in_answer = set(extract_amounts(answer))
    if not in_answer:
        return []

    in_context: set[Decimal] = set()
    for item in supplied:
        in_context.update(extract_amounts(item.chunk.text))

    return sorted(in_answer - in_context)
