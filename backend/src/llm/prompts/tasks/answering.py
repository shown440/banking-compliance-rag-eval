"""The per-question prompt: the question, and the numbered passages."""

from __future__ import annotations


def answer_user_prompt(*, question: str, context_block: str) -> str:
    """The user turn: context first, then the question.

    Context precedes the question deliberately. Attention is weighted
    toward the beginning and the end of a prompt, so placing the question
    last puts it in the strongest remaining position while the passages
    are fully present before the model reads what is being asked of them.
    """
    return f"""CONTEXT PASSAGES
================

{context_block}

================

QUESTION: {question}

Answer using only the passages above. Mark every claim with its source."""
