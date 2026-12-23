"""The per-answer judging prompt: the evidence, and the answer to grade."""

from __future__ import annotations


def judge_user_prompt(*, context_block: str, answer: str) -> str:
    """Asks for a structured, claim-level verdict."""
    return f"""CONTEXT
=======

{context_block}

ANSWER TO EVALUATE
==================

{answer}

Break the answer into its distinct factual claims. For each, decide
whether the CONTEXT supports it.

Return ONLY a JSON object in exactly this shape:

{{"claims": [{{"claim": "<short restatement>", "supported": true}}],
  "supported_count": 0,
  "total_count": 0}}

supported_count is the number of claims marked supported.
total_count is the number of claims found."""
