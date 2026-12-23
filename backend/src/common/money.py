"""Monetary values as exact decimals, never as floats.

This project is text retrieval, not accounting — but the text is full of
regulatory thresholds ("BDT 10,00,000 or above"), those thresholds end up
in golden labels and in answers, and a threshold that renders as
``999999.9999999999`` destroys the credibility of the whole answer.

So: every monetary quantity that crosses a boundary is ``Decimal``, parsed
from a string. ``float`` is never used for money anywhere in this codebase.

কেন float নয়: 0.1 + 0.2 != 0.3 — টাকার হিসাবে এই ভুল গ্রহণযোগ্য নয়।
Regulatory threshold ভুল দেখানো মানে উত্তরটাই ভুল।
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

#: Two decimal places — the minor unit of BDT (poisha) and of most currencies.
MINOR_UNIT_EXPONENT = Decimal("0.01")

#: "BDT 10,00,000.00", "৳1,000,000", "Tk. 50000/-" and similar.
_AMOUNT_PATTERN = re.compile(
    r"(?:(?P<code>BDT|USD|EUR|GBP|INR|Tk\.?|৳)\s*)?"
    # A grouping separator counts only when digits follow it. The old
    # character class swallowed trailing punctuation, so "In 2023, the
    # rule…" matched the number `2023, ` — which then failed the "no
    # separators" test in the year exclusion below and was reported as a
    # hallucinated monetary figure, on the one metric whose target is
    # 0.000.
    # কমা বা স্পেস তখনই হাজার-চিহ্ন, যখন তার পরেই অঙ্ক আছে — নইলে "2023,"
    # -এর কমাটাও চিহ্ন ধরা হতো আর সালটা টাকার অঙ্ক বলে গোনা হতো।
    r"(?P<number>\d+(?:[,\u00a0\u202f ]\d+)*(?:\.\d+)?)"
    r"(?:\s*(?P<suffix>lakh|lac|crore|million|billion|thousand))?",
    re.IGNORECASE,
)

#: South-Asian and international magnitude words found in regulatory text.
_MULTIPLIERS: dict[str, Decimal] = {
    "thousand": Decimal("1000"),
    "lakh": Decimal("100000"),
    "lac": Decimal("100000"),
    "million": Decimal("1000000"),
    "crore": Decimal("10000000"),
    "billion": Decimal("1000000000"),
}


def to_decimal(value: str | int | Decimal) -> Decimal:
    """Parse to ``Decimal``, quantised to the minor unit.

    A ``float`` argument is rejected outright rather than converted: by the
    time a float exists the precision is already gone, and accepting it
    would hide the mistake instead of surfacing it.
    """
    if isinstance(value, float):
        raise TypeError(
            "Refusing to build a monetary Decimal from a float — precision is "
            "already lost. Pass a string, int or Decimal."
        )
    try:
        return Decimal(str(value)).quantize(MINOR_UNIT_EXPONENT, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValueError(f"Not a valid monetary amount: {value!r}") from exc


def to_minor_units(amount: str | int | Decimal) -> int:
    """Convert to integer minor units (poisha for BDT).

    Integer minor units are the form that survives JSON, JavaScript and
    arithmetic without rounding drift, so this is what the API sends to the
    browser. The frontend formats; it never divides.
    """
    return int(to_decimal(amount) * 100)


def from_minor_units(minor: int) -> Decimal:
    """Inverse of :func:`to_minor_units`."""
    return (Decimal(minor) / Decimal(100)).quantize(MINOR_UNIT_EXPONENT)


def extract_amounts(text: str) -> list[Decimal]:
    """Pull every monetary figure out of a passage, magnitudes expanded.

    Used by the generation guardrail: an answer that states a threshold
    absent from its retrieved context is a hallucinated number, and in a
    compliance answer a hallucinated threshold is the single most damaging
    possible error. ``"10 lakh"`` and ``"1,000,000"`` normalise to the same
    ``Decimal``, so the guardrail is not defeated by formatting.
    """
    found: list[Decimal] = []
    for match in _AMOUNT_PATTERN.finditer(text):
        raw = match.group("number")
        # Strip grouping separators of every flavour, including NBSP.
        digits = raw.replace(",", "").replace(" ", "").replace(" ", "")
        if not digits or digits in {".", ""}:
            continue
        try:
            amount = Decimal(digits)
        except InvalidOperation:
            continue
        suffix = (match.group("suffix") or "").lower()
        if suffix in _MULTIPLIERS:
            amount *= _MULTIPLIERS[suffix]
        has_code = bool(match.group("code"))
        # Single digits are almost always section numbers, not money.
        if amount < Decimal("100") and not has_code and not suffix:
            continue
        # A bare four-digit number in the calendar range is a YEAR, not an
        # amount. This corpus is full of them — "Circular 24 of 2018",
        # "with effect from 1 January 2020" — and every one of them was
        # being counted as a monetary figure. In the guardrail that means
        # an answer citing a circular by its year was reported as
        # containing a hallucinated amount, which is a false positive on
        # the one metric whose target is 0.000.
        #
        # The cost of the rule: a genuine threshold written as a bare
        # "2024", with no currency code, no grouping separator and no
        # magnitude word, is missed. Nothing in regulatory drafting writes
        # a sum that way — a threshold is "BDT 2,024" or "BDT 2024", both
        # of which still match. A false negative here would be worse than
        # a false positive, so the exclusion is kept as narrow as it can
        # be: exactly four digits, no separators, no decimal part, no
        # currency code, no magnitude word, and inside 1900–2100.
        #
        # চার অঙ্কের খালি সংখ্যা (১৯০০–২১০০) আসলে সাল, টাকা নয় — "Circular
        # 24 of 2018"। নিয়মটা ইচ্ছে করেই সংকীর্ণ রাখা হয়েছে।
        looks_like_a_year = (
            not has_code
            and not suffix
            and raw.strip().isdigit()
            and len(raw.strip()) == 4
            and Decimal("1900") <= amount <= Decimal("2100")
        )
        if looks_like_a_year:
            continue
        found.append(amount.quantize(MINOR_UNIT_EXPONENT, rounding=ROUND_HALF_UP))
    return found


def format_amount(
    amount: Decimal | int | str, symbol: str = "৳", *, lakh_crore: bool = True
) -> str:
    """Render for display, with South-Asian 2-2-3 grouping by default.

    ``1234567.00`` → ``৳12,34,567.00`` when ``lakh_crore`` is on, which is
    how the figure appears in Bangladeshi regulatory text, and
    ``৳1,234,567.00`` when it is off.
    """
    value = to_decimal(amount)
    sign = "-" if value < 0 else ""
    whole, _, frac = f"{abs(value):.2f}".partition(".")

    if not lakh_crore or len(whole) <= 3:
        grouped = f"{int(whole):,}"
    else:
        # Last three digits, then pairs — the 12,34,567 convention.
        head, tail = whole[:-3], whole[-3:]
        pairs: list[str] = []
        while len(head) > 2:
            pairs.insert(0, head[-2:])
            head = head[:-2]
        if head:
            pairs.insert(0, head)
        grouped = ",".join([*pairs, tail])

    return f"{sign}{symbol}{grouped}.{frac}"
