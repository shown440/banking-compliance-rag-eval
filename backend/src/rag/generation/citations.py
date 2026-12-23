"""Resolving citation markers back to the passages that were supplied.

A separate module from the context builder on purpose: building the
context and *checking what the model did with it* are opposite
responsibilities, and merging them is how a fabricated marker ends up
being resolved against a passage that was never shown.

**A fabricated citation is worse than no citation, because it looks
verifiable.** A marker pointing outside the supplied set — a model writing
``[C9]`` when five passages were given — is dropped, never resolved.

বানানো citation কোনো citation না থাকার চেয়েও খারাপ, কারণ সেটা দেখতে
যাচাইযোগ্য মনে হয়। পরিসরের বাইরের marker বাদ দেওয়া হয়, মেলানো হয় না।
"""

from __future__ import annotations

import re

from src.common.logging import get_logger
from src.rag.generation.schemas import Citation
from src.rag.schemas import Retrieved

log = get_logger(__name__)

#: Citation markers: [C1], [C12].
CITATION_MARKER = re.compile(r"\[C(\d+)\]")


def parse_citations(
    answer: str, supplied: list[Retrieved], *, strict: bool = True
) -> list[Citation]:
    """Resolve ``[Cn]`` markers to the passages actually supplied.

    An out-of-range marker is dropped. With
    ``STRICT_CITATION_VALIDATION`` on this is also logged, because a
    model inventing citations is a signal about the model — worth
    knowing before publishing any faithfulness number measured with it.
    """
    resolved: list[Citation] = []
    seen: set[int] = set()
    invalid: list[int] = []

    for match in CITATION_MARKER.finditer(answer):
        number = int(match.group(1))
        index = number - 1
        if not 0 <= index < len(supplied):
            invalid.append(number)
            continue
        if index in seen:
            continue
        seen.add(index)
        chunk = supplied[index].chunk
        resolved.append(
            Citation(
                marker=f"[C{number}]",
                chunk_id=chunk.chunk_id,
                doc_id=chunk.doc_id,
                doc_title=chunk.doc_title,
                section=chunk.section,
                page=chunk.page,
                # A short quote, so the citation can be checked in the
                # UI without opening the source document.
                quote=" ".join(chunk.text.split())[:240],
            )
        )

    if invalid and strict:
        log.warning(
            "Dropped %d fabricated citation marker(s) %s — only %d passages "
            "were supplied. A fabricated citation must never reach a user.",
            len(invalid),
            invalid,
            len(supplied),
        )
    return resolved
