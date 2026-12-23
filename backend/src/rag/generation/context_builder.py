"""Assembling the passages the model is shown, within a character budget.

Named ``context_builder`` rather than ``context`` to keep it distinct from
conversational context, which is a different thing entirely and lives in
the chat layer.

The returned pair is the point of this module: the context block **and**
the passages that actually fitted. Citation markers are indexed against
what the model was shown, so if truncation dropped passage four then
``[C4]`` must not resolve to a passage the model never saw. Returning only
the string would make that mistake unavoidable.

মডেল যা দেখেনি, তার marker resolve করা যাবে না — তাই কোনগুলো সত্যিই
পাঠানো হলো, সেটাও ফেরত আসে।
"""

from __future__ import annotations

from src.common.logging import get_logger
from src.rag.schemas import Retrieved

log = get_logger(__name__)


def build_context(retrieved: list[Retrieved], budget: int) -> tuple[str, list[Retrieved]]:
    """Number the passages and respect the character budget.

    Returns the context block together with the passages that actually
    fitted. The second value matters: citation markers are indexed
    against the passages the model was shown, so if truncation dropped
    passage four, ``[C4]`` must not resolve to something the model
    never saw.

    যে passage মডেল দেখেনি, তার marker resolve করা যাবে না — তাই কোন
    কোনটা আসলে পাঠানো হলো সেটাও ফেরত দেওয়া হয়।
    """
    parts: list[str] = []
    included: list[Retrieved] = []
    used = 0

    for position, item in enumerate(retrieved, start=1):
        chunk = item.chunk
        header = f"[C{position}] {chunk.doc_title}"
        if chunk.section:
            header += f" — Section {chunk.section}"
        if chunk.page is not None:
            header += f" (p.{chunk.page})"
        block = f"{header}\n{chunk.text}"

        if used + len(block) > budget and included:
            log.info(
                "Context budget reached: %d of %d passages included (MAX_CONTEXT_CHARS=%d)",
                len(included),
                len(retrieved),
                budget,
            )
            break

        parts.append(block)
        included.append(item)
        used += len(block) + 10  # separator allowance

    return "\n\n---\n\n".join(parts), included
