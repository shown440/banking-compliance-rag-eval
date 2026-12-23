"""Prompt for drafting a candidate golden question from a passage.

A *draft*, never a label. Every suggestion is reviewed by a person before
it enters the golden set — a benchmark whose questions were written by the
same family of model it evaluates is not a benchmark.

এটা শুধু খসড়া — মানুষ যাচাই না করলে golden set-এ ঢোকে না।
"""

from __future__ import annotations


def golden_suggestion_prompt(*, passage: str, section: str, doc_title: str) -> str:
    """Draft candidate golden questions from a passage.

    Used by ``clauselens label-golden --suggest``. The output is a
    **draft for a human to verify**, never a label. Auto-generated ground
    truth measures the generator's agreement with itself, which is not
    evaluation — it is circular reasoning with extra steps, and the
    labelling CLI says so before it writes anything.

    স্বয়ংক্রিয় label দিয়ে eval করা মানে নিজের সাথে নিজের তুলনা — সেটা
    মূল্যায়ন নয়। তাই এগুলো শুধু খসড়া, মানুষ যাচাই করবে।
    """
    return f"""You are helping build an evaluation dataset for a retrieval system.

Below is one passage from "{doc_title}", section {section}.

PASSAGE:
{passage}

Write up to three questions that this passage — and only this passage —
answers. Each must be answerable from the passage alone, be the kind of
question a compliance officer would actually ask, and have a verifiable
answer (a figure, a period, a defined term), not an opinion.

For each question also list the exact strings a correct answer must
contain: the figures, periods or defined terms as they appear in the
passage.

Return ONLY JSON:

{{"questions": [
  {{"question": "<text>",
    "expected_answer_points": ["<exact string>"],
    "category": "threshold|deadline|definition|procedure|penalty|retention|ratio|general",
    "difficulty": "easy|medium|hard"}}
]}}"""
